package com.orangeflower.pet

import android.content.Context
import org.apache.commons.compress.archivers.ArchiveEntry
import org.apache.commons.compress.archivers.ArchiveInputStream
import org.apache.commons.compress.archivers.tar.TarArchiveEntry
import org.apache.commons.compress.archivers.tar.TarArchiveInputStream
import org.apache.commons.compress.archivers.zip.ZipArchiveEntry
import org.apache.commons.compress.archivers.zip.ZipArchiveInputStream
import org.apache.commons.compress.compressors.bzip2.BZip2CompressorInputStream
import org.apache.commons.compress.compressors.gzip.GzipCompressorInputStream
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedInputStream
import java.io.ByteArrayOutputStream
import java.io.EOFException
import java.io.File
import java.io.FileOutputStream
import java.io.FilterInputStream
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.io.RandomAccessFile
import java.util.UUID
import kotlin.concurrent.thread

/** Reads, and adds to, the key/value metadata of an ONNX model without loading its graph. */
object OnnxMeta {
    /** Fields of an ONNX ModelProto; anything else means the file is not a model. */
    private val TOP_FIELDS = setOf(1, 2, 3, 4, 5, 6, 7, 8, 14, 20, 25, 26)

    /** The model's metadata, or null if [f] is not an ONNX model (or was cut short). */
    fun read(f: File): Map<String, String>? {
        try {
            RandomAccessFile(f, "r").use { raf ->
                val end = raf.length()
                if (end < 16) return null
                val meta = LinkedHashMap<String, String>()
                var graph = false
                while (raf.filePointer < end) {
                    val tag = varint(raf)
                    val field = (tag ushr 3).toInt()
                    if (field !in TOP_FIELDS) return null
                    when ((tag and 7).toInt()) {
                        0 -> varint(raf)
                        1 -> raf.seek(raf.filePointer + 8)
                        5 -> raf.seek(raf.filePointer + 4)
                        2 -> {
                            val n = varint(raf)
                            if (n < 0 || raf.filePointer + n > end) return null
                            if (field == 14 && n < (1 shl 20)) {
                                val buf = ByteArray(n.toInt())
                                raf.readFully(buf)
                                entry(buf)?.let { (k, v) -> meta[k] = v }
                            } else {
                                if (field == 7) graph = true
                                raf.seek(raf.filePointer + n)
                            }
                        }
                        else -> return null
                    }
                }
                return if (raf.filePointer == end && graph) meta else null
            }
        } catch (e: IOException) {
            return null
        }
    }

    /** Appends metadata entries to the model (a protobuf message may be extended at its end). */
    fun append(f: File, entries: Map<String, String>) {
        if (entries.isEmpty()) return
        val out = ByteArrayOutputStream()
        for ((k, v) in entries) {
            val e = ByteArrayOutputStream()
            field(e, 1, k.toByteArray())
            field(e, 2, v.toByteArray())
            field(out, 14, e.toByteArray())
        }
        FileOutputStream(f, true).use { it.write(out.toByteArray()) }
    }

    /** A Git LFS placeholder (a few hundred bytes of text) instead of the real file. */
    fun isLfsPointer(f: File) = f.length() in 1..1024 &&
        f.inputStream().use { String(it.readBytes(), Charsets.UTF_8) }.startsWith("version https://git-lfs")

    private fun entry(buf: ByteArray): Pair<String, String>? {
        var i = 0
        fun vi(): Long {
            var r = 0L
            var s = 0
            while (true) {
                if (i >= buf.size || s > 63) throw EOFException()
                val b = buf[i++].toInt() and 0xff
                r = r or ((b and 0x7f).toLong() shl s)
                s += 7
                if (b < 0x80) return r
            }
        }
        var k: String? = null
        var v: String? = null
        try {
            while (i < buf.size) {
                val tag = vi()
                when ((tag and 7).toInt()) {
                    0 -> vi()
                    2 -> {
                        val n = vi().toInt()
                        if (n < 0 || i + n > buf.size) return null
                        val s = String(buf, i, n, Charsets.UTF_8)
                        i += n
                        when ((tag ushr 3).toInt()) { 1 -> k = s; 2 -> v = s }
                    }
                    else -> return null
                }
            }
        } catch (e: EOFException) {
            return null
        }
        return if (k != null) k!! to (v ?: "") else null
    }

    private fun varint(raf: RandomAccessFile): Long {
        var r = 0L
        var s = 0
        while (true) {
            val b = raf.read()
            if (b < 0 || s > 63) throw EOFException()
            r = r or ((b and 0x7f).toLong() shl s)
            s += 7
            if (b < 0x80) return r
        }
    }

    private fun field(o: OutputStream, n: Int, data: ByteArray) {
        writeVarint(o, (n shl 3 or 2).toLong())
        writeVarint(o, data.size.toLong())
        o.write(data)
    }

