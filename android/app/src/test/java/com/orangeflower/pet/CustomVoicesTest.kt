package com.orangeflower.pet

import org.apache.commons.compress.archivers.tar.TarArchiveEntry
import org.apache.commons.compress.archivers.tar.TarArchiveOutputStream
import org.apache.commons.compress.archivers.zip.ZipArchiveEntry
import org.apache.commons.compress.archivers.zip.ZipArchiveOutputStream
import org.apache.commons.compress.compressors.bzip2.BZip2CompressorOutputStream
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import java.io.ByteArrayOutputStream
import java.io.File
import java.nio.file.Files

class CustomVoicesTest {
    private lateinit var files: File
    private lateinit var c: FakeContext
    private val dicts = setOf("cmn_dict", "en_dict")

    @Before fun setUp() {
        files = Files.createTempDirectory("custom-voices").toFile()
        c = FakeContext(files)
    }

    @After fun tearDown() {
        files.deleteRecursively()
    }

    // ------------------------------------------------------------------ helpers

    private fun field(o: ByteArrayOutputStream, n: Int, data: ByteArray) {
        fun varint(v0: Long) { var v = v0; while (v >= 0x80) { o.write(((v and 0x7f) or 0x80).toInt()); v = v ushr 7 }; o.write(v.toInt()) }
        varint((n shl 3 or 2).toLong())
        varint(data.size.toLong())
        o.write(data)
    }

    /** A minimal ONNX ModelProto: ir_version, producer, an opaque graph, opset, and metadata. */
    private fun onnx(meta: Map<String, String> = emptyMap(), graphBytes: Int = 3000, seed: Int = 0): ByteArray {
        val o = ByteArrayOutputStream()
        o.write(0x08); o.write(8)
        field(o, 2, "test".toByteArray())
        field(o, 7, ByteArray(graphBytes) { ((it + seed) % 251).toByte() })
        field(o, 8, byteArrayOf(0x10, 17))
        for ((k, v) in meta) {
            val e = ByteArrayOutputStream()
            field(e, 1, k.toByteArray())
            field(e, 2, v.toByteArray())
            field(o, 14, e.toByteArray())
        }
        return o.toByteArray()
    }

    private fun picked(name: String, data: ByteArray) = CustomVoices.Picked(name, data.size.toLong()) { data.inputStream() }

    private fun tarBz2(entries: Map<String, ByteArray>): ByteArray {
        val bytes = ByteArrayOutputStream()
        TarArchiveOutputStream(BZip2CompressorOutputStream(bytes)).use { tar ->
            tar.setLongFileMode(TarArchiveOutputStream.LONGFILE_POSIX)
            for ((name, data) in entries) {
                tar.putArchiveEntry(TarArchiveEntry(name, true).apply { size = data.size.toLong() })
                tar.write(data)
                tar.closeArchiveEntry()
            }
        }
        return bytes.toByteArray()
    }

    private fun zip(entries: Map<String, ByteArray>): ByteArray {
        val bytes = ByteArrayOutputStream()
        ZipArchiveOutputStream(bytes).use { z ->
            for ((name, data) in entries) {
                z.putArchiveEntry(ZipArchiveEntry(name))
                z.write(data)
                z.closeArchiveEntry()
            }
        }
        return bytes.toByteArray()
    }

    private fun import(vararg p: CustomVoices.Picked) =
        CustomVoices.import(c, p.toList(), dicts, progress = { _, _, _ -> }, cancelled = { false })

    private fun problem(vararg p: CustomVoices.Picked): String {
        try {
            import(*p)
        } catch (e: CustomVoices.Problem) {
            assertFalse("staging is cleaned up", File(files, "voices/.import").exists())
            return e.message!!
        }
        fail("expected the import to be refused")
        error("unreachable")
    }

    private fun piperJson(voice: String = "cmn", speakers: Map<String, Int> = emptyMap(), lengthScale: Double = 1.0) = JSONObject()
        .put("audio", JSONObject().put("sample_rate", 22050))
        .put("espeak", JSONObject().put("voice", voice))
        .put("inference", JSONObject().put("noise_scale", 0.667).put("length_scale", lengthScale).put("noise_w", 0.8))
        .put("phoneme_type", "espeak")
        .put("phoneme_id_map", JSONObject().put("_", listOf(0)).put("^", listOf(1)).put("$", listOf(2)).put(" ", listOf(3)).put("a", listOf(14)))
        .put("num_speakers", maxOf(1, speakers.size))
        .put("speaker_id_map", JSONObject(speakers))
        .put("language", JSONObject().put("code", "zh_CN").put("name_english", "Chinese"))
        .put("dataset", "test")
        .toString().toByteArray()

    // ------------------------------------------------------------------ ONNX metadata

