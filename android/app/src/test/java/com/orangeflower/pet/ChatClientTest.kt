package com.orangeflower.pet

import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import java.net.InetAddress
import java.net.ServerSocket

/** The request logic against a small fake model server. */
class ChatClientTest {

    private class Seen(val method: String, val path: String, val headers: Map<String, String>, val body: String)

    private lateinit var server: ServerSocket
    private val seen = mutableListOf<Seen>()
    /** Answers a request with (status, extra headers, body). */
    private var answer: (Seen) -> Triple<Int, Map<String, String>, String> = { Triple(404, emptyMap(), "") }

    private val port get() = server.localPort
    private val root get() = "http://127.0.0.1:$port"

    @Before fun setUp() {
        server = ServerSocket(0, 10, InetAddress.getLoopbackAddress())
        Thread {
            while (!server.isClosed) {
                val sock = try { server.accept() } catch (e: Exception) { break }
                sock.use {
                    val input = it.getInputStream()
                    fun line(): String {
                        val sb = StringBuilder()
                        while (true) {
                            val b = input.read()
                            if (b < 0 || b == '\n'.code) break
                            if (b != '\r'.code) sb.append(b.toChar())
                        }
                        return sb.toString()
                    }
                    val first = line().split(" ")
                    val headers = HashMap<String, String>()
                    while (true) {
                        val l = line()
                        if (l.isEmpty()) break
                        headers[l.substringBefore(':').trim().lowercase()] = l.substringAfter(':').trim()
                    }
                    val len = headers["content-length"]?.toInt() ?: 0
                    val body = ByteArray(len)
                    var read = 0
                    while (read < len) { val n = input.read(body, read, len - read); if (n < 0) break; read += n }
                    val s = Seen(first[0], first[1], headers, String(body, Charsets.UTF_8))
                    synchronized(seen) { seen += s }
                    val (code, extra, text) = answer(s)
                    val bytes = text.toByteArray()
                    val head = StringBuilder("HTTP/1.1 $code X\r\nContent-Length: ${bytes.size}\r\nConnection: close\r\n")
                    extra.forEach { (k, v) -> head.append("$k: $v\r\n") }
                    head.append("\r\n")
                    it.getOutputStream().apply { write(head.toString().toByteArray()); write(bytes); flush() }
                }
            }
        }.apply { isDaemon = true; start() }
    }

    @After fun tearDown() { server.close() }

    private fun openAiReply(text: String) =
        Triple(200, emptyMap<String, String>(), JSONObject().put("choices", org.json.JSONArray().put(
            JSONObject().put("message", JSONObject().put("role", "assistant").put("content", text)))).toString())

    private fun ep(base: String, custom: Boolean = true, format: String = ChatConfig.FORMAT_OPENAI, key: String = "sk-test") =
        Endpoint(format, base, "m-${System.nanoTime()}", key, custom)

    private val hello = listOf(Msg("user", "你好"))

    @Test fun addsV1WhenTheAddressLacksIt() {
        answer = { s -> if (s.path == "/v1/chat/completions") openAiReply("【开心】你好") else Triple(404, emptyMap(), "{\"error\":\"not found\"}") }
        val r = ChatClient.request(ep(root), "sys", hello, null) { null }
        assertEquals("【开心】你好", r.text)
        assertEquals("$root/v1", r.fixedBase)
        assertEquals(listOf("/chat/completions", "/v1/chat/completions"), seen.map { it.path })
    }

    @Test fun aWebPageMeansTheAddressIsWrong() {
        // relay panels answer unknown paths with their web page
        answer = { s -> if (s.path == "/v1/chat/completions") openAiReply("嗯") else Triple(200, emptyMap(), "<!doctype html><html>panel</html>") }
        val r = ChatClient.request(ep(root), "sys", hello, null) { null }
        assertEquals("$root/v1", r.fixedBase)
    }

    @Test fun builtInProvidersAreNotRewritten() {
        answer = { Triple(404, emptyMap(), "{\"error\":{\"message\":\"model not found\"}}") }
        try {
            ChatClient.request(ep(root, custom = false), "sys", hello, null) { null }
            fail()
        } catch (e: ApiError) {
            assertEquals(404, e.code)
            assertEquals("model not found", e.detail)
        }
        assertEquals(1, seen.size)
    }

