package com.orangeflower.pet

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import android.os.Handler
import android.os.Looper
import com.k2fsa.sherpa.onnx.GeneratedAudio
import com.k2fsa.sherpa.onnx.GenerationConfig
import com.k2fsa.sherpa.onnx.OfflineTts
import com.k2fsa.sherpa.onnx.OfflineTtsConfig
import com.k2fsa.sherpa.onnx.OfflineTtsKittenModelConfig
import com.k2fsa.sherpa.onnx.OfflineTtsKokoroModelConfig
import com.k2fsa.sherpa.onnx.OfflineTtsMatchaModelConfig
import com.k2fsa.sherpa.onnx.OfflineTtsModelConfig
import com.k2fsa.sherpa.onnx.OfflineTtsVitsModelConfig
import com.k2fsa.sherpa.onnx.OfflineTtsZipVoiceModelConfig
import com.k2fsa.sherpa.onnx.WaveReader
import java.io.File
import java.util.concurrent.Executors
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.atomic.AtomicInteger

private object VoiceSettingsDefaults {
    const val BUILTIN_SPEED = 1.05f
}

/**
 * Offline text-to-speech with sherpa-onnx: the built-in piper zh_CN "huayan" voice, or a downloaded
 * voice pack (see [VoicePacks]). Runs in the ":tts" process; the choice arrives with each request.
 * Text is split into sentences; one thread synthesises, another plays, and [onSentence] fires on the
 * main thread as each sentence starts playing, so the bubble and mouth can follow the voice.
 */
object Voice {
    private const val ASSET_DIR = "tts"
    private const val VERSION = "huayan-medium-1"

    private val main = Handler(Looper.getMainLooper())
    private val synthThread = Executors.newSingleThreadExecutor()
    private val playThread = Executors.newSingleThreadExecutor()
    private val generation = AtomicInteger(0)

    @Volatile private var tts: OfflineTts? = null
    /** The pack asked for when the engine was loaded, and the one actually running (built-in on fallback). */
    @Volatile private var requestedPack: String? = null
    @Volatile private var actualPack: String? = null
    /** The running pack's description (null for the built-in voice). */
    @Volatile private var actualInfo: VoicePack? = null
    /** For a [VoiceKind.ZIPVOICE] pack: the clip whose voice is imitated, and the words spoken in it. */
    private class Reference(val samples: FloatArray, val rate: Int, val text: String)
    @Volatile private var reference: Reference? = null
    @Volatile private var fallbackAt = 0L
    @Volatile var error: String? = null
        private set
    @Volatile private var track: AudioTrack? = null

    private class Chunk(val gen: Int, val index: Int, val text: String, val samples: FloatArray?, val rate: Int)

    fun enabled(c: Context) = c.getSharedPreferences("pet", Context.MODE_PRIVATE).getBoolean("tts", true)
    fun setEnabled(c: Context, on: Boolean) = c.getSharedPreferences("pet", Context.MODE_PRIVATE).edit().putBoolean("tts", on).apply()

    /** Loads the engine in the background (copies the built-in voice files on first use). */
    fun prepare(c: Context, choice: VoiceChoice) {
        val app = c.applicationContext
        synthThread.execute { ensureEngine(app, choice.pack) }
    }