    @Test fun readsAndAppendsOnnxMetadata() {
        val f = File(files, "m.onnx")
        f.writeBytes(onnx(mapOf("model_type" to "vits", "n_speakers" to "1")))
        assertEquals(mapOf("model_type" to "vits", "n_speakers" to "1"), OnnxMeta.read(f))
        OnnxMeta.append(f, mapOf("comment" to "piper", "language" to "中文"))
        assertEquals(mapOf("model_type" to "vits", "n_speakers" to "1", "comment" to "piper", "language" to "中文"), OnnxMeta.read(f))
    }

    @Test fun rejectsFilesThatAreNotModels() {
        val text = File(files, "a.onnx").apply { writeText("hello, this is not a model at all, just some text") }
        assertNull(OnnxMeta.read(text))
        val cut = File(files, "b.onnx").apply { writeBytes(onnx().copyOfRange(0, 1500)) }
        assertNull(OnnxMeta.read(cut))
        val lfs = File(files, "c.onnx").apply { writeText("version https://git-lfs.github.com/spec/v1\noid sha256:abc\nsize 63201294\n") }
        assertTrue(OnnxMeta.isLfsPointer(lfs))
        assertEquals(emptyMap<String, String>(), OnnxMeta.read(File(files, "d.onnx").apply { writeBytes(onnx()) }))
    }

    // ------------------------------------------------------------------ Piper

    @Test fun convertsARawPiperVoice() {
        val pack = import(
            picked("zh_CN-test-medium.onnx", onnx()),
            picked("zh_CN-test-medium.onnx.json", piperJson(lengthScale = 1.25)),
        )
        assertTrue(pack.custom)
        assertFalse(pack.builtin)
        assertEquals(VoiceKind.VITS, pack.kind)
        assertEquals("zh_CN-test-medium", pack.name)
        assertTrue(pack.sharedEspeak)
        assertTrue(pack.readsEnglish)
        assertEquals(0.8f, pack.baseSpeed, 0.001f)
        assertTrue(pack.blurb, pack.blurb.startsWith("Piper · 中文 · 22.05kHz"))
        val dir = VoicePacks.dir(c, pack.id)
        val meta = OnnxMeta.read(File(dir, "model.onnx"))!!
        assertEquals("vits", meta["model_type"])
        assertEquals("piper", meta["comment"])
        assertEquals("cmn", meta["voice"])
        assertEquals("1", meta["has_espeak"])
        assertEquals("22050", meta["sample_rate"])
        assertEquals("Chinese", meta["language"])
        // the space symbol keeps its space, like the token lists sherpa-onnx ships
        assertEquals(listOf("_ 0", "^ 1", "$ 2", "  3", "a 14"), File(dir, "tokens.txt").readLines())
        assertTrue(VoicePacks.isInstalled(c, pack))
        assertEquals(listOf(pack.id), VoicePacks.all(c).filter { it.custom }.map { it.id })
        assertFalse(File(files, "voices/.import").exists())
    }

    @Test fun piperSpeakerNamesBecomeTheSpeakerList() {
        val pack = import(
            picked("en_US-test-medium.onnx", onnx()),
            picked("en_US-test-medium.onnx.json", piperJson(voice = "en-us", speakers = mapOf("alice" to 0, "bob" to 1, "carol" to 2))),
        )
        assertEquals(listOf("alice", "bob", "carol"), pack.speakers.map { it.label })
        assertEquals("3", OnnxMeta.read(File(VoicePacks.dir(c, pack.id), "model.onnx"))!!["n_speakers"])
    }

    @Test fun refusesPiperVoicesWhoseLanguageDataIsMissing() {
        val msg = problem(picked("de_DE-test-medium.onnx", onnx()), picked("de_DE-test-medium.onnx.json", piperJson(voice = "de")))
        assertTrue(msg, msg.contains("espeak-ng") && msg.contains("de"))
        val noJson = problem(picked("de_DE-test-medium.onnx", onnx()))
        assertTrue(noJson, noJson.contains("de_DE-test-medium.onnx.json"))
        assertTrue(File(files, "voices").listFiles()!!.none { it.name.startsWith(CustomVoices.PREFIX) })
    }

    // ------------------------------------------------------------------ sherpa-onnx packages

