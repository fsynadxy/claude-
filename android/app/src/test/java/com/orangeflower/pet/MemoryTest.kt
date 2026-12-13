package com.orangeflower.pet

import android.app.Application
import android.os.Looper
import org.json.JSONArray
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import java.net.InetAddress
import java.net.ServerSocket
import java.nio.file.Files

class MemoriesTest {
    private val c = FakeContext(Files.createTempDirectory("memory").toFile())

    @Test fun editingKeepsTheDateAndMergesRepeats() {
        Memories.add(c, "k", "{{user}}的生日是下周三", now = 1000L)
        Memories.add(c, "k", "{{user}}不吃香菜", now = 2000L)
        assertTrue(Memories.update(c, "k", 0, "{{user}}的生日是12月16日"))
        assertEquals(Memory("{{user}}的生日是12月16日", 1000L), Memories.list(c, "k")[0])
        assertFalse(Memories.update(c, "k", 0, "{{user}}的生日是12月16日"))   // unchanged
        // saying what the other one says drops this one
        assertTrue(Memories.update(c, "k", 0, "{{user}}不吃香菜"))
        assertEquals(listOf("{{user}}不吃香菜"), Memories.list(c, "k").map { it.text })
        // emptied: removed
        assertTrue(Memories.update(c, "k", 0, "  "))
        assertTrue(Memories.list(c, "k").isEmpty())
    }

    @Test fun whatTheUserTypesIsAboutThem() {
        assertEquals("{{user}}对猫过敏", Memories.fromUser("我对猫过敏", "你"))
        assertEquals("我们周末去爬山", Memories.fromUser("我们周末去爬山", "你"))
        assertEquals("{{user}}的生日是3月5日", Memories.fromUser("你的生日是3月5日", "你"))
        assertEquals("{{user}}养了一只猫", Memories.fromUser("小明养了一只猫", "小明"))
    }

    @Test fun memoryLinesAreTakenOutOfTheReply() {
        val ex = Memories.extract("【开心】好，我记住啦。\n【记住】小明不吃香菜。")
        assertEquals("【开心】好，我记住啦。", ex.text)
        assertEquals(listOf("小明不吃香菜。"), ex.remember)

        val inline = Memories.extract("【平静】嗯。\n【记住：小明下周三考试】")
        assertEquals("【平静】嗯。", inline.text)
        assertEquals(listOf("小明下周三考试"), inline.remember)

        val forget = Memories.extract("行吧。\n[忘掉] 考试的事\n\n")
        assertEquals("行吧。", forget.text)
        assertEquals(listOf("考试的事"), forget.forget)

        val colon = Memories.extract("好。\n【记住】：喜欢冰美式")
        assertEquals(listOf("喜欢冰美式"), colon.remember)

        val none = Memories.extract("【开心】今天天气真好。")
        assertEquals("【开心】今天天气真好。", none.text)
        assertTrue(none.remember.isEmpty() && none.forget.isEmpty())
    }

    @Test fun nearDuplicatesKeepTheNewestWording() {
        assertEquals("喜欢猫", Memories.add(c, "a", "喜欢猫", now = 1))
        assertNull(Memories.add(c, "a", "  喜欢猫！ ", now = 2))
        assertNull(Memories.add(c, "a", "猫", now = 3))   // already known in more detail
        assertEquals("喜欢猫，养了一只叫团子的橘猫", Memories.add(c, "a", "喜欢猫，养了一只叫团子的橘猫", now = 4))
        assertEquals(listOf("喜欢猫，养了一只叫团子的橘猫"), Memories.list(c, "a").map { it.text })
        assertTrue(Memories.list(c, "b").isEmpty())   // each card remembers on its own
    }

    @Test fun forgetsWhatMatches() {
        Memories.add(c, "a", "小明不吃香菜")
        Memories.add(c, "a", "小明下周三考试")
        assertEquals(listOf("小明下周三考试"), Memories.forget(c, "a", "考试"))
        assertEquals(listOf("小明不吃香菜"), Memories.list(c, "a").map { it.text })
        assertTrue(Memories.forget(c, "a", "x").isEmpty())   // too short to be sure
    }

    @Test fun keepsTheNewestFortyAndShortLines() {
        for (i in 1..45) Memories.add(c, "a", "第${i}件事：" + "很长".repeat(i % 3) + "号码$i", now = i.toLong())
        val list = Memories.list(c, "a")
        assertEquals(Memories.MAX, list.size)
        assertTrue(list.first().text.startsWith("第6件事"))
        assertTrue(list.last().text.startsWith("第45件事"))
        assertEquals(Memories.MAX_CHARS, Memories.add(c, "b", "长".repeat(300))!!.length)
    }