    /** The engine for [packId], loading it (and dropping another one) if needed; null if unavailable. */
    private fun ensureEngine(app: Context, packId: String, retry: Boolean = false): OfflineTts? {
        val settled = actualPack == packId || (!retry && System.currentTimeMillis() - fallbackAt < 20_000)
        if (requestedPack == packId && settled) tts?.let { return it }
        tts?.let {
            try { it.release() } catch (_: Throwable) {}
        }
        tts = null
        requestedPack = null
        actualPack = null
        actualInfo = null
        reference = null
        val pack = VoicePacks.find(app, packId)
        // an imported or very large model that took the whole speech process down last time isn't tried again by itself
        val marker = if (pack != null && (pack.custom || pack.kind == VoiceKind.ZIPVOICE)) CustomVoices.loadingMarker(app, pack.id) else null
        val fromPack = if (pack != null && !pack.builtin) {
            if (marker != null && marker.exists()) {
                error = "语音包「${pack.name}」上次加载时让语音进程崩溃了，先用内置声音。可以在语音包页面点“试听”再试一次。"
                null
            } else try {
                marker?.writeText(System.currentTimeMillis().toString())
                loadPack(app, pack)
            } catch (e: Throwable) {
                error = "语音包「${pack.name}」加载失败，先用内置声音：" + (e.message ?: e.javaClass.simpleName)
                null
            } finally {
                marker?.delete()
            }
        } else null
        if (fromPack != null) {
            tts = fromPack
            requestedPack = packId
            actualPack = packId
            actualInfo = pack
            error = null
            return fromPack
        }
        return try {
            loadBuiltin(app).also {
                tts = it
                // remember what was asked for, so a broken pack doesn't make every sentence retry it
                requestedPack = packId
                actualPack = VoicePacks.BUILTIN
                fallbackAt = System.currentTimeMillis()
                if (pack == null || pack.builtin) error = null
            }
        } catch (e: Throwable) {
            error = e.message ?: e.javaClass.simpleName
            null
        }
    }

    /** The built-in voice's files (copied out of the APK on first use); imported voices may borrow its espeak-ng data. */
    @Synchronized
    private fun builtinDir(app: Context): File {
        val dir = File(app.filesDir, ASSET_DIR)
        val marker = File(dir, ".version")
        if (!marker.exists() || marker.readText() != VERSION) {
            dir.deleteRecursively()
            copyAssets(app, ASSET_DIR, dir)
            marker.writeText(VERSION)
        }
        return dir
    }

    private fun loadBuiltin(app: Context): OfflineTts {
        val dir = builtinDir(app)
        val config = OfflineTtsConfig(
            model = OfflineTtsModelConfig(
                vits = OfflineTtsVitsModelConfig(
                    model = File(dir, "model.onnx").absolutePath,
                    tokens = File(dir, "tokens.txt").absolutePath,
                    dataDir = File(dir, "espeak-ng-data").absolutePath,
                ),
                numThreads = 2,
                debug = false,
                provider = "cpu",
            ),
            maxNumSentences = 1,
        )
        return OfflineTts(null, config)
    }

    private fun loadPack(app: Context, pack: VoicePack): OfflineTts {
        val dir = VoicePacks.dir(app, pack.id)
        if (!VoicePacks.isInstalled(app, pack)) error("还没有下载")
        fun f(name: String) = File(dir, name).absolutePath
        fun optional(name: String) = File(dir, name).let { if (it.exists()) it.absolutePath else "" }
        val lexicon = pack.lexicons.joinToString(",") { f(it) }
        val espeak = if (pack.sharedEspeak) File(builtinDir(app), "espeak-ng-data").absolutePath else optional("espeak-ng-data")
        val model = when (pack.kind) {
            VoiceKind.VITS -> OfflineTtsModelConfig(
                vits = OfflineTtsVitsModelConfig(
                    model = f("model.onnx"), lexicon = lexicon, tokens = f("tokens.txt"),
                    dataDir = espeak, dictDir = optional("dict"),
                ),
                numThreads = pack.threads, debug = false, provider = "cpu",
            )
            VoiceKind.MATCHA -> OfflineTtsModelConfig(
                matcha = OfflineTtsMatchaModelConfig(
                    acousticModel = f("model.onnx"), vocoder = f("vocoder.onnx"), lexicon = lexicon,
                    tokens = f("tokens.txt"), dataDir = espeak, dictDir = optional("dict"),
                ),
                numThreads = pack.threads, debug = false, provider = "cpu",
            )
            VoiceKind.ASR -> error("不是朗读用的声音")
            VoiceKind.ZIPVOICE -> OfflineTtsModelConfig(
                zipvoice = OfflineTtsZipVoiceModelConfig(
                    tokens = f("tokens.txt"), encoder = f("encoder.onnx"), decoder = f("decoder.onnx"),
                    vocoder = f("vocoder.onnx"), dataDir = espeak, lexicon = lexicon,
                ),
                numThreads = pack.threads, debug = false, provider = "cpu",
            )
            VoiceKind.KOKORO -> OfflineTtsModelConfig(
                kokoro = OfflineTtsKokoroModelConfig(
                    model = f("model.onnx"), voices = f("voices.bin"), tokens = f("tokens.txt"),
                    dataDir = espeak, lexicon = lexicon, dictDir = optional("dict"),
                ),
                numThreads = pack.threads, debug = false, provider = "cpu",
            )
            VoiceKind.KITTEN -> OfflineTtsModelConfig(
                kitten = OfflineTtsKittenModelConfig(
                    model = f("model.onnx"), voices = f("voices.bin"), tokens = f("tokens.txt"), dataDir = espeak,
                ),
                numThreads = pack.threads, debug = false, provider = "cpu",
            )
        }
        val config = OfflineTtsConfig(
            model = model,
            ruleFsts = pack.fsts.joinToString(",") { f(it) },
            ruleFars = pack.fars.joinToString(",") { f(it) },
            maxNumSentences = 1,
        )
        if (pack.kind == VoiceKind.ZIPVOICE) {
            val clip = WaveReader.readWave(f("reference.wav"))
            reference = Reference(clip.samples, clip.sampleRate, File(dir, "reference.txt").readText().trim())
        }
        return OfflineTts(null, config)
    }