    private fun writeVarint(o: OutputStream, value: Long) {
        var v = value
        while (v >= 0x80) {
            o.write(((v and 0x7f) or 0x80).toInt())
            v = v ushr 7
        }
        o.write(v.toInt())
    }
}

/**
 * Voices the user brings: sherpa-onnx voice packages (VITS, Matcha, Kokoro, Kitten), as an archive, a folder
 * or loose files, and raw Piper voices (.onnx + .onnx.json), which get the metadata and token list sherpa-onnx
 * expects. Each lives in files/voices/custom-xxxx with a pack.json describing it.
 */
object CustomVoices {
    const val PREFIX = "custom-"
    /** The running import's progress, under this id in [VoiceDownloads]. */
    const val JOB = "voice-import"
    private const val MAX_FILES = 20_000
    private const val MAX_BYTES = 4L shl 30
    private const val MB = 1_048_576L

    class Problem(message: String) : IOException(message)

    /** A picked file: [path] is its name, or its path below a picked folder. [size] is -1 when unknown. */
    class Picked(val path: String, val size: Long, val open: () -> InputStream)

    fun isCustom(id: String?) = id != null && id.startsWith(PREFIX)

    // ------------------------------------------------------------------ installed packs

    fun list(c: Context): List<VoicePack> {
        val dirs = File(c.filesDir, "voices").listFiles { f -> f.isDirectory && f.name.startsWith(PREFIX) } ?: return emptyList()
        return dirs.mapNotNull { load(c, it.name) }.sortedBy { it.createdAt }
    }

    fun load(c: Context, id: String): VoicePack? {
        if (!isCustom(id) || id.contains('/') || id.contains("..")) return null
        val dir = VoicePacks.dir(c, id)
        if (!File(dir, ".installed").exists()) return null
        return try {
            fromJson(id, JSONObject(File(dir, "pack.json").readText()))
        } catch (e: Exception) {
            null
        }
    }

    fun rename(c: Context, id: String, name: String) {
        val f = File(VoicePacks.dir(c, id), "pack.json")
        val json = JSONObject(f.readText())
        json.put("name", cleanName(name).ifEmpty { json.optString("name") })
        f.writeText(json.toString())
    }

    /** Set while the speech process loads a pack; still there next time means loading it crashed. */
    fun loadingMarker(c: Context, id: String) = File(VoicePacks.dir(c, id), ".loading")

    private fun cleanName(s: String) = s.replace(Regex("[\\p{Cntrl}]"), " ").trim().take(24)

    private fun fromJson(id: String, j: JSONObject): VoicePack {
        val kind = VoiceKind.valueOf(j.getString("kind"))
        val names = j.optJSONArray("speakers")?.let { a -> List(a.length()) { a.optString(it) } } ?: emptyList()
        val speakers = if (names.size > 1) names.mapIndexed { i, n -> Speaker(i, n.ifBlank { "${i + 1} 号" }) } else emptyList()
        val mb = j.optInt("mb", 1)
        val modelMb = j.optInt("modelMb", mb)
        val readsEnglish = j.optBoolean("readsEnglish", true)
        val language = j.optString("language")
        val chinese = isChinese(language)
        val english = Regex("english|^en", RegexOption.IGNORE_CASE).containsMatchIn(language)
        val blurb = buildString {
            append(listOfNotNull(
                j.optString("source").ifEmpty { kind.label },
                languageLabel(language),
                j.optInt("sampleRate").takeIf { it > 0 }?.let { khz(it) },
                if (speakers.size > 1) "${speakers.size} 个声线" else null,
            ).joinToString(" · "))
            append("。")
            when {
                english && !chinese && kind != VoiceKind.KOKORO -> append("看起来是英文声音，中文会被跳过。")
                !readsEnglish -> append("只读中文，英文单词会跳过（常见名字和缩写会换成中文读法）。")
            }
        }
        return VoicePack(
            id = id, name = j.optString("name").ifEmpty { "导入的声音" }, blurb = blurb,
            note = "你自己导入的声音，只在这台手机上。请留意它的使用许可。",
            kind = kind, downloads = emptyList(), diskMb = mb,
            lexicons = j.strings("lexicons"), fsts = j.strings("fsts"), fars = j.strings("fars"),
            speakers = speakers, threads = if (modelMb > 120 || kind == VoiceKind.KOKORO) 4 else 2,
            baseSpeed = j.optDouble("baseSpeed", 1.0).toFloat().coerceIn(0.5f, 2f),
            heavy = modelMb > 150 || kind == VoiceKind.KOKORO,
            readsEnglish = readsEnglish, custom = true, sharedEspeak = j.optBoolean("sharedEspeak"),
            createdAt = j.optLong("created"),
        )
    }

    /** 22050 -> "22.05kHz", 44100 -> "44.1kHz", 24000 -> "24kHz". */
    internal fun khz(rate: Int) = "%.2f".format(java.util.Locale.US, rate / 1000.0).trimEnd('0').trimEnd('.') + "kHz"