    @Test fun theOriginalErrorIsShownWhenV1DoesNotHelpEither() {
        answer = { Triple(404, emptyMap(), "{\"error\":\"no such route\"}") }
        try {
            ChatClient.request(ep(root), "sys", hello, null) { null }
            fail()
        } catch (e: ApiError) {
            assertEquals("no such route", e.detail)
        }
        assertEquals(2, seen.size)
    }

    @Test fun aModelWithoutVisionGetsTheMessageWithoutThePictureAndIsToldSo() {
        answer = { s ->
            if (s.body.contains("image_url")) Triple(400, emptyMap(), "{\"error\":{\"message\":\"unknown variant `image_url`, expected `text`\"}}")
            else openAiReply("【思考】我没看到图片诶。")
        }
        val history = listOf(Msg("user", IMAGE_PREFIX + "这是什么", image = "a.jpg"))
        val e = ep("$root/v1")
        val r = ChatClient.request(e, "sys", history, null) { "QUJD" }
        assertTrue(r.imageDropped)
        assertEquals("【思考】我没看到图片诶。", r.text)
        assertEquals(2, seen.size)
        val retry = JSONObject(seen[1].body).getJSONArray("messages").getJSONObject(1)
        val text = retry.getString("content")
        assertTrue(text, text.startsWith(IMAGE_PREFIX + "（系统提示：这张图片没能发给你"))
        assertTrue(text.endsWith("这是什么"))
        // the next picture to the same model goes straight without
        seen.clear()
        val r2 = ChatClient.request(e, "sys", history, null) { "QUJD" }
        assertTrue(r2.imageDropped)
        assertEquals(1, seen.size)
        assertFalse(seen[0].body.contains("image_url"))
    }

    @Test fun picturesReachVisionModelsInBothFormats() {
        answer = { s ->
            if (s.path.endsWith("/messages")) Triple(200, emptyMap(), "{\"content\":[{\"type\":\"text\",\"text\":\"【开心】是只猫。\"}]}")
            else openAiReply("【开心】是只猫。")
        }
        val history = listOf(Msg("user", IMAGE_PREFIX + "看", image = "cat.jpg"))
        val o = ChatClient.request(ep("$root/v1"), "sys", history, null) { "Q0FU" }
        assertFalse(o.imageDropped)
        val oc = JSONObject(seen.last().body).getJSONArray("messages").getJSONObject(1).getJSONArray("content")
        assertEquals("data:image/jpeg;base64,Q0FU", oc.getJSONObject(1).getJSONObject("image_url").getString("url"))
        val a = ChatClient.request(ep("$root/v1", format = ChatConfig.FORMAT_ANTHROPIC), "sys", history, null) { "Q0FU" }
        assertEquals("【开心】是只猫。", a.text)
        val ac = JSONObject(seen.last().body).getJSONArray("messages").getJSONObject(0).getJSONArray("content")
        assertEquals("Q0FU", ac.getJSONObject(0).getJSONObject("source").getString("data"))
        assertEquals("sk-test", seen.last().headers["x-api-key"])
    }

    @Test fun aWrongKeyIsNotMistakenForAPictureProblem() {
        answer = { Triple(401, emptyMap(), "{\"error\":{\"message\":\"invalid api key\"}}") }
        try {
            ChatClient.request(ep("$root/v1"), "sys", listOf(Msg("user", IMAGE_PREFIX, image = "x.jpg")), null) { "QQ==" }
            fail()
        } catch (e: ApiError) {
            assertEquals(401, e.code)
            assertTrue(ChatClient.explain(e).startsWith("Key 不对"))
        }
        assertEquals(1, seen.size)
    }

    @Test fun noKeyMeansNoAuthHeader() {
        answer = { openAiReply("嗯") }
        ChatClient.request(ep("$root/v1", key = ""), "sys", hello, null) { null }
        assertNull(seen.single().headers["authorization"])
        assertTrue(JSONObject(seen.single().body).has("stream"))
    }

