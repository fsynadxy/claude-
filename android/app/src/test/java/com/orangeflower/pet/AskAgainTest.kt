package com.orangeflower.pet

import android.app.Application
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

/** Sending again after a failure, asking for another answer, and replies that run out of room. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class AskAgainTest {
    private val app: Application get() = RuntimeEnvironment.getApplication()
    private lateinit var server: FakeModelServer
    private val card get() = CardStore.active(app)

    @Before fun setUp() {
        server = FakeModelServer()
        ChatConfig.save(app, ChatConfig.CUSTOM, "test-model", "", "小明", server.base, ChatConfig.FORMAT_OPENAI)
    }

    @After fun tearDown() = server.close()

    private fun ask(text: String): Result<Reply> {
        var got: Result<Reply>? = null
        ChatClient.ask(app, card, text) { got = it }
        waitFor { got != null }
        return got!!
    }

    private fun again(replace: Boolean): Result<Reply>? {
        var got: Result<Reply>? = null
        ChatClient.again(app, card, replace) { got = it } ?: return null
        waitFor { got != null }
        return got!!
    }

    @Test fun aMessageWithoutReplyIsSentAgainOnce() {
        server.status = 500
        assertTrue(ask("在吗").isFailure)
        assertEquals(listOf("user"), ChatStore.load(app, card.id).map { it.role })
        // nothing to replace yet
        assertNull(ChatClient.again(app, card, replace = true) { })

        server.status = 200
        server.reply = "【开心】在呢。"
        assertTrue(again(replace = false)!!.isSuccess)
        val h = ChatStore.load(app, card.id)
        assertEquals(listOf("在吗", "【开心】在呢。"), h.map { it.content })
        // the second request carried the message once
        assertEquals(1, server.messages(1).count { it == ("user" to "在吗") })
        assertTrue(h.all { it.at > 0 })
    }

    @Test fun anotherAnswerReplacesTheLastOneButOnlyOnSuccess() {
        server.reply = "【平静】第一个回答"
        ask("讲个笑话")
        server.status = 500
        assertTrue(again(replace = true)!!.isFailure)
        assertEquals("【平静】第一个回答", ChatStore.load(app, card.id).last().content)

        server.status = 200
        server.reply = "【开心】第二个回答"
        assertTrue(again(replace = true)!!.isSuccess)
        assertEquals(listOf("讲个笑话", "【开心】第二个回答"), ChatStore.load(app, card.id).map { it.content })
        // her old answer was not sent along
        assertTrue(server.messages(2).none { it.second.contains("第一个回答") })
    }

    @Test fun pokesAndScreenshotsAreNotAskedAgain() {
        server.status = 500
        ask(ACTION_PREFIX + "戳了戳你")
        assertNull(ChatClient.again(app, card, replace = false) { })
    }

    @Test fun aCutOffReplySaysSo() {
        server.reply = "【开心】从前有座山，山里有座庙，庙里"
        server.finish = "length"
        assertEquals("【开心】从前有座山，山里有座庙，庙里……（太长了，没说完）", ask("讲故事").getOrThrow().text)
    }

    @Test fun herPromptKnowsTheTimeAndThePause() {
        ChatStore.save(app, card.id, listOf(
            Msg("user", "晚安", at = System.currentTimeMillis() - 3 * 86_400_000L),
            Msg("assistant", "【平静】晚安。", at = System.currentTimeMillis() - 3 * 86_400_000L),
        ))
        server.reply = "【开心】好久不见！"
        ask("我回来了")
        val system = server.messages(0).first().second
        assertTrue(system, system.contains("【现在】现在是小明那边的"))
        assertTrue(system, system.contains("你们上一次说话是在3天以前"))
    }
}