    private fun JSONObject.strings(key: String) = optJSONArray(key)?.let { a -> List(a.length()) { a.getString(it) } } ?: emptyList()

    private fun isChinese(language: String) = Regex("chinese|mandarin|cantonese|^zh|cmn|中文|普通话", RegexOption.IGNORE_CASE).containsMatchIn(language)

    private fun languageLabel(language: String): String? {
        if (language.isBlank()) return null
        val zh = isChinese(language)
        val en = Regex("english|^en", RegexOption.IGNORE_CASE).containsMatchIn(language)
        return when {
            zh && en -> "中英"
            zh -> "中文"
            en -> "英文"
            else -> language.take(16)
        }
    }

    private val VoiceKind.label get() = when (this) {
        VoiceKind.VITS -> "VITS"
        VoiceKind.MATCHA -> "Matcha"
        VoiceKind.KOKORO -> "Kokoro"
        VoiceKind.KITTEN -> "Kitten"
        VoiceKind.ZIPVOICE -> "ZipVoice"
        VoiceKind.ASR -> "ASR"
    }

    // ------------------------------------------------------------------ importing in the background

    @Volatile private var cancelled = false
    /** The pack the last import made, until the voice screen has greeted it. */
    @Volatile var justImported: String? = null

    val running get() = VoiceDownloads.state(JOB).let { it is VoiceDownloads.State.Running || it is VoiceDownloads.State.Queued }

    /** Runs an import on its own thread; [collect] lists the picked files there (walking a folder can take a while). */
    fun start(c: Context, collect: () -> List<Picked>, done: () -> Unit = {}) {
        if (running) return
        val app = c.applicationContext
        cancelled = false
        VoiceDownloads.set(JOB, VoiceDownloads.State.Running(0, 0, "读取中"))
        thread(name = "voice-import") {
            try {
                val pack = import(app, collect(), builtinDicts(app),
                    progress = { done, total, phase -> VoiceDownloads.set(JOB, VoiceDownloads.State.Running(done, total, phase)) },
                    cancelled = { cancelled })
                justImported = pack.id
                VoiceDownloads.set(JOB, VoiceDownloads.State.Idle)
            } catch (e: VoicePacks.Cancelled) {
                VoiceDownloads.set(JOB, VoiceDownloads.State.Idle)
            } catch (e: Problem) {
                VoiceDownloads.set(JOB, VoiceDownloads.State.Failed(e.message ?: "导入失败"))
            } catch (e: Throwable) {
                val msg = e.message ?: e.javaClass.simpleName
                val text = if (msg.contains("ENOSPC") || msg.contains("No space", true)) "手机空间不够了，清理一些空间再试" else "导入失败：$msg"
                Diagnostics.note(app, "导入语音包失败：$msg")
                VoiceDownloads.set(JOB, VoiceDownloads.State.Failed(text))
            } finally {
                try { done() } catch (_: Exception) {}
            }
        }
    }

    fun cancel() { cancelled = true }

    /** Which espeak-ng dictionaries ship with the built-in voice (other languages need their own). */
    fun builtinDicts(c: Context) = (try { c.assets.list("tts/espeak-ng-data") } catch (e: IOException) { null } ?: emptyArray())
        .filter { it.endsWith("_dict") }.toSet()

    // ------------------------------------------------------------------ importing

    /** Unpacks, recognises and installs [picked] as a new voice. Blocking. */
    fun import(c: Context, picked: List<Picked>, builtinDicts: Set<String>,
               progress: (Long, Long, String) -> Unit, cancelled: () -> Boolean): VoicePack {
        if (picked.isEmpty()) throw Problem("没有选中文件")
        val voices = File(c.filesDir, "voices")
        val staging = File(voices, ".import")
        staging.deleteRecursively()
        staging.mkdirs()
        try {
            val total = picked.sumOf { maxOf(0L, it.size) }
            val free = c.filesDir.usableSpace
            val need = total * 2 + 60 * MB
            if (total > 0 && free in 1 until need) {
                throw Problem("手机空间不够：导入大约需要 ${need / MB} MB，现在只剩 ${free / MB} MB")
            }
            var done = 0L
            val budget = Budget()
            for ((i, p) in picked.withIndex()) {
                if (cancelled()) throw VoicePacks.Cancelled()
                val base = done
                val counting = { n: Long -> progress(base + n, total, "读取中") }
                unpack(p, staging, "a$i", budget, counting, cancelled)
                done += maxOf(0L, p.size)
            }
            progress(total, total, "识别中")
            val plan = plan(staging, builtinDicts, picked.singleOrNull()?.path)
            if (cancelled()) throw VoicePacks.Cancelled()
            progress(total, total, "安装中")
            return install(c, plan)
        } finally {
            staging.deleteRecursively()
        }
    }

    private class Budget(var files: Int = 0, var bytes: Long = 0)

