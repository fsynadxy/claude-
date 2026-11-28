package com.orangeflower.pet

import android.annotation.SuppressLint
import android.content.Context
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Handler
import android.os.Looper
import com.k2fsa.sherpa.onnx.FeatureConfig
import com.k2fsa.sherpa.onnx.OfflineModelConfig
import com.k2fsa.sherpa.onnx.OfflineRecognizer
import com.k2fsa.sherpa.onnx.OfflineRecognizerConfig
import com.k2fsa.sherpa.onnx.OfflineSenseVoiceModelConfig
import java.io.File
import java.util.concurrent.Executors
import kotlin.math.sqrt

/**
 * Offline speech recognition (SenseVoice via sherpa-onnx; Chinese, English, Japanese, Korean,
 * Cantonese, with punctuation). The model is a downloadable pack ([VoicePacks.ASR]); it is loaded
 * on first use and freed again after a minute without use.
 */
object Listen {
    const val RATE = 16000
    private val worker = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())
    @Volatile private var recognizer: OfflineRecognizer? = null
    private val freeLater = Runnable { worker.execute { recognizer?.release(); recognizer = null } }

    fun isReady(c: Context) = VoicePacks.isInstalled(c, VoicePacks.ASR)

    /** Turns 16 kHz mono samples into text; [done] runs on the main thread. */
    fun recognize(c: Context, samples: FloatArray, done: (Result<String>) -> Unit) {
        val app = c.applicationContext
        main.removeCallbacks(freeLater)
        worker.execute {
            val result = runCatching {
                val r = recognizer ?: load(app).also { recognizer = it }
                val s = r.createStream()
                try {
                    s.acceptWaveform(samples, RATE)
                    r.decode(s)
                    clean(r.getResult(s).text)
                } finally {
                    s.release()
                }
            }
            main.post {
                done(result)
                main.postDelayed(freeLater, 60_000)
            }
        }
    }

    /** Loads the model in the background so the first recognition is quicker. */
    fun warmUp(c: Context) {
        val app = c.applicationContext
        if (!isReady(app)) return
        main.removeCallbacks(freeLater)
        worker.execute { if (recognizer == null) runCatching { recognizer = load(app) } }
        main.postDelayed(freeLater, 120_000)
    }

    private fun load(app: Context): OfflineRecognizer {
        if (!isReady(app)) error("还没有下载语音识别模型")
        val dir = VoicePacks.dir(app, VoicePacks.ASR.id)
        val config = OfflineRecognizerConfig(
            featConfig = FeatureConfig(sampleRate = RATE, featureDim = 80),
            modelConfig = OfflineModelConfig(
                senseVoice = OfflineSenseVoiceModelConfig(
                    model = File(dir, "model.onnx").absolutePath,
                    language = "auto",
                    useInverseTextNormalization = true,
                ),
                tokens = File(dir, "tokens.txt").absolutePath,
                numThreads = 2,
                debug = false,
                provider = "cpu",
            ),
        )
        return OfflineRecognizer(null, config)
    }

    /** SenseVoice sometimes leaves stray spaces between Chinese characters. */
    fun clean(text: String): String = text.trim()
        .replace(Regex("(?<=[\\u4e00-\\u9fff，。！？、])\\s+(?=[\\u4e00-\\u9fff，。！？、])"), "")

    /**
     * Records from the microphone until [stop] is called, the speaker has been quiet for a while
     * after talking, or [MAX_SECONDS] pass. [level] gets a 0..1 loudness about 20 times a second.
     */
    class Recorder(private val level: (Float) -> Unit, private val finished: (FloatArray) -> Unit) {
        @Volatile private var running = false
        private var thread: Thread? = null

        @SuppressLint("MissingPermission")   // the caller checks RECORD_AUDIO
        fun start(): Boolean {
            val min = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
            if (min <= 0) return false
            val rec = try {
                AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, RATE, AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT, maxOf(min, RATE / 5 * 2))
            } catch (e: Exception) {
                return false
            }
            if (rec.state != AudioRecord.STATE_INITIALIZED) { rec.release(); return false }
            running = true
            thread = Thread {
                val all = ArrayList<FloatArray>()
                val buf = ShortArray(RATE / 20)   // 50 ms
                var heard = false
                var quietMs = 0
                var totalMs = 0
                var noise = 0.004f
                try {
                    rec.startRecording()
                    while (running && totalMs < MAX_SECONDS * 1000) {
                        val n = rec.read(buf, 0, buf.size)
                        if (n <= 0) break
                        val f = FloatArray(n) { buf[it] / 32768f }
                        all += f
                        totalMs += n * 1000 / RATE
                        var e = 0f
                        for (v in f) e += v * v
                        val rms = sqrt(e / n)
                        if (totalMs < 300) noise = maxOf(noise, rms)          // first moment: room noise
                        val speaking = rms > maxOf(0.012f, noise * 2.5f)
                        if (speaking) { heard = true; quietMs = 0 } else if (heard) quietMs += n * 1000 / RATE
                        main.post { level((rms * 12f).coerceIn(0f, 1f)) }
                        if (heard && quietMs > SILENCE_MS) break
                    }
                } finally {
                    try { rec.stop() } catch (_: Exception) {}
                    rec.release()
                }
                running = false
                val out = FloatArray(all.sumOf { it.size })
                var off = 0
                for (a in all) { a.copyInto(out, off); off += a.size }
                main.post { finished(out) }
            }.apply { name = "voice-input"; start() }
            return true
        }

        fun stop() { running = false }
        val isRunning get() = running

        companion object {
            const val MAX_SECONDS = 30
            const val SILENCE_MS = 1400
        }
    }
}
