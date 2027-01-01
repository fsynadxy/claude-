package com.orangeflower.pet

import org.apache.commons.compress.archivers.tar.TarArchiveEntry
import org.apache.commons.compress.archivers.tar.TarArchiveOutputStream
import org.apache.commons.compress.compressors.bzip2.BZip2CompressorOutputStream
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.net.InetAddress
import java.net.ServerSocket
import java.nio.file.Files
import java.security.MessageDigest

class VoicePacksTest {

    private lateinit var server: ServerSocket
    private lateinit var files: File
    private var archive = ByteArray(0)
    private var requests = mutableListOf<String?>()   // Range header of each request
    private var gone = false

    @Before fun setUp() {
        files = Files.createTempDirectory("voices").toFile()
        // a minimal HTTP server that understands Range requests
        server = ServerSocket(0, 5, InetAddress.getLoopbackAddress())
        Thread {
            while (!server.isClosed) {
                val sock = try { server.accept() } catch (e: Exception) { break }
                sock.use {
                    val reader = it.getInputStream().bufferedReader()
                    var range: String? = null
                    while (true) {
                        val l = reader.readLine() ?: break
                        if (l.isEmpty()) break
                        if (l.startsWith("Range:", ignoreCase = true)) range = l.substringAfter(':').trim()
                    }
                    requests += range
                    if (gone) {
                        it.getOutputStream().apply { write("HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".toByteArray()); flush() }
                        return@use
                    }
                    val from = range?.removePrefix("bytes=")?.substringBefore('-')?.toInt() ?: 0
                    val body = archive.copyOfRange(from, archive.size)
                    val head = (if (from > 0) "HTTP/1.1 206 Partial Content\r\nContent-Range: bytes $from-${archive.size - 1}/${archive.size}\r\n"
                        else "HTTP/1.1 200 OK\r\n") + "Content-Length: ${body.size}\r\nConnection: close\r\n\r\n"
                    it.getOutputStream().apply { write(head.toByteArray()); write(body); flush() }
                }
            }
        }.apply { isDaemon = true; start() }
    }

    @After fun tearDown() {
        server.close()
        files.deleteRecursively()
    }

    private fun tarBz2(entries: Map<String, String>): ByteArray {
        val bytes = ByteArrayOutputStream()
        TarArchiveOutputStream(BZip2CompressorOutputStream(bytes)).use { tar ->
            for ((name, text) in entries) {
                val data = text.toByteArray()
                tar.putArchiveEntry(TarArchiveEntry(name).apply { size = data.size.toLong() })
                tar.write(data)
                tar.closeArchiveEntry()
            }
        }
        return bytes.toByteArray()
    }

    private fun sha(b: ByteArray) = MessageDigest.getInstance("SHA-256").digest(b).joinToString("") { "%02x".format(it) }

    private fun pack(sha: String = sha(archive), bytes: Long = archive.size.toLong()) = VoicePack(
        id = "test", name = "测试", blurb = "", note = "", kind = VoiceKind.KOKORO,
        downloads = listOf(VoiceDownload("http://127.0.0.1:${server.localPort}/test.tar.bz2", sha, bytes)),
        diskMb = 1,
        keep = listOf("model.int8.onnx", "tokens.txt", "dict/", "espeak-ng-data/"),
        rename = mapOf("model.int8.onnx" to "model.onnx"),
    )

    @Test fun keepsOnlyListedFilesAndRenames() {
        val p = pack("x")
        assertEquals("model.onnx", VoicePacks.installedName(p, "kokoro/model.int8.onnx"))
        assertEquals("dict/jieba.dict.utf8", VoicePacks.installedName(p, "kokoro/dict/jieba.dict.utf8"))
        assertEquals("espeak-ng-data/cmn_dict", VoicePacks.installedName(p, "kokoro/espeak-ng-data/cmn_dict"))
        assertNull(VoicePacks.installedName(p, "kokoro/espeak-ng-data/ru_dict"))
        assertNull(VoicePacks.installedName(p, "kokoro/README.md"))
        assertNull(VoicePacks.installedName(p, "kokoro/"))
    }