    private fun unpack(p: Picked, staging: File, slot: String, budget: Budget, progress: (Long) -> Unit, cancelled: () -> Boolean) {
        val name = p.path.substringAfterLast('/')
        val raw = Counting(p.open(), progress)
        BufferedInputStream(raw, 1 shl 16).use { input ->
            input.mark(600)
            val head = ByteArray(512)
            var got = 0
            while (got < head.size) {
                val n = input.read(head, got, head.size - got)
                if (n < 0) break
                got += n
            }
            input.reset()
            fun at(i: Int, vararg b: Int) = got >= i + b.size && b.indices.all { head[i + it].toInt() and 0xff == b[it] }
            val archive: ArchiveInputStream<out ArchiveEntry>? = try { when {
                at(0, 'B'.code, 'Z'.code, 'h'.code) -> TarArchiveInputStream(BZip2CompressorInputStream(input, true))
                at(0, 0x1f, 0x8b) -> TarArchiveInputStream(GzipCompressorInputStream(input, true))
                at(0, 'P'.code, 'K'.code, 3, 4) -> ZipArchiveInputStream(input, "UTF-8", true, true)
                at(257, 'u'.code, 's'.code, 't'.code, 'a'.code, 'r'.code) -> TarArchiveInputStream(input)
                at(0, 0xfd, '7'.code, 'z'.code, 'X'.code, 'Z'.code) -> throw Problem("「$name」是 .xz 压缩包，暂时解不开。请换成 .tar.bz2 / .tar.gz / .zip，或者解压后用“选择文件夹”导入。")
                at(0, '7'.code, 'z'.code, 0xbc, 0xaf, 0x27, 0x1c) -> throw Problem("「$name」是 7z 压缩包，暂时解不开。请换成 .zip / .tar.bz2，或者解压后用“选择文件夹”导入。")
                at(0, 'R'.code, 'a'.code, 'r'.code, '!'.code) -> throw Problem("「$name」是 rar 压缩包，暂时解不开。请换成 .zip / .tar.bz2，或者解压后用“选择文件夹”导入。")
                else -> null
            } } catch (e: Problem) {
                throw e
            } catch (e: IOException) {
                throw Problem("「$name」解不开：可能没下载完整（${(e.message ?: "").take(80)}）")
            }
            if (archive == null) {
                val out = safeFile(staging, p.path) ?: throw Problem("文件名「${p.path}」不对劲，没有导入")
                budget.files++
                copy(input, out, budget, cancelled)
                return
            }
            val into = File(staging, slot)
            try {
                var any = false
                while (true) {
                    val entry = archive.nextEntry ?: break
                    if (cancelled()) throw VoicePacks.Cancelled()
                    val regular = when (entry) {
                        is TarArchiveEntry -> entry.isFile
                        is ZipArchiveEntry -> !entry.isDirectory && !entry.isUnixSymlink
                        else -> !entry.isDirectory
                    }
                    if (!regular || !archive.canReadEntryData(entry)) continue
                    val path = entry.name.replace('\\', '/')
                    val base = path.substringAfterLast('/')
                    if (path.startsWith("__MACOSX/") || base.startsWith("._") || base == ".DS_Store") continue
                    val out = safeFile(into, path) ?: continue   // never write outside the import folder
                    if (++budget.files > MAX_FILES) throw Problem("「$name」里的文件太多了（超过 $MAX_FILES 个），不像是一个语音包")
                    copy(archive, out, budget, cancelled)
                    any = true
                }
                if (!any) throw Problem("「$name」是空的压缩包")
            } catch (e: Problem) {
                throw e
            } catch (e: VoicePacks.Cancelled) {
                throw e
            } catch (e: IOException) {
                val msg = e.message ?: ""
                if (msg.contains("ENOSPC") || msg.contains("No space", true)) throw e
                throw Problem("「$name」解不开：可能没下载完整，或者不是 tar / zip 压缩包（${msg.take(80)}）")
            }
        }
    }

    /** [path] below [root], or null if it would leave it. */
    private fun safeFile(root: File, path: String): File? {
        val parts = path.split('/').filter { it.isNotEmpty() && it != "." }
        if (parts.isEmpty() || parts.any { it == ".." }) return null
        val f = File(root, parts.joinToString("/"))
        return if (f.canonicalPath.startsWith(root.canonicalPath + File.separator)) f else null
    }

    private fun copy(input: InputStream, out: File, budget: Budget, cancelled: () -> Boolean) {
        out.parentFile?.mkdirs()
        FileOutputStream(out).use { o ->
            val buf = ByteArray(1 shl 16)
            while (true) {
                val n = input.read(buf)
                if (n < 0) break
                budget.bytes += n
                if (budget.bytes > MAX_BYTES) throw Problem("解开后超过 ${MAX_BYTES / MB / 1024} GB，太大了，不像是手机能跑的语音包")
                if (cancelled()) throw VoicePacks.Cancelled()
                o.write(buf, 0, n)
            }
        }
    }

