package com.orangeflower.pet

import android.content.Context
import android.os.Handler
import android.os.Looper
import org.apache.commons.compress.archivers.tar.TarArchiveInputStream
import org.apache.commons.compress.compressors.bzip2.BZip2CompressorInputStream
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/** [ZIPVOICE] imitates a voice from a short clip that comes with the pack (reference.wav and its words in reference.txt). */
enum class VoiceKind { VITS, MATCHA, KOKORO, KITTEN, ZIPVOICE, ASR }

/** One file to fetch: a .tar.bz2 archive (extracted) or a single file saved as [saveAs]. */
class VoiceDownload(val url: String, val sha256: String, val bytes: Long, val saveAs: String? = null)

/**
 * A downloadable voice. Archives are fetched from the sherpa-onnx project's GitHub releases,
 * checked against a pinned SHA-256 and unpacked into the app's private files.
 */
class VoicePack(
    val id: String,
    val name: String,
    val blurb: String,
    /** Licence and other fine print. */
    val note: String,
    val kind: VoiceKind,
    val downloads: List<VoiceDownload>,
    /** Approximate size once installed, in MB. */
    val diskMb: Int,
    /** Archive entries to keep (paths below the archive's top folder); entries ending in "/" keep a folder. */
    val keep: List<String> = emptyList(),
    /** Archive file name -> installed name. */
    val rename: Map<String, String> = emptyMap(),
    val lexicons: List<String> = emptyList(),
    val fsts: List<String> = emptyList(),
    val speakers: List<Speaker> = emptyList(),
    val defaultSid: Int = 0,
    val threads: Int = 2,
    /** Multiplies the user's speed setting (some voices are naturally slow). */
    val baseSpeed: Float = 1f,
    /** Needs a fast phone. */
    val heavy: Boolean = false,
    /** False for Chinese-only voices, which skip Latin letters (see Voice.chineseReading). */
    val readsEnglish: Boolean = true,
    /** Imported by the user (see [CustomVoices]). */
    val custom: Boolean = false,
    /** Uses the built-in voice's espeak-ng data instead of its own. */
    val sharedEspeak: Boolean = false,
    val fars: List<String> = emptyList(),
    val createdAt: Long = 0,
) {
    val downloadMb get() = (downloads.sumOf { it.bytes } / 1_048_576.0).let { Math.round(it).toInt() }
    /** Ships inside the app (only 华燕). */
    val builtin get() = downloads.isEmpty() && !custom
    val totalSpeakers get() = maxOf(1, speakers.size)
}

class Speaker(val sid: Int, val label: String)

object VoicePacks {
    const val BUILTIN = "huayan"
    const val CLAURIE = "claurie"
    private const val TTS = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/"
    private const val VOCODER = "https://github.com/k2-fsa/sherpa-onnx/releases/download/vocoder-models/"
    /** Voices made for this app, on the release page of the version that brought them (they stay there). */
    private const val OWN = "https://github.com/fsynadxy/claude-/releases/download/v1.7.0/"
    private val zhFsts = listOf("phone.fst", "date.fst", "number.fst")
    private const val BAKER_NOTE = "训练数据来自标贝（BZNSYP）开源中文语音库，仅限非商业使用。"