    /** Speaks one sentence with whatever engine is loaded. */
    private fun generate(engine: OfflineTts, text: String, sid: Int, speed: Float): GeneratedAudio {
        val ref = reference ?: return engine.generate(text, sid, speed)
        val audio = engine.generateWithConfig(text, GenerationConfig(
            speed = speed, referenceAudio = ref.samples, referenceSampleRate = ref.rate, referenceText = ref.text, numSteps = 4,
        ))
        // an imitated voice hurries through its commas
        return GeneratedAudio(Pauses.stretch(audio.samples, audio.sampleRate), audio.sampleRate)
    }

    private fun copyAssets(app: Context, path: String, dest: File) {
        val children = app.assets.list(path) ?: emptyArray()
        if (children.isEmpty()) {
            dest.parentFile?.mkdirs()
            app.assets.open(path).use { input -> dest.outputStream().use { input.copyTo(it) } }
        } else {
            dest.mkdirs()
            children.forEach { copyAssets(app, "$path/$it", File(dest, it)) }
        }
    }

    /** Splits into speakable sentences, merging very short pieces. */
    fun sentences(text: String): List<String> {
        val parts = mutableListOf<String>()
        val sb = StringBuilder()
        for (ch in text) {
            sb.append(ch)
            if (ch in "。！？!?；;\n" || (ch == '…' && sb.length > 8)) {
                val s = sb.toString().trim()
                if (s.isNotEmpty()) parts.add(s)
                sb.clear()
            }
        }
        if (sb.isNotBlank()) parts.add(sb.toString().trim())
        val merged = mutableListOf<String>()
        for (p in parts) {
            if (merged.isNotEmpty() && (merged.last().length < 6 || p.length < 3)) merged[merged.size - 1] = merged.last() + p
            else merged.add(p)
        }
        return merged.flatMap { splitLong(it) }
    }

    /** Someone who never types a full stop still gets to start talking early: very long parts break at a comma or space. */
    private fun splitLong(s: String): List<String> {
        if (s.length <= LONG) return listOf(s)
        val at = s.indices.filter { it in 12..LONG && s[it] in "，、,：: " }.maxOrNull() ?: return listOf(s)
        if (s.length - at - 1 < 4) return listOf(s)
        return listOf(s.substring(0, at + 1)) + splitLong(s.substring(at + 1).trimStart())
    }
    private const val LONG = 60