    private class Counting(input: InputStream, val report: (Long) -> Unit) : FilterInputStream(input) {
        private var count = 0L
        private var last = 0L
        override fun read(): Int = super.read().also { if (it >= 0) add(1) }
        override fun read(b: ByteArray, off: Int, len: Int): Int = super.read(b, off, len).also { if (it > 0) add(it.toLong()) }
        private fun add(n: Long) {
            count += n
            if (count - last > 512 * 1024) { last = count; report(count) }
        }
    }

    // ------------------------------------------------------------------ recognising

    /** What was found, ready to install. */
    internal class Plan(
        val kind: VoiceKind,
        val model: File,
        val tokens: File?,
        /** Piper's config: tokens are written from it, and the model gets sherpa-onnx's metadata. */
        val piper: JSONObject?,
        val addMeta: Map<String, String>,
        val vocoder: File?,
        val voices: File?,
        val lexicons: List<File>,
        val fsts: List<File>,
        val fars: List<File>,
        val dict: File?,
        val espeak: File?,
        val sharedEspeak: Boolean,
        val name: String,
        val source: String,
        val language: String,
        val sampleRate: Int,
        val speakers: List<String>,
        val readsEnglish: Boolean,
        val baseSpeed: Float,
    )

    private val CLONING = listOf("zipvoice", "pocket", "supertonic", "cosyvoice", "f5", "index", "spark", "megatts", "maskgct")
    /** sherpa-onnx's model_type ("vits", "matcha-tts", "kokoro", "kitten-tts", ...) -> how to load it. */
    internal fun kindOf(type: String?): VoiceKind? {
        val t = type?.lowercase()?.trim() ?: return null
        return when {
            t.startsWith("kokoro") -> VoiceKind.KOKORO
            t.startsWith("kitten") -> VoiceKind.KITTEN
            t.startsWith("matcha") -> VoiceKind.MATCHA
            t == "vits" || t.endsWith("-vits") || t.startsWith("vits") -> VoiceKind.VITS
            else -> null
        }
    }

    private class Onnx(val file: File, val meta: Map<String, String>?, val piper: JSONObject?) {
        val type get() = meta?.get("model_type")?.lowercase()?.trim()
        val kind: VoiceKind? get() = kindOf(type) ?: if (type.isNullOrEmpty() && piper != null) VoiceKind.VITS else null
        /** The model's name without precision or step-count suffixes, to tell variants of one voice from different voices. */
        val family get() = file.parentFile!!.path + "/" + file.name.removeSuffix(".onnx").lowercase()
            .replace(Regex("[._-](int8|fp16|fp32|q8|quant|quantized|uint8)$"), "")
            .replace(Regex("[._-]steps?[._-]?\\d+$"), "")
    }