    /** The voices that come with the app or can be downloaded. */
    val catalog: List<VoicePack> = listOf(
        VoicePack(
            id = BUILTIN, name = "华燕",
            blurb = "内置的默认声音，温柔的中文女声，不用下载。",
            note = "piper 开源语音 zh_CN-huayan，训练数据 HuaYan_TTS（数据集许可未注明）。",
            kind = VoiceKind.VITS, downloads = emptyList(), diskMb = 80, baseSpeed = 1.05f,
        ),
        VoicePack(
            id = "xiaoya", name = "小雅",
            blurb = "清亮一些的中文女声，字正腔圆，合成很快。只读中文，英文单词会跳过（常见名字和缩写会换成中文读法）。",
            note = "piper 开源语音 zh_CN-xiao_ya。$BAKER_NOTE",
            kind = VoiceKind.VITS,
            downloads = listOf(VoiceDownload(TTS + "vits-piper-zh_CN-xiao_ya-medium.tar.bz2",
                "9396a3dffbb95b037acaa18094500f58d0db9a7c4f2689554e2539717cf0db65", 60_462_944)),
            diskMb = 65,
            keep = listOf("zh_CN-xiao_ya-medium.onnx", "tokens.txt", "lexicon.txt") + zhFsts,
            rename = mapOf("zh_CN-xiao_ya-medium.onnx" to "model.onnx"),
            lexicons = listOf("lexicon.txt"), fsts = zhFsts, readsEnglish = false,
        ),
        VoicePack(
            id = "chaowen", name = "超文",
            blurb = "声线偏低、沉稳的中文声音，合成很快。只读中文，英文单词会跳过（常见名字和缩写会换成中文读法）。",
            note = "piper 开源语音 zh_CN-chaowen，在小雅的基础上微调。$BAKER_NOTE",
            kind = VoiceKind.VITS,
            downloads = listOf(VoiceDownload(TTS + "vits-piper-zh_CN-chaowen-medium.tar.bz2",
                "1b69bdcf10bb6331c7f8a7591940febeb175c6bb86caa3802d96531f8e4ad211", 60_443_846)),
            diskMb = 65,
            keep = listOf("zh_CN-chaowen-medium.onnx", "tokens.txt", "lexicon.txt") + zhFsts,
            rename = mapOf("zh_CN-chaowen-medium.onnx" to "model.onnx"),
            lexicons = listOf("lexicon.txt"), fsts = zhFsts, readsEnglish = false,
        ),
        VoicePack(
            id = "baker", name = "标贝",
            blurb = "播音腔的中文女声，吐字清楚、起伏自然，合成很快。只读中文，英文单词会跳过（常见名字和缩写会换成中文读法）。",
            note = "Matcha-TTS（icefall）+ Vocos 声码器。$BAKER_NOTE",
            kind = VoiceKind.MATCHA,
            downloads = listOf(
                // upstream uploads some archives again from time to time (same files inside). Until the new size and
                // checksum are pinned here, they only download straight from GitHub and not through the mirrors.
                VoiceDownload(TTS + "matcha-icefall-zh-baker.tar.bz2",
                    "1ca24e187cdc5bbe2845dcc471ebbf469d49c462933cf665e8d3f0b0a7c13ea6", 75_452_562),
                VoiceDownload(VOCODER + "vocos-22khz-univ.onnx",
                    "0574a135aa1db2de6e181050db2ec528496cacd4a4701fc5d7faf9f9804c0081", 53_884_024, saveAs = "vocoder.onnx"),
            ),
            diskMb = 145,
            keep = listOf("model-steps-3.onnx", "tokens.txt", "lexicon.txt", "dict/") + zhFsts,
            rename = mapOf("model-steps-3.onnx" to "model.onnx"),
            lexicons = listOf("lexicon.txt"), fsts = zhFsts, readsEnglish = false,
        ),
        VoicePack(
            id = "melo", name = "Melo 中英",
            blurb = "自然的中文女声，夹着英文单词也读得顺；音质高（44.1kHz），合成稍慢。",
            note = "MeloTTS（MyShell，MIT 许可）。",
            kind = VoiceKind.VITS,
            downloads = listOf(VoiceDownload(TTS + "vits-melo-tts-zh_en.tar.bz2",
                "826530766943389dad1512371db97997f51676922039268178105d79b5db8217", 167_218_472)),
            diskMb = 185,
            keep = listOf("model.onnx", "tokens.txt", "lexicon.txt", "dict/") + zhFsts + "new_heteronym.fst",
            lexicons = listOf("lexicon.txt"), fsts = zhFsts + "new_heteronym.fst",
            threads = 4,
        ),
        VoicePack(
            id = "kokoro", name = "Kokoro 多声线",
            blurb = "最像真人的一档，有很多男女声线可以挑，中英文都能读。比较吃性能，开口前会多等一会儿。",
            note = "Kokoro-82M v1.1-zh（hexgrad，Apache-2.0）。",
            kind = VoiceKind.KOKORO,
            downloads = listOf(VoiceDownload(TTS + "kokoro-int8-multi-lang-v1_1.tar.bz2",
                "6ea79a9e7384721688b715d0fd4075a057559ca98e82b17760ead993918c777c", 147_082_503)),
            diskMb = 190,
            keep = listOf("model.int8.onnx", "voices.bin", "tokens.txt", "lexicon-us-en.txt", "lexicon-zh.txt",
                "date-zh.fst", "phone-zh.fst", "number-zh.fst", "dict/", "espeak-ng-data/"),
            rename = mapOf("model.int8.onnx" to "model.onnx"),
            lexicons = listOf("lexicon-us-en.txt", "lexicon-zh.txt"),
            fsts = listOf("date-zh.fst", "phone-zh.fst", "number-zh.fst"),
            speakers = KokoroVoices.list, defaultSid = KokoroVoices.DEFAULT,
            threads = 4, heavy = true,
        ),
        VoicePack(
            id = CLAURIE, name = "Claurie",
            blurb = "Claurie 自己的声音，低低的、懒懒的，中英文都能读。每句话都是现场照着她的音色合成的，很吃性能，开口前会多等一会儿；手机跟不上的话可以换成别的声音。",
            note = "AI 合成的声音，音色参考也是 AI 生成的，不是真人录音。ZipVoice-Distill（k2-fsa）+ Vocos，训练数据仅限非商业使用。",
            kind = VoiceKind.ZIPVOICE,
            downloads = listOf(VoiceDownload(OWN + "claurie-voice-1.tar.bz2",
                "e5018722026f8b3ecdeb034a7670b3e52e24e24ea4162e1d08c685eccbf6a668", 164_169_159)),
            diskMb = 170,
            keep = listOf("encoder.onnx", "decoder.onnx", "vocoder.onnx", "tokens.txt", "lexicon.txt", "reference.wav", "reference.txt"),
            lexicons = listOf("lexicon.txt"), sharedEspeak = true, baseSpeed = 0.95f,
            threads = 4, heavy = true,
        ),
    )