    @Test fun followsARedirectOnTheSameHostOnly() {
        answer = { s ->
            when (s.path) {
                "/old/chat/completions" -> Triple(308, mapOf("Location" to "/v1/chat/completions"), "")
                "/v1/chat/completions" -> openAiReply("到了")
                else -> Triple(301, mapOf("Location" to "https://elsewhere.example/v1/chat/completions"), "")
            }
        }
        assertEquals("到了", ChatClient.request(ep("$root/old"), "sys", hello, null) { null }.text)
        assertEquals("sk-test", seen.last().headers["authorization"]?.removePrefix("Bearer "))
        seen.clear()
        try {
            ChatClient.request(ep("$root/v2"), "sys", hello, null) { null }
            fail()
        } catch (e: ApiError) {
            assertTrue(e.detail.contains("elsewhere.example"))
        }
        assertTrue(seen.none { it.path.contains("elsewhere") })
    }

    @Test fun reasoningIsLeftOutAndAnEmptyAnswerIsExplained() {
        answer = { openAiReply("<think>用户在打招呼……</think>\n【开心】你好呀") }
        assertEquals("【开心】你好呀", ChatClient.request(ep("$root/v1"), "sys", hello, null) { null }.text)
        answer = { Triple(200, emptyMap(), "{\"choices\":[{\"message\":{\"content\":null,\"reasoning_content\":\"想了很久\"},\"finish_reason\":\"length\"}]}") }
        try {
            ChatClient.request(ep("$root/v1"), "sys", hello, null) { null }
            fail()
        } catch (e: IllegalStateException) {
            assertTrue(e.message!!.contains("推理"))
        }
    }

    @Test fun listsModelsAndFindsV1() {
        answer = { s -> if (s.path == "/v1/models") Triple(200, emptyMap(), "{\"data\":[{\"id\":\"b-model\"},{\"id\":\"a-model\"}]}") else Triple(404, emptyMap(), "") }
        assertEquals(listOf("a-model", "b-model"), ChatClient.modelsAt(ChatConfig.FORMAT_OPENAI, "$root/v1", "k"))
        assertEquals("Bearer k", seen.last().headers["authorization"])
    }

    @Test fun modelListLeavesOutModelsThatCannotChat() {
        val ids = listOf("models/gemini-3.8-flash", "models/text-embedding-004", "gpt-5.5", "tts-1", "whisper-1", "dall-e-3",
            "gpt-image-1", "omni-moderation-latest", "gpt-4o-realtime-preview", "deepseek-chat")
        answer = { Triple(200, emptyMap(), JSONObject().put("data", org.json.JSONArray(ids.map { JSONObject().put("id", it) })).toString()) }
        assertEquals(listOf("deepseek-chat", "gemini-3.8-flash", "gpt-5.5"), ChatClient.modelsAt(ChatConfig.FORMAT_OPENAI, root, "k"))
        // a list of nothing but such models is shown as it is
        answer = { Triple(200, emptyMap(), "{\"data\":[{\"id\":\"nomic-embed-text\"}]}") }
        assertEquals(listOf("nomic-embed-text"), ChatClient.modelsAt(ChatConfig.FORMAT_OPENAI, root, "k"))
    }

    @Test fun anthropicModelListUsesTheSameHeadersAsChat() {
        answer = { Triple(200, emptyMap(), "{\"data\":[{\"id\":\"claude-x\"}]}") }
        ChatClient.modelsAt(ChatConfig.FORMAT_ANTHROPIC, "$root/v1", "k")
        assertEquals("k", seen.last().headers["x-api-key"])
        assertEquals("Bearer k", seen.last().headers["authorization"])   // gateways take either
        assertEquals("2023-06-01", seen.last().headers["anthropic-version"])
    }

    @Test fun retiredModelsAreExplained() {
        val gone = listOf(
            ApiError(404, "model: claude-3-opus-20240229"),
            ApiError(404, "The model `gpt-4-0314` does not exist or you do not have access to it."),
            ApiError(404, "models/gemini-1.0-pro is not found for API version v1beta, or is not supported for generateContent."),
            ApiError(400, "Model Not Exist"),
            ApiError(400, "The model `llama3-70b-8192` has been decommissioned and is no longer supported."),
            ApiError(404, "model \"llama3\" not found, try pulling it first"),
            ApiError(503, "当前分组 default 下对于模型 gpt-9 无可用渠道"),
            ApiError(400, "无效的模型名称"),
        )
        for (e in gone) assertTrue(e.detail, ChatClient.explain(e).contains("查询可用的模型"))
        val other = listOf(
            ApiError(400, "This model's maximum context length is 8192 tokens."),
            ApiError(400, "该模型不支持图片输入"),
            ApiError(401, "invalid model access key"),
            ApiError(500, "internal error"),
            ApiError(404, "<html>model not found</html>", notJson = true),
        )
        for (e in other) assertFalse(e.detail, ChatClient.explain(e).contains("查询可用的模型"))
    }
}

