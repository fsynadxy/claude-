package com.orangeflower.pet

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

/** Something a character remembers about the user. */
data class Memory(val text: String, val at: Long)

/**
 * Long-term memory, one list per character card. The model adds to it by ending a reply with a line
 * "【记住】…" (or drops something with "【忘掉】…"); those lines are taken out of the reply, and the list
 * goes into the system prompt, so she keeps knowing things after they leave the last few messages.
 * Stored only on the phone (and sent to the model with each request, like the chat itself).
 */
object Memories {
    const val MAX = 40
    const val MAX_CHARS = 100

    private fun prefs(c: Context) = c.getSharedPreferences("memory", Context.MODE_PRIVATE)

    fun enabled(c: Context) = prefs(c).getBoolean("on", true)
    fun setEnabled(c: Context, on: Boolean) = prefs(c).edit().putBoolean("on", on).apply()

    fun list(c: Context, cardId: String): List<Memory> = try {
        val arr = JSONArray(prefs(c).getString("card:$cardId", "[]"))
        List(arr.length()) { i -> arr.getJSONObject(i).let { Memory(it.getString("t"), it.optLong("at")) } }
    } catch (e: Exception) {
        emptyList()
    }

    private fun write(c: Context, cardId: String, list: List<Memory>) {
        val arr = JSONArray()
        list.forEach { arr.put(JSONObject().put("t", it.text).put("at", it.at)) }
        prefs(c).edit().putString("card:$cardId", arr.toString()).apply()
    }

    /** Adds [text], replacing an entry it says more than. Returns the stored text, or null if nothing new was learned. */
    fun add(c: Context, cardId: String, text: String, now: Long = System.currentTimeMillis()): String? {
        val t = tidy(text)
        if (t.isEmpty()) return null
        val key = norm(t)
        if (key.isEmpty()) return null
        val list = list(c, cardId).toMutableList()
        if (list.any { norm(it.text).contains(key) }) return null   // already known (the same, or in more detail)
        list.removeAll { key.contains(norm(it.text)) }   // the new one says more than an old one
        list += Memory(t, now)
        write(c, cardId, list.takeLast(MAX))
        return t
    }

    /** Removes what matches [what]; returns the removed texts. */
    fun forget(c: Context, cardId: String, what: String): List<String> {
        val key = norm(what)
        if (key.length < 2) return emptyList()
        val list = list(c, cardId)
        val (gone, kept) = list.partition { m -> norm(m.text).let { it.contains(key) || key.contains(it) } }
        if (gone.isNotEmpty()) write(c, cardId, kept)
        return gone.map { it.text }
    }

    /**
     * Rewrites the entry at [index] (keeping when it was noted). An empty [text] removes it; text that
     * another entry already says just drops this one. Returns false if nothing changed.
     */
    fun update(c: Context, cardId: String, index: Int, text: String): Boolean {
        val list = list(c, cardId).toMutableList()
        if (index !in list.indices) return false
        val t = tidy(text)
        val key = norm(t)
        if (key.isEmpty()) {
            list.removeAt(index)
        } else {
            if (t == list[index].text) return false
            val others = list.filterIndexed { i, _ -> i != index }
            if (others.any { norm(it.text).contains(key) }) list.removeAt(index)
            else list[index] = list[index].copy(text = t)
        }
        write(c, cardId, list)
        return true
    }

    /**
     * What the user typed about themselves, as stored: "我…" and the name the list shows for them
     * ([shownName], "你" when none is set) become {{user}}, so the memory still fits if they change
     * what she calls them, and "你" never ends up meaning her.
     */
    fun fromUser(text: String, shownName: String): String {
        var t = text.trim()
        if (t.startsWith("我") && !t.startsWith("我们")) t = "{{user}}" + t.drop(1)
        if (shownName.isNotBlank()) t = t.replace(shownName, "{{user}}")
        return t
    }

    fun removeAt(c: Context, cardId: String, index: Int) {
        val list = list(c, cardId).toMutableList()
        if (index in list.indices) {
            list.removeAt(index)
            write(c, cardId, list)
        }
    }

    fun clear(c: Context, cardId: String) = prefs(c).edit().remove("card:$cardId").apply()

    // ------------------------------------------------------------------ talking to the model

    /** The part of the system prompt about memory ("" when switched off). */
    fun prompt(c: Context, cardId: String, now: Long = System.currentTimeMillis()): String {
        if (!enabled(c)) return ""
        val list = list(c, cardId)
        val known = if (list.isEmpty()) "你还没有记下任何关于{{user}}的事。"
            else "你记得的关于{{user}}的事（你以前记下的，或{{user}}让你记住的；括号里是记下的日期）：\n" +
                list.joinToString("\n") { "- " + it.text + if (it.at > 0) "（${TimeWords.date(it.at, now)}）" else "" }
        return "【记忆】$known\n" +
            "这些事自然地用上就好，不用每次都提。" +
            "如果{{user}}说了关于自己的、以后值得记住的事（比如生日、喜好、忌口、身边的人、重要的安排），或者明确让你记住什么，" +
            "就在回复的最后另起一行，写【记住】再加一句简短的陈述，例如：【记住】{{user}}不吃香菜。" +
            "说到时间的，把“明天”“下周三”这类说法换成具体日期再记。" +
            "一次最多写一条；琐碎的事、上面已经记得的事不要写。{{user}}让你忘掉某件事时，另起一行写【忘掉】再加那件事。" +
            "这一行不会显示给{{user}}看。"
    }

    /** A reply with its memory lines taken out. */
    class Extracted(val text: String, val remember: List<String>, val forget: List<String>)

    /** 【记住】… to the end of the line. */
    private val closed = Regex("[【\\[]\\s*(记住|忘掉|忘记)\\s*[】\\]][ \\t]*[:：]?[ \\t]*([^\\n]*)")
    /** 【记住：…】 as one bracket. */
    private val inline = Regex("[【\\[]\\s*(记住|忘掉|忘记)\\s*[:：][ \\t]*([^】\\]\\n]*)[】\\]]?")

    /** Takes the 【记住】/【忘掉】 lines out of [text]. */
    fun extract(text: String): Extracted {
        val remember = mutableListOf<String>()
        val forget = mutableListOf<String>()
        fun take(m: MatchResult): String {
            val body = m.groupValues[2].trim()
            if (body.isNotEmpty()) (if (m.groupValues[1] == "记住") remember else forget) += body
            return ""
        }
        val rest = inline.replace(closed.replace(text, ::take), ::take)
        val cleaned = rest.lines().joinToString("\n") { it.trimEnd() }.replace(Regex("\n{3,}"), "\n\n").trim()
        return Extracted(cleaned, remember, forget)
    }

    /** Applies what the model asked for; returns lines to show under the reply ("她记下了：…"). */
    fun apply(c: Context, cardId: String, ex: Extracted): List<String> {
        if (!enabled(c)) return emptyList()
        val notes = mutableListOf<String>()
        ex.forget.forEach { what -> if (forget(c, cardId, what).isNotEmpty()) notes += "她忘掉了：${tidy(what)}" }
        ex.remember.take(2).forEach { what -> add(c, cardId, what)?.let { notes += "她记下了：$it" } }
        return notes
    }

    private fun tidy(s: String) = s.trim().trim('“', '”', '"', '「', '」', '：', ':', ' ')
        .replace(Regex("\\s+"), " ").take(MAX_CHARS).trim()

    /** For comparing: no spaces or punctuation, lower case. */
    private fun norm(s: String) = s.lowercase().replace(Regex("[\\s\\p{P}\\p{S}]"), "")
}