    /** Speech recognition for voice input (not a voice to speak with). */
    val ASR = VoicePack(
        id = "asr-sensevoice", name = "语音识别模型",
        blurb = "用来把你说的话变成文字：中文、英文、日文、韩文、粤语都能听懂，会自动加标点。完全在手机上识别，录音不会上传。",
        note = "SenseVoice Small（阿里巴巴 FunAudioLLM，FunASR 模型开源协议）。",
        kind = VoiceKind.ASR,
        downloads = listOf(VoiceDownload("https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17.tar.bz2",
            "7d1efa2138a65b0b488df37f8b89e3d91a60676e416f515b952358d83dfd347e", 163_002_883)),
        diskMb = 230,
        keep = listOf("model.int8.onnx", "tokens.txt"),
        rename = mapOf("model.int8.onnx" to "model.onnx"),
    )

    /** The catalog plus the voices the user imported. */
    fun all(c: Context): List<VoicePack> = catalog + CustomVoices.list(c)

    fun find(c: Context, id: String?): VoicePack? =
        if (CustomVoices.isCustom(id)) CustomVoices.load(c, id!!)
        else catalog.firstOrNull { it.id == id } ?: ASR.takeIf { it.id == id }

    /** Where a downloaded pack lives (the built-in voice is copied to files/tts by [Voice]). */
    fun dir(c: Context, id: String) = File(c.filesDir, "voices/$id")
    private fun partDir(c: Context) = File(c.filesDir, "voices/.part")
    private fun marker(c: Context, id: String) = File(dir(c, id), ".installed")

    fun isInstalled(c: Context, pack: VoicePack) = pack.builtin || marker(c, pack.id).exists()

    /** Bytes already downloaded towards [pack] (for resuming). */
    fun partialBytes(c: Context, pack: VoicePack) =
        pack.downloads.sumOf { d -> partFile(c, d).let { if (it.exists()) it.length() else 0L } }