    @Test fun matchaPicksThreeStepsAndTheVocoder() {
        val zhLexicon = "你 n i3\n好 h ao3\n".toByteArray()
        val archive = tarBz2(mapOf(
            "matcha-icefall-zh-test/model-steps-2.onnx" to onnx(mapOf("model_type" to "matcha-tts", "sample_rate" to "22050"), seed = 2),
            "matcha-icefall-zh-test/model-steps-3.onnx" to onnx(mapOf("model_type" to "matcha-tts", "sample_rate" to "22050"), seed = 3),
            "matcha-icefall-zh-test/model-steps-4.onnx" to onnx(mapOf("model_type" to "matcha-tts", "sample_rate" to "22050"), seed = 4),
            "matcha-icefall-zh-test/tokens.txt" to "a 1\n".toByteArray(),
            "matcha-icefall-zh-test/lexicon.txt" to zhLexicon,
            "matcha-icefall-zh-test/number.fst" to "n".toByteArray(),
            "matcha-icefall-zh-test/phone.fst" to "p".toByteArray(),
            "matcha-icefall-zh-test/date.fst" to "d".toByteArray(),
            "matcha-icefall-zh-test/dict/jieba.dict.utf8" to "x".toByteArray(),
            "matcha-icefall-zh-test/README.md" to "hi".toByteArray(),
        ))
        val missing = problem(picked("matcha-icefall-zh-test.tar.bz2", archive))
        assertTrue(missing, missing.contains("声码器"))

        val pack = import(picked("matcha-icefall-zh-test.tar.bz2", archive), picked("vocos-22khz-univ.onnx", onnx(seed = 9)))
        val dir = VoicePacks.dir(c, pack.id)
        assertEquals(VoiceKind.MATCHA, pack.kind)
        assertEquals("matcha-icefall-zh-test", pack.name)
        assertTrue(File(dir, "model.onnx").readBytes().contentEquals(onnx(mapOf("model_type" to "matcha-tts", "sample_rate" to "22050"), seed = 3)))
        assertTrue(File(dir, "vocoder.onnx").readBytes().contentEquals(onnx(seed = 9)))
        assertEquals(listOf("date.fst", "phone.fst", "number.fst"), pack.fsts)
        assertEquals(listOf("lexicon.txt"), pack.lexicons)
        assertTrue(File(dir, "dict/jieba.dict.utf8").exists())
        assertFalse(File(dir, "README.md").exists())
        assertFalse(File(dir, "model-steps-2.onnx").exists())
        assertFalse(pack.readsEnglish)   // a Chinese-only lexicon
        assertFalse(pack.sharedEspeak)
    }

    @Test fun kokoroZipWithItsOwnEspeakData() {
        val meta = mapOf("model_type" to "kokoro", "n_speakers" to "3", "speaker_names" to "af_a,am_b,zf_c", "sample_rate" to "24000", "language" to "English")
        val archive = zip(mapOf(
            "kokoro-test/model.onnx" to onnx(meta, graphBytes = 6000),
            "kokoro-test/model.int8.onnx" to onnx(meta, graphBytes = 3000),
            "kokoro-test/voices.bin" to ByteArray(100),
            "kokoro-test/tokens.txt" to "a 1\n".toByteArray(),
            "kokoro-test/lexicon-us-en.txt" to "hello h e l o\n".toByteArray(),
            "kokoro-test/lexicon-gb-en.txt" to "hello h e l o\n".toByteArray(),
            "kokoro-test/lexicon-zh.txt" to "你 n i3\n".toByteArray(),
            "kokoro-test/espeak-ng-data/en_dict" to "e".toByteArray(),
            "kokoro-test/espeak-ng-data/de_dict" to "d".toByteArray(),
            "__MACOSX/kokoro-test/._model.onnx" to "junk".toByteArray(),
        ))
        val pack = import(picked("kokoro-test.zip", archive))
        val dir = VoicePacks.dir(c, pack.id)
        assertEquals(VoiceKind.KOKORO, pack.kind)
        assertEquals(listOf("af_a", "am_b", "zf_c"), pack.speakers.map { it.label })
        assertEquals(listOf("lexicon-us-en.txt", "lexicon-zh.txt"), pack.lexicons)
        // of model.onnx and model.int8.onnx, the full-precision one (it is small enough)
        assertTrue(File(dir, "model.onnx").readBytes().contentEquals(onnx(meta, graphBytes = 6000)))
        assertTrue(File(dir, "espeak-ng-data/de_dict").exists())   // imported voices keep every language
        assertFalse(pack.sharedEspeak)
        assertTrue(pack.heavy)
        assertTrue(pack.blurb, pack.blurb.contains("24kHz") && pack.blurb.contains("3 个声线"))

        val noVoices = problem(picked("k.zip", zip(mapOf("k/model.onnx" to onnx(meta), "k/tokens.txt" to "a 1\n".toByteArray()))))
        assertTrue(noVoices, noVoices.contains("voices.bin"))
    }

    @Test fun neverWritesOutsideTheImportFolder() {
        val archive = tarBz2(mapOf(
            "v/model.onnx" to onnx(mapOf("model_type" to "vits", "sample_rate" to "16000")),
            "v/tokens.txt" to "a 1\n".toByteArray(),
            "v/../../../../escaped.txt" to "nope".toByteArray(),
        ))
        val pack = import(picked("v.tar.bz2", archive))
        assertEquals(VoiceKind.VITS, pack.kind)
        assertFalse(File(files, "escaped.txt").exists())
        assertFalse(File(files.parentFile, "escaped.txt").exists())
        assertFalse(File(files, "voices/escaped.txt").exists())
    }