    @Test fun downloadResumesVerifiesAndInstalls() {
        archive = tarBz2(mapOf(
            "kokoro/model.int8.onnx" to "MODEL".repeat(5000),
            "kokoro/tokens.txt" to "a 1\nb 2\n",
            "kokoro/README.md" to "skip me",
            "kokoro/espeak-ng-data/ru_dict" to "skip me too",
            "kokoro/dict/../../../escape.txt" to "must not leave the pack folder",
        ))
        val c = FakeContext(files)
        val p = pack()
        // pretend an earlier attempt stopped halfway
        val part = File(files, "voices/.part/test.tar.bz2.part")
        part.parentFile!!.mkdirs()
        part.writeBytes(archive.copyOfRange(0, archive.size / 2))

        var lastPhase = ""
        VoicePacks.install(c, p, progress = { _, _, phase -> lastPhase = phase }, cancelled = { false })

        assertEquals("bytes=${archive.size / 2}-", requests.single())
        assertEquals("安装中", lastPhase)
        val dir = VoicePacks.dir(c, "test")
        assertEquals("MODEL".repeat(5000), File(dir, "model.onnx").readText())
        assertTrue(File(dir, "tokens.txt").exists())
        assertFalse(File(dir, "README.md").exists())
        assertFalse(File(dir, "espeak-ng-data/ru_dict").exists())
        assertFalse(File(files, "escape.txt").exists())
        assertFalse(File(files.parentFile, "escape.txt").exists())
        assertTrue(VoicePacks.isInstalled(c, p))
        assertFalse(part.exists())
    }

    /** The smallest file [OnnxMeta] takes for a model: ir_version, producer name, empty graph. */
    private val onnx = "\u0008\u0007\u0012\u000Asherpatest\u003A\u0000"

    private val whole = mapOf(
        "kokoro/model.int8.onnx" to onnx,
        "kokoro/tokens.txt" to "a 1\nb 2\n",
        "kokoro/dict/jieba.dict.utf8" to "词 1",
        "kokoro/espeak-ng-data/cmn_dict" to "x",
    )

    @Test fun changedFileWithMissingPartsIsRefused() {
        // same size, different content, and it lacks what the engine needs
        archive = tarBz2(mapOf("kokoro/tokens.txt" to "x"))
        val c = FakeContext(files)
        try {
            VoicePacks.install(c, pack("0".repeat(64)), progress = { _, _, _ -> }, cancelled = { false })
            fail("should not install")
        } catch (e: IOException) {
            assertTrue(e.message, e.message!!.contains("上游换了新的文件"))
            assertTrue(e.message, e.message!!.contains("缺少 model.onnx"))
            assertTrue(e.message, e.message!!.contains("导入的声音"))
        }
        assertFalse(VoicePacks.isInstalled(c, pack("0".repeat(64))))
        assertFalse(File(files, "voices/.part/test.tar.bz2.part").exists())
        assertFalse(File(files, "voices/test.tmp").exists())
    }

    @Test fun reuploadedFileIsTakenFromGitHubWhenItIsWhole() {
        archive = tarBz2(whole)
        val c = FakeContext(files)
        // the app pinned an older upload with another size and checksum
        val p = pack("1".repeat(64), bytes = archive.size + 7L)
        var lastTotal = 0L
        VoicePacks.install(c, p, progress = { _, total, _ -> lastTotal = total }, cancelled = { false })
        assertTrue(VoicePacks.isInstalled(c, p))
        assertEquals(archive.size.toLong(), lastTotal)
        val dir = VoicePacks.dir(c, "test")
        assertTrue(File(dir, "model.onnx").exists())
        assertEquals("changed", File(dir, ".installed").readText())
        assertFalse(File(files, "voices/.part/test.tar.bz2.part").exists())
    }

    @Test fun halfDownloadedNewFileIsResumed() {
        archive = tarBz2(whole)
        val c = FakeContext(files)
        val part = File(files, "voices/.part/test.tar.bz2.part")
        part.parentFile!!.mkdirs()
        part.writeBytes(archive.copyOfRange(0, archive.size / 2))
        VoicePacks.install(c, pack("1".repeat(64), bytes = archive.size + 7L), progress = { _, _, _ -> }, cancelled = { false })
        // first ask (pinned size) learns the file changed, the second carries on from the same place
        assertEquals(listOf("bytes=${archive.size / 2}-", "bytes=${archive.size / 2}-"), requests)
        assertTrue(File(VoicePacks.dir(c, "test"), "tokens.txt").exists())
    }

    @Test fun brokenModelInAChangedFileIsRefused() {
        archive = tarBz2(whole + ("kokoro/model.int8.onnx" to "not a model at all, just text"))
        val c = FakeContext(files)
        try {
            VoicePacks.install(c, pack("1".repeat(64), bytes = archive.size + 7L), progress = { _, _, _ -> }, cancelled = { false })
            fail("should not install")
        } catch (e: IOException) {
            assertTrue(e.message, e.message!!.contains("model.onnx 不是完整的模型"))
        }
    }

    @Test fun fileRemovedUpstreamSaysSo() {
        archive = tarBz2(whole)
        gone = true
        val c = FakeContext(files)
        try {
            VoicePacks.install(c, pack(), progress = { _, _, _ -> }, cancelled = { false })
            fail("should not install")
        } catch (e: IOException) {
            assertTrue(e.message, e.message!!.contains("GitHub 上已经没有 test.tar.bz2"))
        }
        // GitHub answered: no need to ask the mirrors
        assertEquals(1, requests.size)
    }