    private fun partFile(c: Context, d: VoiceDownload) = File(partDir(c), d.url.substringAfterLast('/') + ".part")

    fun delete(c: Context, pack: VoicePack) {
        if (pack.builtin) return
        dir(c, pack.id).deleteRecursively()
        File(c.filesDir, "voices/${pack.id}.tmp").deleteRecursively()
        pack.downloads.forEach { partFile(c, it).delete() }
        if (VoiceSettings.packId(c) == pack.id) VoiceSettings.setPack(c, BUILTIN)
        if (pack.id == DefaultVoices.MELO) DefaultVoices.decline(c)   // deleted on purpose: don't fetch it again by itself
    }

    /** Whether an archive entry is kept, and under which name. */
    fun installedName(pack: VoicePack, entry: String): String? {
        val path = entry.substringAfter('/', "")   // drop the archive's top folder
        if (path.isEmpty() || path.endsWith("/")) return null
        val kept = pack.keep.any { k -> if (k.endsWith("/")) path.startsWith(k) else path == k }
        if (!kept) return null
        // espeak-ng: only the Chinese and English dictionaries
        val name = path.substringAfterLast('/')
        if (path.startsWith("espeak-ng-data/") && name.endsWith("_dict") && name != "cmn_dict" && name != "en_dict") return null
        return pack.rename[path] ?: path
    }

    // ------------------------------------------------------------------ downloading

    /** Download routes: GitHub, then two public mirrors that pass GitHub files through unchanged. */
    val routes = listOf("GitHub 直连" to "", "镜像 gh-proxy.com" to "https://gh-proxy.com/", "镜像 ghproxy.net" to "https://ghproxy.net/")

    class Cancelled : IOException("已取消")

    /** GitHub now serves a different file under the pinned name (re-uploaded upstream). */
    class Changed(val bytes: Long) : IOException("上游的文件换过了")

    /** GitHub has no file under that name any more. */
    class Gone : IOException("上游已经没有这个文件了")

    class TooBig : IOException("文件大得不正常")

    private fun fileName(d: VoiceDownload) = d.url.substringAfterLast('/')

    private fun manual(d: VoiceDownload) =
        "也可以用浏览器下载 ${fileName(d)}（sherpa-onnx 的 GitHub 发布页里有），再在本页“导入的声音”里导入。"

    /** A re-uploaded file may grow a little, but not without bound. */
    private fun looseLimit(d: VoiceDownload) = d.bytes * 2 + 100L * 1_048_576