    internal fun plan(staging: File, builtinDicts: Set<String>, pickedName: String? = null): Plan {
        val all = staging.walkTopDown()
            .onEnter { d -> d.name != "espeak-ng-data" && d.name != "dict" }
            .filter { it.isFile }
            .toList()
        val onnxFiles = all.filter { it.name.endsWith(".onnx", ignoreCase = true) }
        if (onnxFiles.isEmpty()) {
            val training = all.firstOrNull { f -> listOf(".pth", ".pt", ".ckpt", ".safetensors").any { f.name.endsWith(it, true) } }
            throw Problem(
                if (training != null) "这里面是训练用的模型（${training.name}），手机上用不了。需要导出好的 .onnx 模型，比如 sherpa-onnx 打包好的声音，或 Piper 的声音。"
                else "没找到 .onnx 模型文件。请选 sherpa-onnx 的语音压缩包，或 Piper 声音的 .onnx 和 .onnx.json 两个文件。"
            )
        }
        val real = onnxFiles.filterNot { OnnxMeta.isLfsPointer(it) }
        if (real.isEmpty()) {
            throw Problem("「${onnxFiles.first().name}」只是 Git LFS 的占位文件（几百字节），不是真正的模型。请在网页上点下载按钮拿到真正的文件（通常有几十 MB）再导入。")
        }
        val models = real.map { f -> Onnx(f, OnnxMeta.read(f), piperConfig(f)) }
        val broken = models.filter { it.meta == null }
        if (broken.size == models.size) {
            throw Problem("「${broken.first().file.name}」不是有效的 ONNX 模型，可能没下载完整，再下载一次试试。")
        }
        val acoustic = models.filter { it.kind != null }
        if (acoustic.isEmpty()) {
            val cloning = models.firstNotNullOfOrNull { m -> m.type?.takeIf { t -> CLONING.any { t.contains(it) } } }
            val piperLike = models.firstOrNull { Regex("^[a-z]{2,3}_[A-Z]{2}-.+-(x_low|low|medium|high)\\.onnx$").matches(it.file.name) }
            throw Problem(when {
                cloning != null -> "这是需要参考录音的「克隆声音」模型（$cloning），暂时不支持导入。"
                piperLike != null -> "这像是 Piper 的声音，但还缺同名的配置文件「${piperLike.file.name}.json」。请把它和 .onnx 一起选上。"
                else -> "没认出「${models.first().file.name}」是哪种语音模型。目前支持：sherpa-onnx 打包的 VITS / Matcha / Kokoro / Kitten 声音（一般是 .tar.bz2 压缩包），" +
                    "以及 Piper 的声音（.onnx 和 .onnx.json 一起选）。"
            })
        }
        val families = acoustic.groupBy { it.kind to it.family }
        if (families.size > 1) {
            throw Problem("选中的文件里不止一个声音（${families.values.joinToString("、") { it.first().file.name }}），一次请只导入一个。")
        }
        val variants = families.values.first()
        val chosen = choose(variants)
        val kind = chosen.kind!!
        val root = chosen.file.parentFile!!
        val meta = chosen.meta ?: emptyMap()
        val piper = chosen.piper
        if (chosen.meta == null) throw Problem("「${chosen.file.name}」不是有效的 ONNX 模型，可能没下载完整。")

        val modelMb = chosen.file.length() / MB
        if (modelMb > 1024) throw Problem("模型有 $modelMb MB，手机上跑不动。请找小一些的版本（比如 int8 量化版）。")

        // Piper's own export: check it uses espeak phonemes, then work out the metadata sherpa-onnx needs
        val addMeta = LinkedHashMap<String, String>()
        if (piper != null && meta["model_type"].isNullOrEmpty()) {
            val phonemes = piper.optString("phoneme_type", "espeak").ifEmpty { "espeak" }
            if (phonemes != "espeak") throw Problem("这个 Piper 声音用的是「$phonemes」音素，目前只支持 espeak 音素的声音。")
            if (piper.optJSONObject("phoneme_id_map") == null) throw Problem("Piper 配置文件里缺少 phoneme_id_map，可能不是这个模型的配置。")
            val lang = piper.optJSONObject("language")
            val wanted = linkedMapOf(
                "model_type" to "vits",
                "comment" to "piper",
                "language" to (lang?.optString("name_english")?.ifEmpty { null } ?: lang?.optString("code") ?: ""),
                "voice" to (piper.optJSONObject("espeak")?.optString("voice") ?: "en-us"),
                "has_espeak" to "1",
                "n_speakers" to piper.optInt("num_speakers", 1).toString(),
                "sample_rate" to (piper.optJSONObject("audio")?.optInt("sample_rate", 22050) ?: 22050).toString(),
            )
            for ((k, v) in wanted) if (!meta.containsKey(k)) addMeta[k] = v
        }
        val allMeta = meta + addMeta

        val tokens = File(root, "tokens.txt").takeIf { it.isFile }
        if (tokens == null && piper?.optJSONObject("phoneme_id_map") == null) {
            throw Problem("缺少 tokens.txt（和模型放在一起的符号表），请把它也一起选上，或者直接导入整个压缩包。")
        }
        val voices = File(root, "voices.bin").takeIf { it.isFile }
        if ((kind == VoiceKind.KOKORO || kind == VoiceKind.KITTEN) && voices == null) {
            throw Problem("${kind.label} 模型还需要 voices.bin（声线文件），请把它也一起选上，或者直接导入整个压缩包。")
        }
        val vocoder = if (kind == VoiceKind.MATCHA) {
            val others = models.filter { it !in variants && it.meta != null && it.kind == null }
            others.sortedBy { o ->
                val n = o.file.name.lowercase()
                when { n.contains("vocos") -> 0; n.contains("hifigan") -> 1; n.contains("vocoder") -> 2; else -> 3 }
            }.firstOrNull()?.file ?: throw Problem("Matcha 模型还需要一个声码器才能出声（比如 vocos-22khz-univ.onnx，在 sherpa-onnx 的 vocoder-models 里可以下载）。" +
                "请把它和模型压缩包一起选上。")
        } else null

        val lexicons = (root.listFiles { f -> f.isFile && Regex("^lexicon.*\\.txt$", RegexOption.IGNORE_CASE).matches(f.name) } ?: emptyArray())
            .sortedBy { it.name }
            .let { list -> if (list.any { it.name.contains("us-en") }) list.filterNot { it.name.contains("gb-en") } else list }
        fun rules(ext: String) = (root.listFiles { f -> f.isFile && f.name.endsWith(ext, ignoreCase = true) } ?: emptyArray())
            .sortedWith(compareBy({ f -> listOf("date", "phone", "number").indexOfFirst { f.name.contains(it) }.let { if (it < 0) 9 else it } }, { it.name }))
        val dict = File(root, "dict").takeIf { it.isDirectory }
        val ownEspeak = File(root, "espeak-ng-data").takeIf { it.isDirectory && (it.list()?.isNotEmpty() == true) }
        val needsEspeak = kind == VoiceKind.KOKORO || kind == VoiceKind.KITTEN || allMeta["has_espeak"] == "1" || piper != null
        var shared = false
        if (needsEspeak && ownEspeak == null) {
            val voice = (allMeta["voice"] ?: "en-us").lowercase()
            val dictName = voice.substringBefore('-').substringBefore('_') + "_dict"
            if (dictName !in builtinDicts) {
                throw Problem("这个声音要用到 espeak-ng 的「$voice」语言数据，App 里只带了中文和英文的。" +
                    "请改用 sherpa-onnx 打包好的压缩包（里面带 espeak-ng-data 文件夹），比如 vits-piper-…tar.bz2。")
            }
            shared = true
        }

        // what she can read: espeak spells out anything; a lexicon only knows the words in it
        val readsEnglish = when {
            kind == VoiceKind.KOKORO || kind == VoiceKind.KITTEN -> true
            needsEspeak -> true
            lexicons.isNotEmpty() -> lexicons.any { hasLatinWords(it) }
            else -> true
        }
        val language = allMeta["language"].orEmpty().ifEmpty {
            when {
                lexicons.any { it.name.contains("zh") } && lexicons.any { it.name.contains("en") } -> "Chinese+English"
                lexicons.isNotEmpty() && !readsEnglish -> "Chinese"
                else -> ""
            }
        }
        val n = (allMeta["n_speakers"]?.toIntOrNull() ?: piper?.optInt("num_speakers", 1) ?: 1).coerceIn(1, 2000)
        val names = MutableList(n) { "" }
        allMeta["speaker_names"]?.split(',')?.forEachIndexed { i, s -> if (i < n) names[i] = s.trim() }
        piper?.optJSONObject("speaker_id_map")?.let { m ->
            for (k in m.keys()) { val i = m.optInt(k, -1); if (i in 0 until n) names[i] = k }
        }
        val lengthScale = piper?.optJSONObject("inference")?.optDouble("length_scale", 1.0) ?: 1.0
        val source = when {
            piper != null || allMeta["comment"] == "piper" -> "Piper"
            allMeta["comment"]?.contains("melo", true) == true -> "MeloTTS"
            else -> kind.label
        }
        return Plan(
            kind = kind, model = chosen.file, tokens = tokens, piper = piper, addMeta = addMeta,
            vocoder = vocoder, voices = voices, lexicons = lexicons, fsts = rules(".fst"),
            // big .far grammars (aishell3 has a 173 MB one) cost too much memory on a phone; the .fst rules cover numbers and dates
            fars = rules(".far").filter { it.length() <= 20 * MB },
            dict = dict, espeak = ownEspeak, sharedEspeak = shared,
            name = guessName(staging, chosen.file, piper, pickedName), source = source, language = language,
            sampleRate = allMeta["sample_rate"]?.toIntOrNull() ?: 0, speakers = if (n > 1) names else emptyList(),
            readsEnglish = readsEnglish, baseSpeed = if (lengthScale > 0) (1 / lengthScale).toFloat() else 1f,
        )
    }

