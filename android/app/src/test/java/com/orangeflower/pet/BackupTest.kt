package com.orangeflower.pet

import android.app.Application
import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class BackupTest {
    private val app: Application get() = RuntimeEnvironment.getApplication()
    private fun prefs(name: String) = app.getSharedPreferences(name, Context.MODE_PRIVATE)

    /** A phone with a bit of everything on it. */
    private fun fillOldPhone() {
        prefs("pet").edit()
            .putString("skin", "abcd1234")
            .putFloat("size", 1.25f)
            .putBoolean("tts", false)
            .putInt("voice_route", 1)
            .putLong("auto_melo_at", 111L)
            .putStringSet("tags", setOf("a", "b"))
            .commit()
        prefs("chat").edit()
            .putString("provider", "deepseek")
            .putString("user", "小明")
            .putString("key_deepseek", "sk-old")
            .commit()
        val msgs = JSONArray().put(JSONObject().put("role", "user").put("content", "你好"))
            .put(JSONObject().put("role", "assistant").put("content", "嗯，你好"))
        prefs("history").edit()
            .putString("idx:clau", JSONObject().put("cur", "s1").put("list", JSONArray().put(JSONObject().put("id", "s1"))).toString())
            .putString("msg:clau:s1", msgs.toString())
            .commit()
        prefs("cards").edit().putString("list", JSONArray().put(JSONObject().put("id", "c1")).toString()).commit()
        Memories.add(app, "clau", "{{user}}不吃香菜")
        prefs("updates").edit().putString("ignored", "9.9.9").commit()
        File(app.filesDir, "chat_images").mkdirs()
        File(app.filesDir, "chat_images/p1.jpg").writeBytes(ByteArray(300) { it.toByte() })
        val skin = File(app.filesDir, "skins/abcd1234").apply { mkdirs() }
        File(skin, "manifest.json").writeText("{}")
        File(skin, "skin.json").writeText("""{"name":"旧形象"}""")
        File(skin, "idle_0.png").writeBytes(ByteArray(50))
    }

    /** What a freshly installed phone looks like after the user filled in a key. */
    private fun wipeToNewPhone() {
        for (n in listOf("pet", "chat", "history", "cards", "memory", "updates")) prefs(n).edit().clear().commit()
        File(app.filesDir, "chat_images").deleteRecursively()
        File(app.filesDir, "skins").deleteRecursively()
        prefs("chat").edit().putString("key_deepseek", "sk-new").putString("provider", "opencode").commit()
        prefs("pet").edit().putLong("auto_melo_at", 222L).putFloat("size", 0.8f).commit()
    }

    private fun manifestOf(zip: ByteArray): String {
        java.util.zip.ZipInputStream(ByteArrayInputStream(zip)).use { z ->
            while (true) {
                val e = z.nextEntry ?: break
                if (e.name == "backup.json") return z.readBytes().toString(Charsets.UTF_8)
            }
        }
        fail("no backup.json")
        return ""
    }

    private fun export(withKeys: Boolean): ByteArray {
        val out = ByteArrayOutputStream()
        Backup.export(app, out, withKeys, "1.6.0")
        return out.toByteArray()
    }

    @Test fun backupComesBackOnANewPhone() {
        fillOldPhone()
        val bytes = export(withKeys = false)
        wipeToNewPhone()

        val s = Backup.stage(app, ByteArrayInputStream(bytes))
        assertEquals(1, s.chats)
        assertEquals(2, s.messages)
        assertEquals(1, s.cards)
        assertEquals(1, s.memories)
        assertEquals(1, s.looks)
        assertEquals(1, s.pictures)
        assertFalse(s.keys)
        assertEquals("1.6.0", s.version)
        assertTrue(s.describe(), s.describe().contains("1 段对话（2 条消息）"))
        // nothing changed yet
        assertEquals("opencode", prefs("chat").getString("provider", null))

        Backup.applyStaged(app)
        assertEquals("abcd1234", prefs("pet").getString("skin", null))
        assertEquals(1.25f, prefs("pet").getFloat("size", 0f))
        assertFalse(prefs("pet").getBoolean("tts", true))
        assertEquals(1, prefs("pet").getInt("voice_route", 0))
        assertEquals(setOf("a", "b"), prefs("pet").getStringSet("tags", null))
        assertEquals("deepseek", prefs("chat").getString("provider", null))
        assertEquals("小明", prefs("chat").getString("user", null))
        // the backup had no key: the one typed on this phone stays
        assertEquals("sk-new", prefs("chat").getString("key_deepseek", null))
        // retry timers belong to this phone
        assertEquals(222L, prefs("pet").getLong("auto_melo_at", 0L))
        // "updates" is about this phone only
        assertNull(prefs("updates").getString("ignored", null))
        assertEquals(2, ChatStore.load(app, "clau", "s1").size)
        assertEquals(listOf("{{user}}不吃香菜"), Memories.list(app, "clau").map { it.text })
        assertEquals(300L, File(app.filesDir, "chat_images/p1.jpg").length())
        assertEquals("abcd1234", Skins.active(app).id)
        assertEquals("旧形象", Skins.active(app).name)
        assertFalse(File(app.filesDir, ".restore").exists())
    }

    @Test fun keysOnlyTravelWhenAskedFor() {
        fillOldPhone()
        val without = export(withKeys = false)
        val with = export(withKeys = true)
        assertFalse(manifestOf(without).contains("sk-old"))
        assertTrue(manifestOf(with).contains("sk-old"))

        wipeToNewPhone()
        assertTrue(Backup.stage(app, ByteArrayInputStream(with)).keys)
        Backup.applyStaged(app)
        assertEquals("sk-old", prefs("chat").getString("key_deepseek", null))
    }

    @Test fun restoringAddsLooksInsteadOfWipingThem() {
        fillOldPhone()
        val bytes = export(withKeys = false)
        val mine = File(app.filesDir, "skins/new00000").apply { mkdirs() }
        File(mine, "manifest.json").writeText("{}")
        Backup.stage(app, ByteArrayInputStream(bytes))
        Backup.applyStaged(app)
        assertTrue(File(mine, "manifest.json").exists())
        assertTrue(File(app.filesDir, "skins/abcd1234/idle_0.png").exists())
    }

    @Test fun cancellingLeavesNothingBehind() {
        fillOldPhone()
        val bytes = export(withKeys = false)
        Backup.stage(app, ByteArrayInputStream(bytes))
        assertTrue(File(app.filesDir, ".restore").exists())
        Backup.discard(app)
        assertFalse(File(app.filesDir, ".restore").exists())
        try {
            Backup.applyStaged(app)
            fail("nothing should be staged")
        } catch (e: Backup.Problem) {
        }
    }

    private fun zip(vararg entries: Pair<String, ByteArray>): ByteArray {
        val out = ByteArrayOutputStream()
        ZipOutputStream(out).use { z ->
            for ((name, data) in entries) {
                z.putNextEntry(ZipEntry(name))
                z.write(data)
                z.closeEntry()
            }
        }
        return out.toByteArray()
    }

    private fun manifest(format: Int = Backup.FORMAT, app: String = Backup.APP) =
        JSONObject().put("app", app).put("format", format).put("prefs", JSONObject()).toString().toByteArray()

    private fun problem(bytes: ByteArray): String {
        try {
            Backup.stage(app, ByteArrayInputStream(bytes))
        } catch (e: Backup.Problem) {
            assertFalse(File(app.filesDir, ".restore").exists())
            return e.message ?: ""
        }
        fail("should have been refused")
        return ""
    }

    @Test fun otherFilesAreRefused() {
        assertTrue(problem(zip("photo.jpg" to ByteArray(10))).contains("不是 Clau娘 的备份"))
        assertTrue(problem("just some text".toByteArray()).contains("不是 Clau娘 的备份"))
        assertTrue(problem(zip("backup.json" to "{not json".toByteArray())).contains("坏了"))
        assertTrue(problem(zip("backup.json" to manifest(app = "Other"))).contains("不是 Clau娘 的备份"))
        assertTrue(problem(zip("backup.json" to manifest(format = Backup.FORMAT + 1))).contains("更新的版本"))
    }

    @Test fun namesThatPointOutsideAreIgnored() {
        val s = Backup.stage(app, ByteArrayInputStream(zip(
            "backup.json" to manifest(),
            "../evil.txt" to "x".toByteArray(),
            "files/skins/../../../evil2.txt" to "x".toByteArray(),
            "files/voices/model.onnx" to "x".toByteArray(),
            "files/shared_prefs/x.xml" to "x".toByteArray(),
            "files/chat_images/ok.jpg" to "x".toByteArray(),
        )))
        assertEquals(1, s.pictures)
        Backup.applyStaged(app)
        assertTrue(File(app.filesDir, "chat_images/ok.jpg").exists())
        val all = app.filesDir.parentFile!!.walkTopDown().map { it.name }.toList()
        assertFalse(all.contains("evil.txt"))
        assertFalse(all.contains("evil2.txt"))
        assertFalse(File(app.filesDir, "voices/model.onnx").exists())
        assertFalse(File(app.filesDir, "shared_prefs/x.xml").exists())
    }
}