    /**
     * Downloads (resuming partial files), verifies and installs [pack]. Blocking; call off the main thread.
     * [progress] gets (bytes done, bytes total, phase). [cancelled] is polled.
     */
    fun install(c: Context, pack: VoicePack, progress: (Long, Long, String) -> Unit, cancelled: () -> Boolean) {
        var total = pack.downloads.sumOf { it.bytes }
        val need = total + pack.diskMb * 1_048_576L - partialBytes(c, pack)
        val free = c.filesDir.usableSpace
        if (free < need + 50L * 1_048_576) {
            throw IOException("手机空间不够：需要约 ${need / 1_048_576 + 50} MB，现在只剩 ${free / 1_048_576} MB")
        }
        partDir(c).mkdirs()
        var before = 0L
        // files that are no longer the pinned ones: fetched from GitHub itself and checked by what is inside
        val replaced = mutableSetOf<VoiceDownload>()
        for (d in pack.downloads) {
            val part = partFile(c, d)
            val base = before
            val pinned = try {
                fetch(c, d, part, cancelled) { done -> progress(base + done, total, "下载中") }
                progress(base + d.bytes, total, "校验中")
                sha256(part) == d.sha256 || run { part.delete(); false }
            } catch (e: Changed) {
                false   // keep what is there: it may be the start of the new file from an earlier try
            }
            var size = d.bytes
            if (!pinned) {
                size = fetchChanged(d, part, cancelled) { done, all ->
                    total = pack.downloads.sumOf { if (it === d && all > 0) all else it.bytes }
                    progress(base + done, total, "下载中")
                }
                if (sha256(part) != d.sha256) replaced += d
            }
            before += size
        }
        progress(total, total, "安装中")
        val staging = File(c.filesDir, "voices/${pack.id}.tmp")
        staging.deleteRecursively()
        staging.mkdirs()
        for (d in pack.downloads) {
            if (cancelled()) throw Cancelled()
            val part = partFile(c, d)
            try {
                if (d.saveAs != null) {
                    part.copyTo(File(staging, d.saveAs), overwrite = true)
                } else {
                    extract(pack, part, staging, cancelled)
                }
            } catch (e: Cancelled) {
                throw e
            } catch (e: Exception) {
                if (d !in replaced) throw e
                part.delete()
                staging.deleteRecursively()
                throw IOException("${pack.name}：上游换了新的 ${fileName(d)}，但它解不开（${e.message ?: e.javaClass.simpleName}）。" + manual(d), e)
            }
        }
        if (replaced.isNotEmpty()) {
            val problems = problems(pack, staging)
            if (problems.isNotEmpty()) {
                replaced.forEach { partFile(c, it).delete() }
                staging.deleteRecursively()
                throw IOException("${pack.name}：上游换了新的文件，里面的内容和这个版本认得的不一样（${problems.take(3).joinToString("；")}），" +
                    "装上也发不出声。" + manual(replaced.first()))
            }
        }
        val target = dir(c, pack.id)
        target.deleteRecursively()
        if (!staging.renameTo(target)) throw IOException("安装失败：无法移动文件")
        File(target, ".installed").writeText(pack.downloads.joinToString(",") { if (it in replaced) "changed" else it.sha256.take(12) })
        pack.downloads.forEach { partFile(c, it).delete() }
    }

    private fun fetch(c: Context, d: VoiceDownload, part: File, cancelled: () -> Boolean, progress: (Long) -> Unit) {
        if (part.exists() && part.length() == d.bytes) return
        if (part.exists() && part.length() > d.bytes) part.delete()
        val first = VoiceSettings.route(c)
        val order = listOf(first) + routes.indices.filter { it != first }
        var last: Exception? = null
        var mirrorSaysChanged = false
        for (r in order) {
            if (cancelled()) throw Cancelled()
            try {
                fetchFrom(routes[r].second + d.url, d.bytes, d.bytes, part, cancelled) { done, _ -> progress(done) }
                return
            } catch (e: Cancelled) {
                throw e
            } catch (e: Changed) {
                if (r == 0) throw e   // GitHub itself: the file really is a different one now
                mirrorSaysChanged = true
                last = e
            } catch (e: Gone) {
                if (r == 0) throw IOException("下载失败：GitHub 上已经没有 ${fileName(d)} 了（上游可能改了名字或删掉了）。" +
                    "如果在别处找到同样的模型压缩包，可以在本页“导入的声音”里导入。", e)
                last = e
            } catch (e: Exception) {
                last = e
            }
        }
        if (mirrorSaysChanged) {
            throw IOException("下载失败：镜像上的 ${fileName(d)} 和这个版本记录的不一样，上游可能更新过；" +
                "只有能直连 GitHub 时才能确认新文件可靠。可以换个网络再试，" + manual(d), last)
        }
        throw IOException("下载失败：${last?.message ?: "网络不通"}", last)
    }

    /**
     * Fetches the current [d] from GitHub itself (no mirror: the file can no longer be checked against
     * the pinned checksum, so only the original source is trusted). Returns its size.
     */
    private fun fetchChanged(d: VoiceDownload, part: File, cancelled: () -> Boolean, progress: (Long, Long) -> Unit): Long {
        try {
            return fetchFrom(d.url, null, looseLimit(d), part, cancelled, progress)
        } catch (e: Cancelled) {
            throw e
        } catch (e: Exception) {
            if (e is Gone || e is TooBig) part.delete()   // otherwise keep the start of it for the next try
            throw IOException("下载失败：${fileName(d)} 和这个版本记录的不一样（上游可能更新过），" +
                "需要从 GitHub 直连重新下载来确认，但没有成功（${e.message ?: e.javaClass.simpleName}）。可以换个网络再试，" + manual(d), e)
        }
    }