    /** Of several precisions or step counts of one model: three Matcha steps, else full precision unless it's big. */
    private fun choose(variants: List<Onnx>): Onnx {
        if (variants.size == 1) return variants[0]
        val steps = variants.associateWith { Regex("steps?[._-]?(\\d+)\\.onnx$", RegexOption.IGNORE_CASE).find(it.file.name)?.groupValues?.get(1)?.toIntOrNull() }
        if (steps.values.any { it != null }) {
            return steps.entries.firstOrNull { it.value == 3 }?.key ?: steps.entries.filter { it.value != null }.minBy { it.value!! }.key
        }
        val int8 = variants.filter { Regex("int8|q8|quant", RegexOption.IGNORE_CASE).containsMatchIn(it.file.name) }
        val full = variants.filter { it !in int8 && !it.file.name.contains("fp16", true) }
        val best = full.minByOrNull { it.file.length() }
        return when {
            best != null && (int8.isEmpty() || best.file.length() <= 120 * MB) -> best
            int8.isNotEmpty() -> int8.minBy { it.file.length() }
            else -> variants.minBy { it.file.length() }
        }
    }

    /** Piper's "<model>.onnx.json" (or, when the model is alone in its folder, any .json there holding a phoneme map). */
    private fun piperConfig(model: File): JSONObject? {
        val dir = model.parentFile ?: return null
        val alone = (dir.listFiles { f -> f.isFile && f.name.endsWith(".onnx", true) }?.size ?: 0) == 1
        val candidates = listOf(File(dir, model.name + ".json"), File(dir, model.name.removeSuffix(".onnx") + ".json")) +
            if (!alone) emptyList() else (dir.listFiles { f -> f.isFile && f.name.endsWith(".json", true) } ?: emptyArray()).sortedBy { it.name }
        for (f in candidates.distinct()) {
            if (!f.isFile || f.length() > 4 * MB) continue
            val j = try { JSONObject(f.readText()) } catch (e: Exception) { continue }
            if (j.has("phoneme_id_map")) return j
        }
        return null
    }

    private fun hasLatinWords(lexicon: File): Boolean = try {
        lexicon.bufferedReader().useLines { lines -> lines.any { it.isNotEmpty() && it[0].lowercaseChar() in 'a'..'z' } }
    } catch (e: IOException) {
        true
    }