    @Test fun appliesOpsOnlyWhenSwitchedOn() {
        val notes = Memories.apply(c, "a", Memories.Extracted("", listOf("小明不吃香菜"), emptyList()))
        assertEquals(listOf("她记下了：小明不吃香菜"), notes)
        assertTrue(Memories.prompt(c, "a").contains("- 小明不吃香菜"))
        Memories.setEnabled(c, false)
        assertTrue(Memories.apply(c, "a", Memories.Extracted("", listOf("小明怕黑"), emptyList())).isEmpty())
        assertEquals("", Memories.prompt(c, "a"))
        assertEquals(1, Memories.list(c, "a").size)   // switched off, not wiped
        Memories.setEnabled(c, true)
        assertEquals(listOf("她忘掉了：香菜"), Memories.apply(c, "a", Memories.Extracted("", emptyList(), listOf("香菜"))))
        assertTrue(Memories.list(c, "a").isEmpty())
    }
}

/** The whole way: a reply carrying 【记住】 is stored without it, remembered, and sent back in the next prompt. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class MemoryRoundTripTest {
    private val app: Application get() = RuntimeEnvironment.getApplication()
    private lateinit var server: ServerSocket
    private val systems = mutableListOf<String>()
    @Volatile private var replyText = ""

    @Before fun setUp() {
        server = ServerSocket(0, 10, InetAddress.getLoopbackAddress())
        Thread {
            while (!server.isClosed) {
                val sock = try { server.accept() } catch (e: Exception) { break }
                sock.use {
                    val input = it.getInputStream().buffered()
                    val headers = HashMap<String, String>()
                    fun line(): String {
                        val sb = StringBuilder()
                        while (true) { val b = input.read(); if (b < 0 || b == '\n'.code) break; if (b != '\r'.code) sb.append(b.toChar()) }
                        return sb.toString()
                    }
                    line()
                    while (true) { val l = line(); if (l.isEmpty()) break; headers[l.substringBefore(':').trim().lowercase()] = l.substringAfter(':').trim() }
                    val body = ByteArray(headers["content-length"]?.toInt() ?: 0)
                    var read = 0
                    while (read < body.size) { val n = input.read(body, read, body.size - read); if (n < 0) break; read += n }
                    val msgs = JSONObject(String(body, Charsets.UTF_8)).getJSONArray("messages")
                    synchronized(systems) { systems += msgs.getJSONObject(0).getString("content") }
                    val out = JSONObject().put("choices", JSONArray().put(JSONObject().put("message",
                        JSONObject().put("role", "assistant").put("content", replyText)))).toString().toByteArray()
                    it.getOutputStream().apply {
                        write("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: ${out.size}\r\nConnection: close\r\n\r\n".toByteArray())
                        write(out); flush()
                    }
                }
            }
        }.apply { isDaemon = true; start() }
        ChatConfig.save(app, ChatConfig.CUSTOM, "test-model", "", "小明", "http://127.0.0.1:${server.localPort}/v1", ChatConfig.FORMAT_OPENAI)
    }

    @After fun tearDown() { server.close() }

    private fun ask(text: String): Reply {
        var got: Result<Reply>? = null
        ChatClient.ask(app, CardStore.active(app), text) { got = it }
        for (i in 0 until 200) {
            shadowOf(Looper.getMainLooper()).idle()
            if (got != null) break
            Thread.sleep(25)
        }
        return got!!.getOrThrow()
    }

    @Test fun rememberedAcrossRequests() {
        val card = CardStore.active(app)
        replyText = "【开心】好，记住啦。\n【记住】小明不吃香菜"
        val first = ask("我不吃香菜哦")
        assertEquals("【开心】好，记住啦。", first.text)
        assertEquals(listOf("她记下了：小明不吃香菜"), first.memoryNotes)
        assertTrue(systems[0].contains("【记忆】你还没有记下任何关于小明的事"))
        val stored = ChatStore.load(app, card.id).last()
        assertEquals("【开心】好，记住啦。", stored.content)
        assertEquals("她记下了：小明不吃香菜", stored.note)

        replyText = "【平静】嗯，不放香菜。"
        val second = ask("帮我点个外卖吧")
        assertTrue(second.memoryNotes.isEmpty())
        assertTrue(systems[1], systems[1].contains("- 小明不吃香菜"))
        assertFalse(systems[1].contains("{{user}}"))
        assertNotNull(Memories.list(app, card.id).singleOrNull())
    }
}