    /**
     * Downloads [url] into [part], resuming it. With [expected] the file must have exactly that size
     * ([Changed] if the server says otherwise); without it any size up to [limit] is taken. Returns the size.
     */
    private fun fetchFrom(url: String, expected: Long?, limit: Long, part: File, cancelled: () -> Boolean, progress: (Long, Long) -> Unit): Long {
        var have = if (part.exists()) part.length() else 0L
        val conn = URL(url).openConnection() as HttpURLConnection
        conn.connectTimeout = 15_000
        conn.readTimeout = 30_000
        conn.instanceFollowRedirects = true
        conn.setRequestProperty("User-Agent", "ClauNiang-voice-download")
        if (have > 0) conn.setRequestProperty("Range", "bytes=$have-")
        try {
            val code = conn.responseCode
            if (code == 416 && have > 0) {
                // nothing left to send from where the part ends: either it is whole, or it belongs to another file
                val all = conn.getHeaderField("Content-Range")?.substringAfter('/')?.toLongOrNull() ?: -1L
                if (expected != null && all > 0 && all != expected) throw Changed(all)
                if (expected == null && all == have) { progress(have, have); return have }
                part.delete()
                throw IOException("下载不完整，请重试")
            }
            if (code == 404 || code == 410) throw Gone()
            val append = code == 206 && have > 0
            if (code != 200 && code != 206) throw IOException("服务器返回 $code")
            if (!append) have = 0
            // the full size, as the server tells it
            val size = if (code == 206) conn.getHeaderField("Content-Range")?.substringAfter('/')?.toLongOrNull() ?: -1L
                else conn.contentLengthLong
            if (expected != null && size > 0 && size != expected) throw Changed(size)
            if (size > limit) throw TooBig()
            val total = if (size > 0) size else expected ?: -1L
            conn.inputStream.use { input ->
                FileOutputStream(part, append).use { out ->
                    val buf = ByteArray(64 * 1024)
                    var lastReport = 0L
                    while (true) {
                        if (cancelled()) throw Cancelled()
                        val n = input.read(buf)
                        if (n < 0) break
                        out.write(buf, 0, n)
                        have += n
                        if (have > limit) throw TooBig()
                        if (have - lastReport > 256 * 1024) {
                            lastReport = have
                            progress(have, total)
                        }
                    }
                }
            }
            if (total > 0 && part.length() != total) throw IOException("下载不完整（${part.length()}/$total）")
            progress(have, total)
            return part.length()
        } finally {
            conn.disconnect()
        }
    }

    /**
     * What is wrong with an unpacked [pack] in [dir], in words: files the engine needs that are missing,
     * and models that are not whole ONNX files. Used when upstream replaced a file, so the checksum can't vouch for it.
     */
    internal fun problems(pack: VoicePack, dir: File): List<String> {
        val out = mutableListOf<String>()
        for (k in pack.keep) {
            if (k.endsWith("/")) {
                val d = File(dir, k)
                if (!d.isDirectory || d.list().isNullOrEmpty()) out += "缺少 ${k.trimEnd('/')} 文件夹"
            } else {
                val name = pack.rename[k] ?: k
                val f = File(dir, name)
                if (!f.isFile || f.length() == 0L) out += "缺少 $name"
            }
        }
        for (d in pack.downloads) d.saveAs?.let { if (!File(dir, it).isFile) out += "缺少 $it" }
        dir.listFiles { f -> f.isFile && f.name.endsWith(".onnx") }?.sortedBy { it.name }?.forEach { f ->
            if (OnnxMeta.read(f) == null) out += "${f.name} 不是完整的模型"
        }
        return out
    }