    @Test fun catalogPacksPassTheirOwnCheck() {
        // what each catalog pack keeps, unpacked, must count as complete
        for (p in VoicePacks.catalog + VoicePacks.ASR) {
            if (p.builtin) continue
            val dir = File(files, "check-${p.id}").apply { mkdirs() }
            for (k in p.keep) {
                if (k.endsWith("/")) File(dir, k + "x").apply { parentFile!!.mkdirs(); writeText("x") }
                else File(dir, p.rename[k] ?: k).apply { parentFile!!.mkdirs(); writeText(if (k.endsWith(".onnx")) onnx else "x") }
            }
            p.downloads.mapNotNull { it.saveAs }.forEach { File(dir, it).writeText(if (it.endsWith(".onnx")) onnx else "x") }
            assertEquals(p.id, emptyList<String>(), VoicePacks.problems(p, dir))
            File(dir, p.rename.values.firstOrNull() ?: p.keep.first()).delete()
            assertTrue(p.id, VoicePacks.problems(p, dir).isNotEmpty())
        }
    }
}

class ChineseReadingTest {
    @org.junit.Test fun namesAndAbbreviationsGetChineseReadings() {
        org.junit.Assert.assertEquals("我是 克劳娘，也叫克劳德。", Voice.chineseReading("我是 Clau娘，也叫Claude。"))
        org.junit.Assert.assertEquals("这个诶艾很聪明，欧开", Voice.chineseReading("这个AI很聪明，OK"))
        org.junit.Assert.assertEquals("hello 世界", Voice.chineseReading("hello 世界"))
        org.junit.Assert.assertEquals("我是克劳娘", Voice.chineseReading("我是Clau娘"))       // no space before the name
        org.junit.Assert.assertEquals("用诶艾写的", Voice.chineseReading("用AI写的"))
    }

    @Test fun aHalfBracketIsNotSpokenAndNamesAreReadTheChineseWay() {
        val speakable = Voice::class.java.getDeclaredMethod("speakable", String::class.java).apply { isAccessible = true }
        fun say(t: String) = speakable.invoke(Voice, t) as String
        assertEquals("哦，开始了啊，", say("哦，开始了啊（"))
        assertEquals("那个是你的啊", say("那个是你的啊（）"))
        assertEquals("你先睡吧", say("你先睡罢"))
        assertEquals("罢工了", say("罢工了"))
        assertEquals("我是克劳莉", Voice.nameReading("我是claurie"))
        assertEquals("克劳莉，克劳黛特，克劳德", Voice.nameReading("Claurie，Claudette，Claude"))
    }

    @Test fun aVeryLongLineWithoutFullStopsIsSpokenInPieces() {
        val long = "今天本来想把那关打完来着，结果打到一半汽水喝完了，出去买的时候发现没带手机，回来拿手机又躺下了，躺着躺着就睡着了，醒过来已经晚上了，然后就到现在了"
        val parts = Voice.sentences(long)
        assertTrue(parts.toString(), parts.size >= 2 && parts.all { it.length <= 61 })
        assertEquals(long, parts.joinToString(""))
        assertEquals(listOf("行，就这样罢"), Voice.sentences("行，就这样罢"))
    }

    @Test fun pausesInsideALineGetLonger() {
        val rate = 24000
        fun tone(s: Float) = FloatArray((s * rate).toInt()) { kotlin.math.sin(it * 0.1f) * 0.5f }
        val line = tone(0.6f) + FloatArray((0.15f * rate).toInt()) + tone(0.6f) + FloatArray((0.3f * rate).toInt())
        val out = Pauses.stretch(line, rate)
        assertEquals(0.25f, (out.size - line.size) / rate.toFloat(), 0.01f)     // the break in the middle, not the silence at the end
        assertEquals(line.sum(), out.sum(), 1f)
        val steady = tone(1f)
        assertTrue(Pauses.stretch(steady, rate) === steady)
    }

    @Test fun claurieVoiceIsCompleteAndComesFromThisProject() {
        val p = VoicePacks.catalog.first { it.id == VoicePacks.CLAURIE }
        assertEquals(VoiceKind.ZIPVOICE, p.kind)
        assertTrue(p.downloads.single().url.startsWith("https://github.com/fsynadxy/claude-/releases/download/voices/"))
        for (f in p.keep) assertEquals(f, VoicePacks.installedName(p, "claurie-voice/$f"))
        assertNull(VoicePacks.installedName(p, "claurie-voice/README.md"))
    }
}