    /**
     * For voices that only know Chinese (they silently skip Latin letters): give common names a Chinese
     * reading and spell short all-caps abbreviations letter by letter. Other English words are left as they are.
     */
    fun chineseReading(text: String): String {
        return nameReading(text).replace(Regex("(?<![A-Za-z])[A-Z]{1,4}(?![A-Za-z])")) { m -> m.value.map { LETTERS[it - 'A'] }.joinToString("") }
    }

    /** Common names in a Chinese reading, everything else untouched. */
    fun nameReading(text: String): String {
        var t = text
        // explicit letter checks instead of \b: Chinese characters count as word characters on Android
        for ((word, reading) in NAMES) t = t.replace(Regex("(?<![A-Za-z])$word", RegexOption.IGNORE_CASE), reading)
        return t
    }

    private val NAMES = listOf("Claudette" to "克劳黛特", "Claurie" to "克劳莉", "Claude" to "克劳德", "Clau" to "克劳", "Anthropic" to "安索匹克", "OK" to "欧开")
    private val LETTERS = listOf("诶", "比", "西", "迪", "伊", "艾弗", "吉", "艾尺", "艾", "杰", "开", "艾勒", "艾姆",
        "恩", "欧", "屁", "克优", "阿", "艾斯", "提", "优", "维", "达不溜", "艾克斯", "歪", "贼")

    private fun speakable(s: String) = ActionText.strip(s)
        .replace(Regex("[*#`>_~|]"), "")
        .replace(Regex("[\\x{1F000}-\\x{1FAFF}\\x{2600}-\\x{27BF}]"), "")
        .replace("……", "，").replace("…", "，")
        .replace(Regex("罢(?=$|[，。！？、…；（\\s])"), "吧")     // written the old way by some, said the same
        .replace(Regex("[（(）)]+"), "，")          // a half bracket left open at the end of a line is only for the eyes
        .trim()

    /**
     * Speaks [parts] in order. [onSentence] gets (index, seconds) when sentence index starts playing;
     * [onDone] fires after the last one (or right away, with ok = false, if the voice is unavailable).
     * With [strict] (trying out a voice) a pack that fails to load is reported instead of falling back to 华燕.
     */
    fun speak(c: Context, parts: List<String>, choice: VoiceChoice, onSentence: (Int, Float) -> Unit, onDone: (Boolean) -> Unit,
              strict: Boolean = false) {
        val app = c.applicationContext
        val gen = generation.incrementAndGet()
        val queue = LinkedBlockingQueue<Chunk>()
        synthThread.execute {
          try {
            val engine = ensureEngine(app, choice.pack, retry = strict)
            val asked = actualPack == choice.pack
            val readsEnglish = actualInfo?.readsEnglish ?: true
            if (strict && !asked) {
                if (error == null) error = "这个声音没能加载"
                queue.put(Chunk(gen, -1, "", null, 0))
                return@execute
            }
            val sid = if (asked) choice.sid.coerceIn(0, maxOf(1, engine?.numSpeakers() ?: 1) - 1) else 0
            val speed = (if (asked) choice.speed else VoiceSettingsDefaults.BUILTIN_SPEED).coerceIn(0.5f, 2f)
            if (engine == null) {
                queue.put(Chunk(gen, -1, "", null, 0))
                return@execute
            }
            for ((i, p) in parts.withIndex()) {
                if (generation.get() != gen) break
                val say = speakable(p).let { if (!readsEnglish) chineseReading(it) else if (reference != null) nameReading(it) else it }
                val audio = if (say.isEmpty()) null else try {
                    generate(engine, say, sid, speed)
                } catch (e: Throwable) {
                    null
                }
                queue.put(Chunk(gen, i, p, audio?.samples, audio?.sampleRate ?: engine.sampleRate()))
            }
            queue.put(Chunk(gen, parts.size, "", null, 0))
          } catch (e: Throwable) {
            error = "合成失败：" + (e.message ?: e.javaClass.simpleName)
            queue.put(Chunk(gen, -1, "", null, 0))
          }
        }
        playThread.execute {
            // drop whatever an interrupted sentence left in the buffer
            track?.let {
                try { it.pause(); it.flush(); it.play() } catch (_: Exception) {}
                framesWritten = 0
            }
            var ok = true
            try {
            while (true) {
                val chunk = queue.take()
                if (chunk.gen != generation.get()) { ok = false; break }
                if (chunk.index < 0) { ok = false; break }   // engine unavailable: error is set
                if (chunk.index >= parts.size) break
                val samples = chunk.samples
                val seconds = if (samples != null) samples.size / chunk.rate.toFloat() else 0.6f
                main.post { if (generation.get() == gen) onSentence(chunk.index, seconds) }
                if (samples == null) {
                    Thread.sleep((seconds * 1000).toLong())
                } else {
                    play(samples, chunk.rate, gen)
                }
            }
            } catch (e: Throwable) {
                ok = false
                error = "播放失败：" + (e.message ?: e.javaClass.simpleName)
                try { stopTrack() } catch (_: Throwable) {}
            }
            main.post { if (generation.get() == gen) onDone(ok) }
        }
    }