    private fun extract(pack: VoicePack, archive: File, into: File, cancelled: () -> Boolean) {
        val root = into.canonicalPath + File.separator
        TarArchiveInputStream(BZip2CompressorInputStream(FileInputStream(archive).buffered(1 shl 16))).use { tar ->
            while (true) {
                val entry = tar.nextEntry ?: break
                if (cancelled()) throw Cancelled()
                if (!entry.isFile) continue
                val name = installedName(pack, entry.name) ?: continue
                val out = File(into, name)
                if (!out.canonicalPath.startsWith(root)) continue   // never write outside the pack folder
                out.parentFile?.mkdirs()
                FileOutputStream(out).use { tar.copyTo(it, 1 shl 16) }
            }
        }
    }

    fun sha256(f: File): String {
        val md = MessageDigest.getInstance("SHA-256")
        FileInputStream(f).use { input ->
            val buf = ByteArray(1 shl 16)
            while (true) {
                val n = input.read(buf)
                if (n < 0) break
                md.update(buf, 0, n)
            }
        }
        return md.digest().joinToString("") { "%02x".format(it) }
    }
}

/** What the user picked; sent to the speech process with each request. */
data class VoiceChoice(val pack: String, val sid: Int, val speed: Float)

object VoiceSettings {
    private fun prefs(c: Context) = c.getSharedPreferences("pet", Context.MODE_PRIVATE)

    /** The selected pack, falling back to the built-in voice if it is not installed. */
    fun packId(c: Context): String {
        val id = prefs(c).getString("voice_pack", VoicePacks.BUILTIN) ?: VoicePacks.BUILTIN
        val pack = VoicePacks.find(c, id) ?: return VoicePacks.BUILTIN
        return if (VoicePacks.isInstalled(c, pack)) id else VoicePacks.BUILTIN
    }

    fun setPack(c: Context, id: String) = prefs(c).edit().putString("voice_pack", id).apply()

    fun sid(c: Context, pack: VoicePack): Int =
        prefs(c).getInt("voice_sid_${pack.id}", pack.defaultSid).let { s ->
            if (pack.speakers.isEmpty()) 0 else if (pack.speakers.any { it.sid == s }) s else pack.defaultSid
        }

    fun setSid(c: Context, pack: VoicePack, sid: Int) = prefs(c).edit().putInt("voice_sid_${pack.id}", sid).apply()

    fun speed(c: Context) = prefs(c).getFloat("voice_speed", 1f)
    fun setSpeed(c: Context, v: Float) = prefs(c).edit().putFloat("voice_speed", v).apply()

    fun route(c: Context) = prefs(c).getInt("voice_route", 0).coerceIn(0, VoicePacks.routes.size - 1)
    fun setRoute(c: Context, r: Int) = prefs(c).edit().putInt("voice_route", r).apply()

    fun choice(c: Context): VoiceChoice {
        val pack = VoicePacks.find(c, packId(c)) ?: VoicePacks.catalog[0]
        return VoiceChoice(pack.id, sid(c, pack), speed(c) * pack.baseSpeed)
    }
}

/**
 * Download state shared between the download service and the voice screen (main process only).
 * Listeners are called on the main thread.
 */
object VoiceDownloads {
    sealed class State {
        object Idle : State()
        object Queued : State()
        class Running(val done: Long, val total: Long, val phase: String) : State()
        class Failed(val message: String) : State()
    }

    private val main = Handler(Looper.getMainLooper())
    private val states = HashMap<String, State>()
    private val listeners = mutableListOf<() -> Unit>()

    fun state(id: String): State = synchronized(states) { states[id] ?: State.Idle }

    @Volatile private var lastPost = 0L

    fun set(id: String, s: State) {
        val previous = synchronized(states) { states.put(id, s) }
        // progress ticks arrive often; redraw at most a few times a second unless the phase changed
        val now = System.currentTimeMillis()
        val tick = s is State.Running && previous is State.Running && previous.phase == s.phase
        if (tick && now - lastPost < 300) return
        lastPost = now
        main.post { listeners.toList().forEach { it() } }
    }

    fun listen(l: () -> Unit) { listeners += l }
    fun unlisten(l: () -> Unit) { listeners -= l }
}
