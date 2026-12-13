package com.orangeflower.pet

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.zip.ZipEntry
import java.util.zip.ZipInputStream
import java.util.zip.ZipOutputStream

/**
 * Backup and restore through one .zip file: settings, character cards, conversations, memories,
 * imported looks and pictures sent in the chat. Voice packs are left out (too big; they can be
 * downloaded or imported again). API keys only go in when asked for.
 */
object Backup {
    const val APP = "ClauNiang"
    const val FORMAT = 1
    /** Preference files that belong in a backup ("updates" is about this phone only). */
    private val PREFS = listOf("pet", "chat", "history", "cards", "memory", "reminders")
    /** Folders below files/ that go along; restoring adds to them rather than wiping them. */
    private val DIRS = listOf("chat_images", "skins")
    private const val MAX_FILES = 20_000
    private const val MAX_BYTES = 2L shl 30

    class Problem(message: String) : IOException(message)

    /** What a backup holds, for the confirmation before restoring. */
    class Summary(
        val created: Long, val version: String, val cards: Int, val chats: Int, val messages: Int,
        val memories: Int, val looks: Int, val pictures: Int, val keys: Boolean, val voices: List<String>,
    ) {
        fun describe(): String = buildString {
            append("$chats 段对话（$messages 条消息）")
            if (cards > 0) append("、$cards 张自己的角色卡")
            if (memories > 0) append("、$memories 条记忆")
            if (looks > 0) append("、$looks 个自己的形象")
            if (pictures > 0) append("、$pictures 张聊天图片")
            append("，以及各项设置")
            append(if (keys) "（含 API Key）" else "（不含 API Key）")
        }
    }

    fun fileName(now: Long = System.currentTimeMillis()) =
        "Clau娘备份-" + SimpleDateFormat("yyyyMMdd-HHmm", Locale.US).format(Date(now)) + ".zip"

    private fun isKey(name: String, key: String) = name == "chat" && (key == "key" || key.startsWith("key_"))

    /** State that only makes sense on the phone it was made on (download retries and the like). */
    private val LOCAL = setOf("pet/auto_melo_at", "pet/pair_voice_pending")
    private fun isLocal(name: String, key: String) = "$name/$key" in LOCAL

    // ------------------------------------------------------------------ export

    fun export(c: Context, out: OutputStream, withKeys: Boolean, version: String): Summary {
        val prefs = JSONObject()
        for (name in PREFS) {
            val values = JSONObject()
            for ((k, v) in c.getSharedPreferences(name, Context.MODE_PRIVATE).all) {
                if (isLocal(name, k) || (!withKeys && isKey(name, k))) continue
                typed(v)?.let { values.put(k, it) }
            }
            prefs.put(name, values)
        }
        val manifest = JSONObject()
            .put("app", APP)
            .put("format", FORMAT)
            .put("version", version)
            .put("created", System.currentTimeMillis())
            .put("keys", withKeys)
            .put("voices", JSONArray(CustomVoices.list(c).map { it.name }))
            .put("prefs", prefs)
        ZipOutputStream(out.buffered(1 shl 16)).use { zip ->
            zip.putNextEntry(ZipEntry("backup.json"))
            zip.write(manifest.toString().toByteArray(Charsets.UTF_8))
            zip.closeEntry()
            for (dir in DIRS) {
                val root = File(c.filesDir, dir)
                root.walkTopDown().filter { it.isFile }.forEach { f ->
                    zip.putNextEntry(ZipEntry("files/$dir/" + f.relativeTo(root).invariantSeparatorsPath))
                    f.inputStream().use { it.copyTo(zip, 1 shl 16) }
                    zip.closeEntry()
                }
            }
        }
        return summarize(manifest, c.filesDir)
    }

    private fun typed(v: Any?): JSONObject? = when (v) {
        is String -> JSONObject().put("t", "s").put("v", v)
        is Boolean -> JSONObject().put("t", "b").put("v", v)
        is Int -> JSONObject().put("t", "i").put("v", v)
        is Long -> JSONObject().put("t", "l").put("v", v)
        is Float -> JSONObject().put("t", "f").put("v", v.toDouble())
        is Set<*> -> JSONObject().put("t", "ss").put("v", JSONArray(v.filterIsInstance<String>()))
        else -> null
    }

    // ------------------------------------------------------------------ restore

    private fun staging(c: Context) = File(c.filesDir, ".restore")