    private var framesWritten = 0L

    private fun play(samples: FloatArray, rate: Int, gen: Int) {
        val t = obtainTrack(rate)
        var off = 0
        while (off < samples.size && generation.get() == gen) {
            val n = minOf(4096, samples.size - off)
            val w = t.write(samples, off, n, AudioTrack.WRITE_BLOCKING)
            if (w <= 0) break
            off += w
            framesWritten += w
        }
        // wait until this sentence has actually been heard before moving on
        val target = framesWritten - rate / 20
        while (generation.get() == gen && t.playbackHeadPosition.toLong() < target) Thread.sleep(15)
    }

    private fun obtainTrack(rate: Int): AudioTrack {
        track?.let { if (it.sampleRate == rate) return it }
        stopTrack()
        val min = AudioTrack.getMinBufferSize(rate, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_FLOAT)
        val t = AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_ASSISTANT)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                    .build()
            )
            .setAudioFormat(
                AudioFormat.Builder()
                    .setEncoding(AudioFormat.ENCODING_PCM_FLOAT)
                    .setSampleRate(rate)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                    .build()
            )
            .setBufferSizeInBytes(maxOf(min, rate * 4 / 5))
            .setTransferMode(AudioTrack.MODE_STREAM)
            .build()
        t.play()
        track = t
        framesWritten = 0
        return t
    }

    private fun stopTrack() {
        track?.let {
            try {
                it.pause(); it.flush(); it.stop(); it.release()
            } catch (_: Exception) {
            }
        }
        track = null
    }

    /** Stops speaking right away. */
    fun stop() {
        generation.incrementAndGet()
        playThread.execute { stopTrack() }
    }
}

/** Makes the short breaks inside a sentence longer, for a voice that should sound in no hurry. */
object Pauses {
    fun stretch(x: FloatArray, rate: Int): FloatArray {
        val n = rate / 100
        val frames = x.size / n
        if (frames < 20) return x
        val level = FloatArray(frames) { f -> var s = 0f; for (i in f * n until (f + 1) * n) s += x[i] * x[i]; kotlin.math.sqrt(s / n) }
        val quiet = level.sortedArray()[(frames * 0.9f).toInt().coerceAtMost(frames - 1)] * 0.04f
        val cuts = mutableListOf<Pair<Int, Int>>()          // where to add silence, and how much, in samples
        var f = 0
        while (f < frames) {
            if (level[f] >= quiet) { f++; continue }
            val from = f
            while (f < frames && level[f] < quiet) f++
            val d = (f - from) * 0.01f
            if (d >= 0.09f && from > 5 && f < frames - 5) cuts += (from + f) / 2 * n to ((d * 1.3f).coerceIn(0.25f, 0.5f) * rate).toInt()
        }
        if (cuts.isEmpty()) return x
        val out = FloatArray(x.size + cuts.sumOf { it.second })
        var src = 0
        var dst = 0
        for ((at, extra) in cuts) {
            x.copyInto(out, dst, src, at)
            dst += at - src + extra
            src = at
        }
        x.copyInto(out, dst, src, x.size)
        return out
    }
}