    private fun guessName(staging: File, model: File, piper: JSONObject?, pickedName: String?): String {
        val generic = Regex("^(model|vits|matcha|kokoro|kitten|tts)([._-].*)?\\.onnx$", RegexOption.IGNORE_CASE).matches(model.name)
        val folder = generateSequence(model.parentFile) { it.parentFile }
            .takeWhile { it != staging && it.parentFile != null }
            .firstOrNull { !Regex("^a\\d+$").matches(it.name) }?.name
        val picked = pickedName?.substringAfterLast('/')?.replace(Regex("\\.(tar\\.bz2|tar\\.gz|tbz2|tgz|tar|zip|onnx)$", RegexOption.IGNORE_CASE), "")
        val raw = when {
            !generic -> model.name.removeSuffix(".onnx")
            folder != null -> folder
            picked != null -> picked
            else -> piper?.optString("dataset").orEmpty().ifEmpty { "导入的声音" }
        }
        return cleanName(raw.removePrefix("sherpa-onnx-").removePrefix("vits-piper-").removePrefix("vits-"))
            .ifEmpty { "导入的声音" }
    }

    // ------------------------------------------------------------------ installing

    internal fun install(c: Context, plan: Plan): VoicePack {
        val id = PREFIX + UUID.randomUUID().toString().replace("-", "").take(10)
        val target = VoicePacks.dir(c, id)
        val tmp = File(target.parentFile, "$id.tmp")
        tmp.deleteRecursively()
        tmp.mkdirs()
        try {
            fun put(f: File, name: String) {
                val out = File(tmp, name)
                if (!f.renameTo(out)) {
                    if (f.isDirectory) f.copyRecursively(out, overwrite = true) else f.copyTo(out, overwrite = true)
                }
            }
            put(plan.model, "model.onnx")
            if (plan.addMeta.isNotEmpty()) OnnxMeta.append(File(tmp, "model.onnx"), plan.addMeta)
            if (plan.tokens != null) put(plan.tokens, "tokens.txt") else writeTokens(plan.piper!!, File(tmp, "tokens.txt"))
            plan.vocoder?.let { put(it, "vocoder.onnx") }
            plan.voices?.let { put(it, "voices.bin") }
            val reserved = setOf("model.onnx", "tokens.txt", "vocoder.onnx", "voices.bin", "pack.json")
            for (f in plan.lexicons + plan.fsts + plan.fars) if (f.name !in reserved) put(f, f.name)
            plan.dict?.let { put(it, "dict") }
            plan.espeak?.let { put(it, "espeak-ng-data") }
            val modelMb = (File(tmp, "model.onnx").length() / MB).toInt()
            val mb = (tmp.walkTopDown().filter { it.isFile }.sumOf { it.length() } / MB).toInt()
            val json = JSONObject()
                .put("name", plan.name)
                .put("kind", plan.kind.name)
                .put("source", plan.source)
                .put("language", plan.language)
                .put("sampleRate", plan.sampleRate)
                .put("lexicons", JSONArray(plan.lexicons.map { it.name }.filter { it !in reserved }))
                .put("fsts", JSONArray(plan.fsts.map { it.name }.filter { it !in reserved }))
                .put("fars", JSONArray(plan.fars.map { it.name }.filter { it !in reserved }))
                .put("speakers", JSONArray(plan.speakers))
                .put("sharedEspeak", plan.sharedEspeak)
                .put("readsEnglish", plan.readsEnglish)
                .put("baseSpeed", plan.baseSpeed.toDouble())
                .put("mb", maxOf(1, mb))
                .put("modelMb", maxOf(1, modelMb))
                .put("created", System.currentTimeMillis())
            File(tmp, "pack.json").writeText(json.toString())
            target.deleteRecursively()
            if (!tmp.renameTo(target)) throw IOException("无法移动文件")
            File(target, ".installed").writeText("custom")
        } catch (e: Exception) {
            tmp.deleteRecursively()
            throw e
        }
        return load(c, id) ?: throw IOException("安装后读不到这个语音包")
    }

    /** sherpa-onnx's token list from Piper's phoneme map ("symbol id" per line; the space symbol keeps its space). */
    private fun writeTokens(piper: JSONObject, out: File) {
        val map = piper.getJSONObject("phoneme_id_map")
        val lines = map.keys().asSequence()
            .filter { k -> k.isNotEmpty() && '\n' !in k && '\r' !in k }
            .mapNotNull { k -> (map.optJSONArray(k)?.optInt(0, -1) ?: -1).takeIf { it >= 0 }?.let { it to k } }
            .sortedBy { it.first }
            .map { (i, k) -> "$k $i" }
            .toList()
        if (lines.isEmpty()) throw Problem("Piper 配置文件里的 phoneme_id_map 是空的")
        out.writeText(lines.joinToString("\n", postfix = "\n"))
    }
}
