package com.orangeflower.pet

import android.app.Activity
import android.app.AlertDialog
import android.app.Application
import android.content.Intent
import android.os.Looper
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowDialog

/** Every screen opens, on a fresh install and with some history, without crashing. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class ScreensSmokeTest {
    private val app: Application get() = RuntimeEnvironment.getApplication()

    private fun <T : Activity> open(cls: Class<T>, intent: Intent? = null): T {
        val c = Robolectric.buildActivity(cls, intent).setup()
        shadowOf(Looper.getMainLooper()).idle()
        return c.get()
    }

    private fun texts(v: View): List<String> = when (v) {
        is TextView -> listOf(v.text.toString())
        is ViewGroup -> (0 until v.childCount).flatMap { texts(v.getChildAt(it)) }
        else -> emptyList()
    }

    private fun click(a: Activity, label: String) {
        fun find(v: View): View? = when {
            v is TextView && v.text.toString() == label -> v
            v is ViewGroup -> (0 until v.childCount).firstNotNullOfOrNull { find(v.getChildAt(it)) }
            else -> null
        }
        val v = find(a.window.decorView) ?: error("no “$label” on ${a.javaClass.simpleName}")
        assertTrue(label, v.performClick() || v is android.widget.CompoundButton)    // a switch flips without reporting it
        shadowOf(Looper.getMainLooper()).idle()
    }

    private fun latestDialog() = ShadowDialog.getLatestDialog() as AlertDialog

    @Test fun everyScreenOpensOnAFreshInstall() {
        for (cls in listOf(MainActivity::class.java, ChatActivity::class.java, CardsActivity::class.java,
            SkinsActivity::class.java, VoicePacksActivity::class.java, VoiceInputActivity::class.java)) {
            val a = open(cls)
            assertTrue(cls.simpleName, texts(a.window.decorView).any { it.isNotBlank() })
        }
        for (skin in listOf(Skins.DEFAULT, Skins.CLAUDETTE, Skins.CLAURIE)) {
            val a = open(ArtActivity::class.java, Intent(app, ArtActivity::class.java).putExtra(ArtActivity.EXTRA_SKIN, skin))
            assertFalse(skin, a.isFinishing)
        }
    }

    @Test fun settingsShowBackupAboutAndLicences() {
        val a = open(MainActivity::class.java)
        val all = texts(a.window.decorView)
        for (t in listOf("备份与恢复", "备份到文件", "从文件恢复", "关于", "开源许可", "查询可用的模型")) assertTrue(t, t in all)
        click(a, "开源许可")
        val licences = texts(latestDialog().window!!.decorView).joinToString("\n")
        assertTrue(licences.contains("sherpa-onnx"))
        assertTrue(licences.contains("GNU GENERAL PUBLIC LICENSE"))
        latestDialog().dismiss()
        click(a, "备份到文件")
        assertTrue(texts(latestDialog().window!!.decorView).contains("同时备份 API Key"))
    }

    @Test fun chatDialogsOpenWithHistory() {
        val card = CardStore.active(app).id
        ChatStore.save(app, card, listOf(Msg("user", "你好"), Msg("assistant", "【开心】你好呀", note = "她记下了：{{user}}喜欢猫")))
        Memories.add(app, card, "{{user}}喜欢猫")
        val a = open(ChatActivity::class.java)
        click(a, "记忆")
        val mem = texts(latestDialog().window!!.decorView)
        assertTrue(mem.toString(), mem.any { it.contains("喜欢猫") })
        latestDialog().dismiss()
        click(a, "对话")
        assertNotNull(latestDialog())
        assertEquals(1, ChatStore.sessions(app, card).size)
    }

    @Test fun theRedrawnLooksSwitchBetweenOldAndNewDrawing() {
        val a = open(SkinsActivity::class.java)
        val shown = texts(a.window.decorView)
        for (name in listOf("Claude", "Claudette", "Claurie")) assertTrue(name, shown.any { it.startsWith(name) })
        assertFalse(shown.toString(), shown.any { it.contains("Clau娘") })
        assertEquals(2, shown.count { it == "用旧版画风" })     // Claurie has only one drawing
        assertEquals("skins/claude", Skins.find(app, Skins.DEFAULT)!!.assetDir)
        click(a, "用旧版画风")                                  // the first one: Claude's
        assertEquals("pet", Skins.find(app, Skins.DEFAULT)!!.assetDir)
        assertEquals("skins/claudette", Skins.find(app, Skins.CLAUDETTE)!!.assetDir)
        assertEquals(2, texts(a.window.decorView).count { it == "用旧版画风" })
        click(a, "用旧版画风")
        assertEquals("skins/claude", Skins.find(app, Skins.DEFAULT)!!.assetDir)
    }
}