    /** Reads a backup into a staging folder and says what is in it. Nothing on the phone changes yet. */
    fun stage(c: Context, input: InputStream): Summary {
        val dir = staging(c)
        dir.deleteRecursively()
        dir.mkdirs()
        try {
            var manifest: JSONObject? = null
            var files = 0
            var bytes = 0L
            ZipInputStream(input.buffered(1 shl 16)).use { zip ->
                while (true) {
                    val e = try { zip.nextEntry } catch (ex: IllegalArgumentException) { throw Problem("文件里有看不懂的文件名，可能不是 Clau娘 的备份") } ?: break
                    if (e.isDirectory) continue
                    val name = e.name.replace('\\', '/')
                    if (name == "backup.json") {
                        val text = zip.readBytes().toString(Charsets.UTF_8)
                        manifest = try { JSONObject(text) } catch (ex: Exception) { throw Problem("备份信息读不出来，文件可能坏了") }
                        continue
                    }
                    val parts = name.split('/')
                    if (parts.size < 3 || parts[0] != "files" || parts[1] !in DIRS || parts.any { it.isEmpty() || it == "." || it == ".." }) continue
                    if (++files > MAX_FILES) throw Problem("备份里的文件太多了")
                    val out = File(dir, name)
                    if (!out.canonicalPath.startsWith(dir.canonicalPath + File.separator)) continue
                    out.parentFile?.mkdirs()
                    FileOutputStream(out).use { o ->
                        val buf = ByteArray(1 shl 16)
                        while (true) {
                            val n = zip.read(buf)
                            if (n < 0) break
                            bytes += n
                            if (bytes > MAX_BYTES) throw Problem("备份解开后太大了")
                            o.write(buf, 0, n)
                        }
                    }
                }
            }
            val m = manifest ?: throw Problem("这不是 Clau娘 的备份文件（里面没有备份信息）")
            if (m.optString("app") != APP) throw Problem("这不是 Clau娘 的备份文件")
            if (m.optInt("format") > FORMAT) throw Problem("这个备份来自更新的版本，这个版本读不了")
            File(dir, "backup.json").writeText(m.toString())
            return summarize(m, File(dir, "files"))
        } catch (e: Exception) {
            dir.deleteRecursively()
            if (e is IOException && e !is Problem && e.message?.contains("ENOSPC") != true) {
                throw Problem("备份文件读不出来，可能不完整或者不是 zip 文件（${e.message ?: e.javaClass.simpleName}）")
            }
            throw e
        }
    }

    fun discard(c: Context) {
        staging(c).deleteRecursively()
    }

    /**
     * Puts the staged backup in place. Settings, cards, conversations and memories are replaced; keys the
     * backup doesn't carry stay as they are on this phone; looks and pictures are added to what is here.
     */
    // commit(), not apply(): everything must be on disk before the pet and this screen start again
    @android.annotation.SuppressLint("ApplySharedPref")
    fun applyStaged(c: Context) {
        val dir = staging(c)
        val manifest = try { JSONObject(File(dir, "backup.json").readText()) } catch (e: Exception) { throw Problem("没有准备好的备份，请重新选择文件") }
        val withKeys = manifest.optBoolean("keys")
        val prefs = manifest.optJSONObject("prefs") ?: JSONObject()
        // the alarms belong to the list being replaced
        Reminders.cancelAlarms(c)
        for (name in PREFS) {
            val values = prefs.optJSONObject(name) ?: continue
            val sp = c.getSharedPreferences(name, Context.MODE_PRIVATE)
            val keep = sp.all.filterKeys { isLocal(name, it) || (!withKeys && isKey(name, it)) }
            val e = sp.edit().clear()
            for (k in values.keys()) {
                val t = values.optJSONObject(k) ?: continue
                when (t.optString("t")) {
                    "s" -> e.putString(k, t.optString("v"))
                    "b" -> e.putBoolean(k, t.optBoolean("v"))
                    "i" -> e.putInt(k, t.optInt("v"))
                    "l" -> e.putLong(k, t.optLong("v"))
                    "f" -> e.putFloat(k, t.optDouble("v").toFloat())
                    "ss" -> e.putStringSet(k, t.optJSONArray("v")?.let { a -> (0 until a.length()).map { a.optString(it) }.toSet() } ?: emptySet())
                }
            }
            for ((k, v) in keep) when (v) {
                is String -> e.putString(k, v)
                is Long -> e.putLong(k, v)
                is Boolean -> e.putBoolean(k, v)
                is Int -> e.putInt(k, v)
                is Float -> e.putFloat(k, v)
            }
            e.commit()
        }
        for (d in DIRS) {
            val from = File(dir, "files/$d")
            if (!from.isDirectory) continue
            val to = File(c.filesDir, d)
            from.walkTopDown().filter { it.isFile }.forEach { f ->
                val target = File(to, f.relativeTo(from).path)
                target.parentFile?.mkdirs()
                if (!f.renameTo(target)) f.copyTo(target, overwrite = true)
            }
        }
        dir.deleteRecursively()
        Reminders.restore(c)
    }

    // ------------------------------------------------------------------ describing

    /** [files] is the folder that holds skins/ and chat_images/. */
    private fun summarize(m: JSONObject, files: File): Summary {
        val prefs = m.optJSONObject("prefs") ?: JSONObject()
        fun values(name: String) = prefs.optJSONObject(name) ?: JSONObject()
        fun str(name: String, key: String) = values(name).optJSONObject(key)?.optString("v")
        val cards = try { JSONArray(str("cards", "list") ?: "[]").length() } catch (e: Exception) { 0 }
        var chats = 0
        var messages = 0
        val history = values("history")
        for (k in history.keys()) {
            val v = history.optJSONObject(k)?.optString("v") ?: continue
            try {
                when {
                    k.startsWith("idx:") -> chats += JSONObject(v).optJSONArray("list")?.length() ?: 0
                    k.startsWith("msg:") -> messages += JSONArray(v).length()
                }
            } catch (e: Exception) {
            }
        }
        var memories = 0
        val memory = values("memory")
        for (k in memory.keys()) {
            if (!k.startsWith("card:")) continue
            memories += try { JSONArray(memory.optJSONObject(k)?.optString("v") ?: "[]").length() } catch (e: Exception) { 0 }
        }
        val looks = File(files, "skins").listFiles { f -> File(f, "manifest.json").exists() }?.size ?: 0
        val pictures = File(files, "chat_images").listFiles()?.count { it.isFile } ?: 0
        val voices = m.optJSONArray("voices")?.let { a -> List(a.length()) { a.optString(it) } } ?: emptyList()
        return Summary(m.optLong("created"), m.optString("version"), cards, chats, messages, memories, looks, pictures, m.optBoolean("keys"), voices)
    }
}