class ChatConfigTest {
    @Test fun customAddressesAreTidied() {
        assertEquals("https://api.example.com/v1", ChatConfig.normalizeBase(" api.example.com/v1/ "))
        assertEquals("https://api.example.com/v1", ChatConfig.normalizeBase("https：／／api。example．com/v1"))
        assertEquals("https://api.example.com/v1", ChatConfig.normalizeBase("https://api.example.com/v1/chat/completions"))
        assertEquals("https://api.example.com/v1", ChatConfig.normalizeBase("https://api.example.com/v1/messages"))
        assertEquals("http://192.168.1.5:11434/v1", ChatConfig.normalizeBase("http://192.168.1.5:11434/v1"))
        assertEquals("", ChatConfig.normalizeBase("  "))
    }

    @Test fun keysLoseStrayCharacters() {
        assertEquals("sk-abc123", ChatConfig.cleanKey(" Bearer sk-abc\u200B123\n"))
        assertEquals("sk-abc", ChatConfig.cleanKey("sk-abc"))
    }

    @Test fun v1IsOnlyAddedWhereThereIsNoVersion() {
        assertEquals("https://x.com/v1", ChatClient.withV1("https://x.com"))
        assertEquals("https://api.groq.com/openai/v1", ChatClient.withV1("https://api.groq.com/openai"))
        assertNull(ChatClient.withV1("https://x.com/v1"))
        assertNull(ChatClient.withV1("https://generativelanguage.googleapis.com/v1beta/openai"))
        assertNull(ChatClient.withV1("https://open.bigmodel.cn/api/paas/v4"))
    }

    @Test fun onlyRecentPicturesAreSentAgain() {
        val h = listOf(
            Msg("user", IMAGE_PREFIX, image = "old.jpg"), Msg("assistant", "a"),
            Msg("user", "b"), Msg("assistant", "c"),
            Msg("user", IMAGE_PREFIX, image = "mid.jpg"), Msg("assistant", "d"),
            Msg("user", "那左边那个呢？"),
        )
        assertEquals(listOf(4), ChatClient.picturesToSend(h))
        assertEquals(emptyList<Int>(), ChatClient.picturesToSend(h + Msg("assistant", "e") + Msg("user", "f")))
    }

    @Test fun picturesSurviveMergingAndTitles() {
        val t = ChatClient.turns(listOf(Msg("user", "【互动】戳"), Msg("user", IMAGE_PREFIX + "看", image = "p.jpg")), mapOf(1 to listOf("IMG")), false)
        assertEquals(1, t.size)
        assertEquals(listOf("IMG"), t[0].images)
        assertEquals("图片", ChatStore.autoTitle(listOf(Msg("user", IMAGE_PREFIX, image = "p.jpg"))))
        assertEquals("这只猫", ChatStore.autoTitle(listOf(Msg("user", IMAGE_PREFIX + "这只猫", image = "p.jpg"))))
    }

    @Test fun storedPicturesAndNotesComeBack() {
        val c = FakeContext(java.nio.file.Files.createTempDirectory("chat").toFile())
        ChatStore.save(c, "k", listOf(Msg("user", IMAGE_PREFIX + "看", image = "p.jpg"), Msg("assistant", "嗯", note = ChatClient.NOTE_NO_VISION)))
        val back = ChatStore.load(c, "k")
        assertEquals("p.jpg", back[0].image)
        assertEquals(ChatClient.NOTE_NO_VISION, back[1].note)
        assertNull(back[1].image)
        assertEquals(setOf("p.jpg"), ChatStore.referencedImages(c))
    }

    @Test fun claudetteNameIsReadInChinese() {
        assertEquals("我是克劳黛特，她是克劳娘", Voice.chineseReading("我是Claudette，她是Clau娘"))
    }
}