    // ------------------------------------------------------------------ things that are refused

    @Test fun explainsWhatIsWrong() {
        val lfs = problem(picked("x.onnx", "version https://git-lfs.github.com/spec/v1\noid sha256:1\nsize 9\n".toByteArray()))
        assertTrue(lfs, lfs.contains("LFS"))
        val two = problem(
            picked("a.onnx", onnx(mapOf("model_type" to "vits"))), picked("b.onnx", onnx(mapOf("model_type" to "vits"), seed = 1)),
            picked("tokens.txt", "a 1\n".toByteArray()),
        )
        assertTrue(two, two.contains("不止一个"))
        val training = problem(picked("G_1000.pth", ByteArray(500)))
        assertTrue(training, training.contains("训练"))
        val cloning = problem(picked("zipvoice.onnx", onnx(mapOf("model_type" to "zipvoice"))))
        assertTrue(cloning, cloning.contains("克隆"))
        val unknown = problem(picked("what.onnx", onnx(mapOf("model_type" to "whisper"))))
        assertTrue(unknown, unknown.contains("没认出"))
        val noTokens = problem(picked("v.onnx", onnx(mapOf("model_type" to "vits"))))
        assertTrue(noTokens, noTokens.contains("tokens.txt"))
        val sevenZip = problem(picked("v.7z", byteArrayOf(0x37, 0x7a, 0xbc.toByte(), 0xaf.toByte(), 0x27, 0x1c, 0, 4)))
        assertTrue(sevenZip, sevenZip.contains("7z"))
        val broken = problem(picked("v.tar.bz2", "BZh91AY&SY-and-then-nothing-useful".toByteArray()))
        assertTrue(broken, broken.contains("解不开"))
        assertTrue(CustomVoices.list(c).isEmpty())
    }

    // ------------------------------------------------------------------ living with them

    @Test fun renameSelectAndDelete() {
        val pack = import(picked("zh_CN-test-medium.onnx", onnx()), picked("zh_CN-test-medium.onnx.json", piperJson()))
        CustomVoices.rename(c, pack.id, "  小橘\n的声音  ")
        assertEquals("小橘 的声音", VoicePacks.find(c, pack.id)!!.name)
        VoiceSettings.setPack(c, pack.id)
        assertEquals(pack.id, VoiceSettings.packId(c))
        assertEquals(pack.id, VoiceSettings.choice(c).pack)
        VoicePacks.delete(c, VoicePacks.find(c, pack.id)!!)
        assertFalse(VoicePacks.dir(c, pack.id).exists())
        assertNull(VoicePacks.find(c, pack.id))
        assertEquals(VoicePacks.BUILTIN, VoiceSettings.packId(c))
    }

    @Test fun idsCannotPointOutsideTheVoicesFolder() {
        assertNull(VoicePacks.find(c, "custom-../../x"))
        assertNull(VoicePacks.find(c, "custom-nothing"))
        assertNotNull(VoicePacks.find(c, VoicePacks.BUILTIN))
    }

    @Test fun modelTypes() {
        assertEquals(VoiceKind.KITTEN, CustomVoices.kindOf("kitten-tts"))
        assertEquals(VoiceKind.KOKORO, CustomVoices.kindOf("kokoro"))
        assertEquals(VoiceKind.MATCHA, CustomVoices.kindOf("matcha-tts"))
        assertEquals(VoiceKind.VITS, CustomVoices.kindOf("vits"))
        assertEquals(VoiceKind.VITS, CustomVoices.kindOf("melo-vits"))
        assertNull(CustomVoices.kindOf("vocos"))
        assertNull(CustomVoices.kindOf(null))
    }

    @Test fun skipsHugeGrammarFiles() {
        val archive = tarBz2(mapOf(
            "v/model.onnx" to onnx(mapOf("model_type" to "vits")),
            "v/tokens.txt" to "a 1\n".toByteArray(),
            "v/small.far" to ByteArray(10),
            "v/rule.far" to ByteArray(21 * 1024 * 1024),
        ))
        val pack = import(picked("v.tar.bz2", archive))
        assertEquals(listOf("small.far"), pack.fars)
        assertFalse(File(VoicePacks.dir(c, pack.id), "rule.far").exists())
    }

    @Test fun sampleRates() {
        assertEquals("22.05kHz", CustomVoices.khz(22050))
        assertEquals("44.1kHz", CustomVoices.khz(44100))
        assertEquals("24kHz", CustomVoices.khz(24000))
    }
}
