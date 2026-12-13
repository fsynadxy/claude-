package com.orangeflower.pet

import android.content.Context
import android.os.Handler
import android.os.Looper
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

/** A model provider preset: request format, endpoint and suggested models. */
data class Provider(
    val id: String,
    val label: String,
    val format: String,
    val base: String,
    val models: List<String>,
    val keyHint: String,
)

/** API settings, kept in the app's private preferences on the phone. Each provider keeps its own key and model. */
object ChatConfig {
    const val FORMAT_ANTHROPIC = "anthropic"
    const val FORMAT_OPENAI = "openai"
    const val CUSTOM = "custom"

    val providers = listOf(
        Provider("opencode", "OpenCode", FORMAT_ANTHROPIC, "https://opencode.ai/inference/anthropic/v1",
            listOf("claude-sonnet-5-5", "claude-haiku-5-5", "claude-opus-5-5"), "Key 在 opencode.ai 的控制台创建"),
        Provider("anthropic", "Anthropic", FORMAT_ANTHROPIC, "https://api.anthropic.com/v1",
            listOf("claude-sonnet-5-5", "claude-haiku-5-5", "claude-opus-5-5"), "Key 在 console.anthropic.com 创建"),
        Provider("openai", "OpenAI", FORMAT_OPENAI, "https://api.openai.com/v1",
            listOf("gpt-5.4-mini", "gpt-5.5", "gpt-5.4-nano"), "Key 在 platform.openai.com 创建"),
        Provider("google", "Google Gemini", FORMAT_OPENAI, "https://generativelanguage.googleapis.com/v1beta/openai",
            listOf("gemini-3.8-flash", "gemini-3.5-flash-lite"), "Key 在 aistudio.google.com 创建"),
        Provider("deepseek", "DeepSeek", FORMAT_OPENAI, "https://api.deepseek.com",
            listOf("deepseek-chat", "deepseek-reasoner"), "Key 在 platform.deepseek.com 创建"),
        Provider(CUSTOM, "自定义", FORMAT_OPENAI, "", emptyList(), "填写任意兼容 OpenAI 或 Anthropic 格式的接口"),
    )

    private fun prefs(c: Context) = c.getSharedPreferences("chat", Context.MODE_PRIVATE)

    fun provider(c: Context): Provider {
        migrate(c)
        val id = prefs(c).getString("provider", "opencode")
        return providers.firstOrNull { it.id == id } ?: providers[0]
    }

    fun format(c: Context): String {
        val p = provider(c)
        return if (p.id == CUSTOM) prefs(c).getString("format_custom", FORMAT_OPENAI) ?: FORMAT_OPENAI else p.format
    }

    fun base(c: Context): String {
        val p = provider(c)
        return if (p.id == CUSTOM) customBase(c) else p.base
    }

    fun model(c: Context): String = modelFor(c, provider(c))
    fun key(c: Context): String = keyFor(c, provider(c).id)

    fun modelFor(c: Context, p: Provider) = cleanModel(prefs(c).getString("model_${p.id}", "") ?: "").ifBlank { p.models.firstOrNull() ?: "" }
    fun keyFor(c: Context, id: String) = cleanKey(prefs(c).getString("key_$id", "") ?: "")
    fun customBase(c: Context) = normalizeBase(prefs(c).getString("base_custom", "") ?: "")
    fun customFormat(c: Context) = prefs(c).getString("format_custom", FORMAT_OPENAI) ?: FORMAT_OPENAI
    fun setCustomBase(c: Context, base: String) = prefs(c).edit().putString("base_custom", normalizeBase(base)).apply()

    fun userName(c: Context) = (prefs(c).getString("user", "") ?: "").ifBlank { "你" }
    fun rawUserName(c: Context) = prefs(c).getString("user", "") ?: ""

    /** A custom endpoint may need no key (a model server on the home network, for example). */
    fun isReady(c: Context) = base(c).isNotBlank() && model(c).isNotBlank() &&
        (key(c).isNotBlank() || provider(c).id == CUSTOM)

    fun endpoint(c: Context) = Endpoint(format(c), base(c).trimEnd('/'), model(c), key(c), provider(c).id == CUSTOM)

    fun save(c: Context, providerId: String, model: String, key: String, user: String, customBase: String, customFormat: String) {
        val e = prefs(c).edit()
            .putString("provider", providerId)
            .putString("model_$providerId", cleanModel(model))
            .putString("key_$providerId", cleanKey(key))
            .putString("user", user.trim())
        if (providerId == CUSTOM) e.putString("base_custom", normalizeBase(customBase)).putString("format_custom", customFormat)
        e.apply()
    }

    private val invisible = Regex("[\\s\\u200B-\\u200D\\u2060\\uFEFF]")

    /**
     * Tidies a typed endpoint: full-width punctuation from Chinese keyboards, spaces, a missing
     * https://, and a pasted full request path (…/chat/completions or …/messages) all become a plain base URL.
     */
    internal fun normalizeBase(raw: String): String {
        var s = raw.trim()
            .replace('：', ':').replace('／', '/').replace('。', '.').replace('．', '.')
            .replace(invisible, "")
        if (s.isEmpty()) return ""
        if (!Regex("^[A-Za-z][A-Za-z0-9+.-]*://").containsMatchIn(s)) s = "https://$s"
        s = s.trimEnd('/')
        listOf("/chat/completions", "/messages", "/completions").firstOrNull { s.endsWith(it, ignoreCase = true) }
            ?.let { s = s.dropLast(it.length) }
        return s.trimEnd('/')
    }

    /** Keys copied from web pages or chat apps often carry spaces, zero-width characters or a "Bearer " prefix. */
    internal fun cleanKey(raw: String) = raw.trim().replace(Regex("^(?i)bearer\\s+"), "").replace(invisible, "")

    internal fun cleanModel(raw: String) = raw.replace(invisible, "")

    /** Settings saved by 1.0.3 (single format/base/model/key) become the matching provider entry. */
    private fun migrate(c: Context) {
        val p = prefs(c)
        if (p.contains("provider") || !p.contains("key")) return
        val base = p.getString("base", "") ?: ""
        val known = providers.firstOrNull { it.id != CUSTOM && it.base == base }
        val id = known?.id ?: CUSTOM
        val e = p.edit().putString("provider", id)
            .putString("key_$id", p.getString("key", ""))
            .putString("model_$id", p.getString("model", ""))
        if (known == null) e.putString("base_custom", base).putString("format_custom", p.getString("format", FORMAT_OPENAI))
        e.remove("key").remove("base").remove("model").remove("format").apply()
    }
}

/**
 * One chat message. [image] names a picture the user sent (in files/chat_images); [note] is a
 * remark the app shows under a reply, such as "the model could not see the picture". [at] is when
 * it was said (0 for messages kept before 1.6).
 */
data class Msg(val role: String, val content: String, val image: String? = null, val note: String? = null, val at: Long = 0)

/** User messages that come with a picture start with this. */
const val IMAGE_PREFIX = "【图片】"

/** Where requests go. */
data class Endpoint(val format: String, val base: String, val model: String, val key: String, val custom: Boolean)

/** A reply, plus what had to be worked around to get it. */
data class Reply(
    val text: String,
    /** The model turned the picture away, so the message went without it (and she was told so). */
    val imageDropped: Boolean = false,
    /** The custom endpoint only worked with /v1 added; this is the address that worked. */
    val fixedBase: String? = null,
    /** What she asked to remember or forget (taken out of [text]); see [Memories]. */
    val remember: List<String> = emptyList(),
    val forget: List<String> = emptyList(),
    /** Reminders she set or cancelled (taken out of [text]); see [Reminders]. */
    val reminders: Reminders.Extracted? = null,
    /** Lines like "她记下了：…" or "⏰ 12月14日 8:00 提醒你：…", once [ChatClient.ask] has applied them. */
    val memoryNotes: List<String> = emptyList(),
)

/** The server answered with an error status, or with something that is not JSON (a web page, say). */
class ApiError(val code: Int, val detail: String, val notJson: Boolean = false) : IllegalStateException("HTTP $code：$detail")

/** Expression tag the model puts at the start of a reply, e.g. 【开心】. */
object Emotion {
    private val tag = Regex("[【\\[](开心|害羞|生气|委屈|难过|惊讶|思考|平静)[】\\]]")

    /** Returns (emotion or null, text without tags). */
    fun parse(text: String): Pair<String?, String> = tag.find(text)?.groupValues?.get(1) to strip(text)

    fun strip(text: String) = tag.replace(text, "").trim()
}

/**
 * Stage directions such as （笑了笑）, (sighs) or *tilts head*. They are dimmed in the bubble and
 * skipped by the voice: the pet's animation already shows what she does.
 */
object ActionText {
    val pattern = Regex("（[^（）\\n]{0,40}）|\\([^()\\n]{0,40}\\)|\\*[^*\\n]{1,40}\\*")
    fun strip(text: String) = pattern.replace(text, "").replace(Regex("[ \\t]{2,}"), " ").trim()

    /** Greys out stage directions in [text] (for bubbles and the chat history). */
    fun dim(text: CharSequence, color: Int): CharSequence {
        val sb = android.text.SpannableStringBuilder(text)
        for (m in pattern.findAll(text)) {
            sb.setSpan(android.text.style.ForegroundColorSpan(color), m.range.first, m.range.last + 1, 0)
            sb.setSpan(android.text.style.RelativeSizeSpan(0.85f), m.range.first, m.range.last + 1, 0)
        }
        return sb
    }
}

/** User-side messages that describe what was done to the pet rather than said. */
const val ACTION_PREFIX = "【互动】"


/** One conversation's entry in the list (messages are stored separately). */
data class Session(val id: String, val title: String, val updated: Long, val named: Boolean = false) {
    fun shownTitle() = title.ifBlank { "新对话" }
}

/**
 * Chat history, kept as several conversations per character card. One of them is "current":
 * the pet, the bubble input and the chat panel all talk in it. Starting a new topic keeps the
 * old conversations. The single history of 1.2 and earlier becomes the card's first conversation.
 */
object ChatStore {
    private const val KEEP = 200
    private fun prefs(c: Context) = c.getSharedPreferences("history", Context.MODE_PRIVATE)
    private fun idxKey(cardId: String) = "idx:$cardId"
    private fun msgKey(cardId: String, sid: String) = "msg:$cardId:$sid"

    private class Index(var current: String, val list: MutableList<Session>)

    /** Title made from the first thing the user typed (actions and screen looks don't count). */
    fun autoTitle(list: List<Msg>): String {
        val first = list.firstOrNull { it.role == "user" && !it.content.startsWith(ACTION_PREFIX) && !it.content.startsWith("【识图】") }
            ?: return ""
        val text = first.content.removePrefix(IMAGE_PREFIX).trim()
        if (text.isEmpty()) return "图片"
        val line = text.lineSequence().first().trim()
        return if (line.length > 16) line.take(16) + "…" else line
    }

    fun newId(): String = java.lang.Long.toString(System.currentTimeMillis(), 36) + (100..999).random()

    private fun readIndex(raw: String): Index? = try {
        val o = JSONObject(raw)
        val arr = o.getJSONArray("list")
        val list = MutableList(arr.length()) { i ->
            val s = arr.getJSONObject(i)
            Session(s.getString("id"), s.optString("title"), s.optLong("updated"), s.optBoolean("named"))
        }
        if (list.isEmpty()) null else Index(o.optString("cur", list[0].id), list)
    } catch (e: Exception) {
        null
    }

    private fun writeIndex(c: Context, cardId: String, idx: Index) {
        val arr = JSONArray()
        idx.list.forEach {
            arr.put(JSONObject().put("id", it.id).put("title", it.title).put("updated", it.updated).put("named", it.named))
        }
        prefs(c).edit().putString(idxKey(cardId), JSONObject().put("cur", idx.current).put("list", arr).toString()).apply()
    }

    private fun index(c: Context, cardId: String): Index {
        val p = prefs(c)
        p.getString(idxKey(cardId), null)?.let { readIndex(it) }?.let { idx ->
            if (idx.list.none { it.id == idx.current }) idx.current = idx.list.maxBy { it.updated }.id
            return idx
        }
        // first use: a fresh conversation, holding the old single history if there is one
        val sid = newId()
        val legacy = p.getString(cardId, null)
        val msgs = legacy?.let { parse(it) } ?: emptyList()
        val idx = Index(sid, mutableListOf(Session(sid, autoTitle(msgs), System.currentTimeMillis())))
        val e = p.edit()
        if (legacy != null) e.putString(msgKey(cardId, sid), legacy).remove(cardId)
        e.apply()
        writeIndex(c, cardId, idx)
        return idx
    }

    private fun parse(raw: String): MutableList<Msg> = try {
        val arr = JSONArray(raw)
        MutableList(arr.length()) { i ->
            val o = arr.getJSONObject(i)
            Msg(o.getString("role"), o.getString("content"),
                o.optString("image").ifBlank { null }, o.optString("note").ifBlank { null }, o.optLong("at", 0L))
        }
    } catch (e: Exception) {
        mutableListOf()
    }

    /** Conversations of [cardId], most recently used first. */
    fun sessions(c: Context, cardId: String): List<Session> = index(c, cardId).list.sortedByDescending { it.updated }

    fun currentId(c: Context, cardId: String): String = index(c, cardId).current

    fun current(c: Context, cardId: String): Session = index(c, cardId).let { idx -> idx.list.first { it.id == idx.current } }

    fun exists(c: Context, cardId: String, sid: String) = index(c, cardId).list.any { it.id == sid }

    fun load(c: Context, cardId: String, sid: String = currentId(c, cardId)): MutableList<Msg> =
        prefs(c).getString(msgKey(cardId, sid), null)?.let { parse(it) } ?: mutableListOf()

    /** Saves a conversation; does nothing if it was deleted meanwhile (e.g. while a reply was on its way). */
    fun save(c: Context, cardId: String, list: List<Msg>, sid: String = currentId(c, cardId)) {
        val idx = index(c, cardId)
        val i = idx.list.indexOfFirst { it.id == sid }
        if (i < 0) return
        val arr = JSONArray()
        list.takeLast(KEEP).forEach { m ->
            val o = JSONObject().put("role", m.role).put("content", m.content)
            m.image?.let { o.put("image", it) }
            m.note?.let { o.put("note", it) }
            if (m.at > 0) o.put("at", m.at)
            arr.put(o)
        }
        prefs(c).edit().putString(msgKey(cardId, sid), arr.toString()).apply()
        val s = idx.list[i]
        idx.list[i] = s.copy(title = if (s.named) s.title else autoTitle(list), updated = System.currentTimeMillis())
        writeIndex(c, cardId, idx)
    }

    /** Starts a new topic and makes it current. An empty current conversation is reused instead. */
    fun startNew(c: Context, cardId: String): String {
        val idx = index(c, cardId)
        if (load(c, cardId, idx.current).isEmpty()) return idx.current
        val sid = newId()
        idx.list.add(Session(sid, "", System.currentTimeMillis()))
        idx.current = sid
        writeIndex(c, cardId, idx)
        return sid
    }

    fun select(c: Context, cardId: String, sid: String) {
        val idx = index(c, cardId)
        if (idx.list.none { it.id == sid }) return
        idx.current = sid
        writeIndex(c, cardId, idx)
    }

    fun rename(c: Context, cardId: String, sid: String, title: String) {
        val idx = index(c, cardId)
        val i = idx.list.indexOfFirst { it.id == sid }
        if (i < 0) return
        val t = title.trim()
        idx.list[i] = if (t.isEmpty()) idx.list[i].copy(title = autoTitle(load(c, cardId, sid)), named = false)
        else idx.list[i].copy(title = t.take(30), named = true)
        writeIndex(c, cardId, idx)
    }

    /** Deletes a conversation. If it was the current one, the most recent other becomes current (or a new empty one). */
    fun delete(c: Context, cardId: String, sid: String) {
        val idx = index(c, cardId)
        if (!idx.list.removeAll { it.id == sid }) return
        val pictures = load(c, cardId, sid).mapNotNull { it.image }
        prefs(c).edit().remove(msgKey(cardId, sid)).apply()
        ChatImages.delete(c, pictures)
        if (idx.list.isEmpty()) {
            val fresh = newId()
            idx.list.add(Session(fresh, "", System.currentTimeMillis()))
        }
        if (idx.current == sid) idx.current = idx.list.maxBy { it.updated }.id
        writeIndex(c, cardId, idx)
    }

    /** Count of things the user said in a conversation (for the list). */
    fun userCount(c: Context, cardId: String, sid: String) = load(c, cardId, sid).count { it.role == "user" }

    /** Removes every conversation of a deleted card. */
    fun deleteCard(c: Context, cardId: String) {
        val p = prefs(c)
        val e = p.edit()
        val keys = p.all.keys.filter { it == cardId || it == idxKey(cardId) || it.startsWith("msg:$cardId:") }
        val pictures = keys.filter { it.startsWith("msg:") }.flatMap { k -> (p.getString(k, null)?.let { parse(it) } ?: emptyList()).mapNotNull { it.image } }
        keys.forEach { e.remove(it) }
        e.apply()
        ChatImages.delete(c, pictures)
    }

    /** A conversation as plain text, to share or keep. Expression tags are left out; pictures show as [图片]. */
    fun transcript(
        c: Context, cardId: String, sid: String, charName: String, userName: String, title: String,
        now: Long = System.currentTimeMillis(),
    ): String = buildString {
        fun names(t: String) = t.replace("{{user}}", userName).replace("{{char}}", charName)
        append("$charName · $title\n")
        append("导出于 " + TimeWords.full(now) + "\n")
        var prevAt = 0L
        for (m in load(c, cardId, sid)) {
            val who = when (m.role) {
                "user" -> userName
                "assistant" -> charName
                else -> continue
            }
            if (m.at > 0 && (prevAt == 0L || m.at - prevAt > 30 * 60_000L)) append("\n—— ${TimeWords.full(m.at)} ——\n")
            if (m.at > 0) prevAt = m.at
            val text = names(if (m.role == "assistant") Emotion.strip(m.content) else m.content).trim()
            append("\n$who：")
            if (m.image != null) append(if (text.isEmpty()) "[图片]" else "[图片] ")
            append(text)
            append("\n")
            m.note?.lines()?.filter { it.isNotBlank() }?.forEach { append("（${names(it.trim())}）\n") }
        }
    }

    /** Every picture still referred to by some conversation (the rest can be cleaned up). */
    fun referencedImages(c: Context): Set<String> =
        prefs(c).all.filter { it.key.startsWith("msg:") }.values.filterIsInstance<String>()
            .flatMap { raw -> parse(raw).mapNotNull { it.image } }.toSet()
}

/** Talks to an Anthropic Messages or OpenAI Chat Completions compatible endpoint. */
object ChatClient {
    private val pool = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())

    /** "base|model" pairs that turned pictures away in this run, so later pictures skip the failing try. */
    private val noVision: MutableSet<String> = java.util.Collections.synchronizedSet(HashSet())

    const val NOTE_NO_VISION = "当前模型不支持识图，图片没有发给她"
    private const val DROPPED = "（系统提示：这张图片没能发给你，因为当前模型不支持识图，你没有看到图片内容。）"

    private const val PET_NOTE =
        "【桌宠说明】你现在住在{{user}}的手机屏幕上，是一个Q版桌宠。你的回复会先显示在头顶的小气泡里，" +
            "完整内容显示在聊天窗口。平时用一到三句自然口语回答；除非对方要求，不要长篇大论；" +
            "不要使用 Markdown、标题或列表符号。" +
            "\n只写你说出口的话：不要写动作、神态或心理描写，也不要用括号或星号描述动作，你的动作和表情会由桌宠动画表现。" +
            "\n每次回复的最开头，用一个标签标出你此刻的表情，只能从【开心】【害羞】【生气】【委屈】【惊讶】【思考】【平静】里选一个，" +
            "例如：【开心】嘿嘿，谢谢。标签只在开头出现一次。" +
            "\n当{{user}}的消息以【互动】开头时，表示{{user}}在屏幕上对你做了这个动作，而不是在说话。" +
            "用一两句简短、符合你性格的反应回应，不要复述动作本身。" +
            "\n当{{user}}的消息以【识图】开头时，附带的图片是{{user}}手机当前屏幕的截图（截图里没有你自己）。" +
            "像陪在旁边的朋友一样，简短说说你看到了什么、{{user}}可能在做什么，有用的话顺便给一点建议；看不清或不确定就直说。" +
            "\n当{{user}}的消息以【图片】开头时，表示{{user}}给你发了一张图片，后面是{{user}}说的话（也可能没有）。看清图片再回应。" +
            "如果这条消息里其实没有附带图片，或者你看不到图片的内容，就照实说你没看到，不要猜测或编造图片里有什么。"

    /** [lastAt]: when the message before the newest one was said (0 if not known). */
    fun systemPrompt(c: Context, card: Card, now: Long = System.currentTimeMillis(), lastAt: Long = 0L): String {
        val user = ChatConfig.userName(c)
        val memory = Memories.prompt(c, card.id, now)
        return (card.persona.trim() + "\n\n" + PET_NOTE + "\n\n" + TimeWords.promptNote(now, lastAt) +
            (if (memory.isEmpty()) "" else "\n\n" + memory) + "\n\n" + Reminders.prompt(c, now))
            .replace("{{char}}", card.name)
            .replace("{{user}}", user)
    }

    /**
     * Adds [userText] (with the stored picture [imageFile], if any) to the card's current conversation,
     * asks the model and stores the reply in that same conversation, even if another one is opened
     * meanwhile. [image] is an extra base64 JPEG that is sent but not kept (a screenshot). Returns the conversation's id.
     */
    fun ask(
        c: Context, card: Card, userText: String, image: String? = null, imageFile: String? = null,
        done: (Result<Reply>) -> Unit,
    ): String {
        val app = c.applicationContext
        val sid = ChatStore.currentId(app, card.id)
        val history = ChatStore.load(app, card.id, sid)
        history.add(Msg("user", userText, image = imageFile, at = System.currentTimeMillis()))
        ChatStore.save(app, card.id, history, sid)
        send(app, card, history, image) { result -> done(result.map { keep(app, card, sid, it, replacing = null) }) }
        return sid
    }

    /** Applies what she asked to remember and stores her reply (in place of [replacing], if that is still the last one). */
    private fun keep(app: Context, card: Card, sid: String, reply: Reply, replacing: Msg?): Reply {
        val notes = Memories.apply(app, card.id, Memories.Extracted(reply.text, reply.remember, reply.forget)) +
            (reply.reminders?.let { Reminders.apply(app, card.name, it) } ?: emptyList())
        val h = ChatStore.load(app, card.id, sid)
        if (replacing != null && h.lastOrNull() == replacing) h.removeAt(h.lastIndex)
        val note = (listOfNotNull(if (reply.imageDropped) NOTE_NO_VISION else null) + notes).joinToString("\n").ifEmpty { null }
        h.add(Msg("assistant", reply.text, note = note, at = System.currentTimeMillis()))
        ChatStore.save(app, card.id, h, sid)
        return reply.copy(memoryNotes = notes)
    }

    /** Whether a message the user sent can be sent again as it is (a screenshot is not kept, a poke is not worth repeating). */
    fun canRetry(m: Msg) = m.role == "user" && !m.content.startsWith(ACTION_PREFIX) && !m.content.startsWith("【识图】")

    /**
     * Asks again in the current conversation without adding a message: for the user's last message
     * that got no reply, or with [replace] for a new answer instead of her last reply (which stays
     * if this fails). Returns the conversation's id, or null when there is nothing to ask again.
     */
    fun again(c: Context, card: Card, replace: Boolean, done: (Result<Reply>) -> Unit): String? {
        val app = c.applicationContext
        val sid = ChatStore.currentId(app, card.id)
        val history = ChatStore.load(app, card.id, sid)
        val old = if (replace) history.lastOrNull()?.takeIf { it.role == "assistant" } ?: return null else null
        val ask = if (old != null) history.dropLast(1) else history
        if (ask.isEmpty() || !canRetry(ask.last())) return null
        send(app, card, ask) { result -> done(result.map { keep(app, card, sid, it, replacing = old) }) }
        return sid
    }

    /** Sends [history] (ending with the user's message) and calls [done] on the main thread. */
    fun send(c: Context, card: Card, history: List<Msg>, image: String? = null, done: (Result<Reply>) -> Unit) {
        val app = c.applicationContext
        val ep = ChatConfig.endpoint(app)
        val lastAt = history.dropLast(1).lastOrNull { it.at > 0 }?.at ?: 0L
        val system = systemPrompt(app, card, lastAt = lastAt)
        val recent = history.takeLast(16)
        pool.execute {
            val result = runCatching { request(ep, system, recent, image) { name -> ChatImages.base64(app, name) } }
                .map { reply ->
                    // memory and reminder lines never reach the bubble, the voice or the stored chat
                    val ex = Memories.extract(reply.text)
                    val rx = Reminders.extract(ex.text)
                    reply.copy(text = rx.text, remember = ex.remember, forget = ex.forget, reminders = rx)
                }
            result.getOrNull()?.fixedBase?.let { fixed ->
                if (ChatConfig.endpoint(app).base == ep.base) ChatConfig.setCustomBase(app, fixed)
            }
            main.post { done(result) }
        }
    }

    // ------------------------------------------------------------------ request building (blocking)

    internal class Turn(val role: String, val text: String, val images: List<String>)

    /** Stored pictures that go along: the newest message's, and one just before it for a follow-up question. */
    internal fun picturesToSend(history: List<Msg>): List<Int> {
        val out = mutableListOf<Int>()
        for (i in history.indices.reversed()) {
            if (history.size - i > 4 || out.size >= 2) break
            if (history[i].role == "user" && history[i].image != null) out += i
        }
        return out
    }

    /**
     * Sends [history] to [ep]. Pictures go along where the model takes them; if it turns them away the
     * message is sent again without, telling her she could not see it. A custom endpoint that answers
     * "not found" or with a web page is tried once more with /v1 added.
     */
    internal fun request(ep: Endpoint, system: String, history: List<Msg>, extraImage: String?, loadImage: (String) -> String?): Reply {
        val pictures = HashMap<Int, MutableList<String>>()
        for (i in picturesToSend(history)) history[i].image?.let(loadImage)?.let { pictures.getOrPut(i) { mutableListOf() } += it }
        if (extraImage != null && history.isNotEmpty()) pictures.getOrPut(history.lastIndex) { mutableListOf() } += extraImage
        val latestHasPicture = history.isNotEmpty() && history.last().role == "user" && pictures.containsKey(history.lastIndex)
        val visionKey = ep.base + "|" + ep.model

        fun attempt(base: String): Reply {
            fun plain() = call(ep, base, system, turns(history, emptyMap(), dropNote = latestHasPicture))
            if (pictures.isEmpty()) return Reply(plain())
            if (visionKey in noVision) return Reply(plain(), imageDropped = latestHasPicture)
            return try {
                Reply(call(ep, base, system, turns(history, pictures, dropNote = false)))
            } catch (e: ApiError) {
                if (!imageRejected(e)) throw e
                val text = plain()   // if this fails as well, the picture was not the problem
                noVision += visionKey
                Reply(text, imageDropped = latestHasPicture)
            }
        }

        return try {
            attempt(ep.base)
        } catch (e: ApiError) {
            val alt = if (ep.custom && (e.code == 404 || e.code == 405 || e.notJson)) withV1(ep.base) else null
            if (alt == null) throw e
            val r = try { attempt(alt) } catch (e2: Exception) { throw e }
            r.copy(fixedBase = alt)
        }
    }

    /** The same base with /v1 added, unless its path already has a version segment. */
    internal fun withV1(base: String): String? {
        val path = try { URL(base).path } catch (e: Exception) { return null }
        if (Regex("/v\\d+[a-z]*(/|$)").containsMatchIn(path)) return null
        return base.trimEnd('/') + "/v1"
    }

    private val imageWords = listOf("image", "vision", "multimodal", "multi-modal", "图片", "图像", "视觉", "多模态")

    /** Whether an error looks like "this model can't take pictures" rather than a wrong key or address. */
    internal fun imageRejected(e: ApiError): Boolean {
        if (e.notJson || e.code in setOf(401, 402, 403, 404, 405, 429)) return false
        return e.code in setOf(400, 413, 415, 422) || imageWords.any { e.detail.contains(it, ignoreCase = true) }
    }

    /**
     * Merges consecutive same-role messages and drops leading assistant ones (APIs want a user turn first).
     * [pictures] maps message indices to base64 JPEGs; with [dropNote] the last message is told its picture did not come through.
     */
    internal fun turns(history: List<Msg>, pictures: Map<Int, List<String>>, dropNote: Boolean): List<Turn> {
        val out = mutableListOf<Turn>()
        history.forEachIndexed { i, m ->
            if (out.isEmpty() && m.role != "user") return@forEachIndexed
            val text = if (dropNote && i == history.lastIndex) withDropNote(m.content) else m.content
            val imgs = pictures[i] ?: emptyList()
            if (out.isNotEmpty() && out.last().role == m.role) {
                val prev = out.removeAt(out.lastIndex)
                out += Turn(m.role, prev.text + "\n" + text, prev.images + imgs)
            } else {
                out += Turn(m.role, text, imgs)
            }
        }
        return out
    }

    internal fun normalize(list: List<Msg>): List<Msg> = turns(list, emptyMap(), false).map { Msg(it.role, it.text) }

    /** Puts the "the picture did not come through" remark right after the 【图片】 or 【识图】 marker. */
    private fun withDropNote(text: String): String {
        for (marker in listOf(IMAGE_PREFIX, "【识图】")) {
            if (text.startsWith(marker)) return marker + DROPPED + text.removePrefix(marker)
        }
        return DROPPED + text
    }

    private fun call(ep: Endpoint, base: String, system: String, turns: List<Turn>): String =
        if (ep.format == ChatConfig.FORMAT_OPENAI) openAi(base, ep.model, ep.key, system, turns)
        else anthropic(base, ep.model, ep.key, system, turns)

    private fun anthropic(base: String, model: String, key: String, system: String, turns: List<Turn>): String {
        val url = if (base.endsWith("/messages")) base else "$base/messages"
        val msgs = JSONArray()
        for (t in turns) {
            if (t.images.isEmpty()) {
                msgs.put(JSONObject().put("role", t.role).put("content", t.text))
                continue
            }
            val content = JSONArray()
            t.images.forEach { img ->
                content.put(JSONObject().put("type", "image").put("source",
                    JSONObject().put("type", "base64").put("media_type", "image/jpeg").put("data", img)))
            }
            content.put(JSONObject().put("type", "text").put("text", t.text))
            msgs.put(JSONObject().put("role", t.role).put("content", content))
        }
        val body = JSONObject()
            .put("model", model)
            .put("max_tokens", 1024)
            .put("system", system)
            .put("messages", msgs)
        val headers = mutableMapOf("anthropic-version" to "2023-06-01")
        if (key.isNotEmpty()) headers["x-api-key"] = key
        // the official API wants only x-api-key; gateways such as OpenCode also accept a bearer token
        val bearer = if (key.isEmpty() || base.contains("api.anthropic.com")) null else key
        val json = post(url, body, headers, bearer)
        val content = json.optJSONArray("content") ?: throw ApiError(200, errorText(json))
        val sb = StringBuilder()
        for (i in 0 until content.length()) {
            val part = content.optJSONObject(i) ?: continue
            if (part.optString("type") == "text") sb.append(part.optString("text"))
        }
        val text = clean(sb.toString()).ifEmpty { throw IllegalStateException("她没有说话（空回复）") }
        return if (json.optString("stop_reason") == "max_tokens") cutOff(text) else text
    }

    private fun openAi(base: String, model: String, key: String, system: String, turns: List<Turn>): String {
        val url = if (base.endsWith("/chat/completions")) base else "$base/chat/completions"
        val msgs = JSONArray().put(JSONObject().put("role", "system").put("content", system))
        for (t in turns) {
            if (t.images.isEmpty()) {
                msgs.put(JSONObject().put("role", t.role).put("content", t.text))
                continue
            }
            val content = JSONArray().put(JSONObject().put("type", "text").put("text", t.text))
            t.images.forEach { img ->
                content.put(JSONObject().put("type", "image_url").put("image_url", JSONObject().put("url", "data:image/jpeg;base64,$img")))
            }
            msgs.put(JSONObject().put("role", t.role).put("content", content))
        }
        // OpenAI's newer models only accept max_completion_tokens; most compatible APIs use max_tokens
        val official = base.contains("api.openai.com")
        fun body(newParam: Boolean) = JSONObject().put("model", model).put("messages", msgs).put("stream", false)
            .put(if (newParam) "max_completion_tokens" else "max_tokens", if (newParam) 4000 else 1200)
        val bearer = key.ifEmpty { null }
        val json = try {
            post(url, body(official), emptyMap(), bearer)
        } catch (e: ApiError) {
            if (e.code == 400 && (e.detail.contains("max_tokens") || e.detail.contains("max_completion_tokens"))) {
                post(url, body(!official), emptyMap(), bearer)
            } else throw e
        }
        val choices = json.optJSONArray("choices")
        if (choices == null || choices.length() == 0) throw ApiError(200, errorText(json))
        val choice = choices.optJSONObject(0) ?: throw ApiError(200, errorText(json))
        val message = choice.optJSONObject("message") ?: JSONObject()
        val text = clean(contentText(message.opt("content")))
        if (text.isNotEmpty()) return if (choice.optString("finish_reason") == "length") cutOff(text) else text
        if (choice.optString("finish_reason") == "content_filter") throw IllegalStateException("回复被服务商的内容审核拦下了")
        val thought = contentText(message.opt("reasoning_content")).ifBlank { contentText(message.opt("reasoning")) }
        if (thought.isNotBlank()) throw IllegalStateException("她想了半天没说出口：推理把字数用完了，换个不带深度思考的模型试试")
        throw IllegalStateException("她没有说话（空回复）")
    }

    /** Message content as text: a string, or the text parts of a list (JSON null and missing become ""). */
    private fun contentText(v: Any?): String = when (v) {
        is String -> v
        is JSONArray -> (0 until v.length()).mapNotNull { i ->
            v.optJSONObject(i)?.takeIf { it.optString("type", "text") == "text" }?.optString("text")
        }.joinToString("")
        else -> ""
    }

    /** Some models put their reasoning into the reply between <think> tags; she only says the rest. */
    /** A reply that ran out of room ends mid-sentence; say so instead of leaving it hanging. */
    internal fun cutOff(text: String) = text.trimEnd().trimEnd('…', '.', '。').trimEnd() + "……（太长了，没说完）"

    internal fun clean(text: String) = text
        .replace(Regex("<(think|thinking)>[\\s\\S]*?</\\1>", RegexOption.IGNORE_CASE), "")
        .replace(Regex("^\\s*<(think|thinking)>[\\s\\S]*", RegexOption.IGNORE_CASE), "")
        .trim()

    private fun post(url: String, body: JSONObject, headers: Map<String, String>, bearer: String?, hops: Int = 0): JSONObject {
        val here = URL(url)
        val conn = here.openConnection() as HttpURLConnection
        try {
            conn.requestMethod = "POST"
            conn.instanceFollowRedirects = false
            conn.connectTimeout = 20_000
            conn.readTimeout = 180_000   // models that think first can take a while
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/json")
            conn.setRequestProperty("Accept", "application/json")
            conn.setRequestProperty("User-Agent", "ClauNiang/1.0")
            if (bearer != null) conn.setRequestProperty("Authorization", "Bearer $bearer")
            headers.forEach { (k, v) -> conn.setRequestProperty(k, v) }
            conn.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            val code = conn.responseCode
            if (code in 300..399 && code != 304) {
                val to = conn.getHeaderField("Location")?.let { try { URL(here, it) } catch (e: Exception) { null } }
                // follow only on the same host (e.g. http -> https), so the key never goes anywhere else
                if (to != null && hops < 3 && to.host.equals(here.host, ignoreCase = true)) {
                    return post(to.toString(), body, headers, bearer, hops + 1)
                }
                throw ApiError(code, "接口地址被转到了 ${to ?: "别的地方"}，可以直接填写那个地址")
            }
            return readJson(conn, code)
        } finally {
            conn.disconnect()
        }
    }

    private fun readJson(conn: HttpURLConnection, code: Int): JSONObject {
        val stream = if (code in 200..299) conn.inputStream else conn.errorStream
        val text = (stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: "").trim()
        val json = try {
            if (text.startsWith("[")) JSONArray(text).getJSONObject(0) else JSONObject(text)
        } catch (e: Exception) {
            throw ApiError(code, text.take(160).ifEmpty { "（没有内容）" }, notJson = true)
        }
        if (code !in 200..299) throw ApiError(code, errorText(json))
        return json
    }

    private fun errorText(json: JSONObject): String {
        val err = json.opt("error")
        return when (err) {
            is JSONObject -> err.optString("message", err.toString())
            is String -> err
            else -> json.optString("message").ifBlank { json.toString().take(160) }
        }
    }

    // ------------------------------------------------------------------ model list

    class ModelList(val ids: List<String>, val fixedBase: String?)

    /**
     * Asks an endpoint which models it offers (GET …/models), with [tryV1] also below /v1 (typed addresses only).
     * [done] runs on the main thread.
     */
    fun listModels(format: String, rawBase: String, rawKey: String, tryV1: Boolean = true, done: (Result<ModelList>) -> Unit) {
        val base = ChatConfig.normalizeBase(rawBase)
        val key = ChatConfig.cleanKey(rawKey)
        pool.execute {
            val r = runCatching {
                try {
                    ModelList(modelsAt(format, base, key), null)
                } catch (e: ApiError) {
                    val alt = if (tryV1 && (e.code == 404 || e.code == 405 || e.notJson)) withV1(base) else null
                    if (alt == null) throw e
                    try { ModelList(modelsAt(format, alt, key), alt) } catch (e2: Exception) { throw e }
                }
            }
            main.post { done(r) }
        }
    }

    internal fun modelsAt(format: String, base: String, key: String): List<String> {
        val conn = URL("$base/models").openConnection() as HttpURLConnection
        try {
            conn.connectTimeout = 15_000
            conn.readTimeout = 30_000
            conn.setRequestProperty("Accept", "application/json")
            conn.setRequestProperty("User-Agent", "ClauNiang/1.0")
            if (format == ChatConfig.FORMAT_ANTHROPIC) conn.setRequestProperty("anthropic-version", "2023-06-01")
            if (key.isNotEmpty()) {
                // same headers as a chat request: the official Anthropic API wants only x-api-key
                if (format != ChatConfig.FORMAT_ANTHROPIC || !base.contains("api.anthropic.com")) {
                    conn.setRequestProperty("Authorization", "Bearer $key")
                }
                if (format == ChatConfig.FORMAT_ANTHROPIC) conn.setRequestProperty("x-api-key", key)
            }
            val json = readJson(conn, conn.responseCode)
            val arr = json.optJSONArray("data") ?: json.optJSONArray("models") ?: throw ApiError(200, errorText(json))
            val ids = (0 until arr.length()).mapNotNull { i ->
                when (val v = arr.opt(i)) {
                    is JSONObject -> v.optString("id").ifBlank { v.optString("name") }
                    is String -> v
                    else -> null
                }
            }.map { it.removePrefix("models/") }.filter { it.isNotBlank() }.distinct().sorted()
            return ids.filterNot { notChat.containsMatchIn(it) }.ifEmpty { ids }
        } finally {
            conn.disconnect()
        }
    }

    /** Models for speech, pictures, search indexes and the like: they can't chat, so the list leaves them out. */
    private val notChat = Regex("embed|tts|whisper|dall-e|moderation|transcri|rerank|realtime|image|imagen|veo-|lyria|davinci|babbage|guard|-audio|audio-",
        RegexOption.IGNORE_CASE)

    // ------------------------------------------------------------------ errors for people

    private val modelGonePatterns = listOf(
        Regex("^model:", RegexOption.IGNORE_CASE),   // Anthropic: "model: claude-…"
        Regex("model.{0,80}(not found|does not exist|not exist|no longer|deprecated|decommissioned|retired|not a valid)", RegexOption.IGNORE_CASE),
        Regex("(unknown|invalid|unsupported) model", RegexOption.IGNORE_CASE),
        Regex("model_not_found|model_not_exist", RegexOption.IGNORE_CASE),
        Regex("模型.{0,40}(不存在|下线|无效|无可用|不可用|找不到)"),
        Regex("(无效|未知|不存在)的?模型"),
    )

    /** The service no longer has (or never had) the model asked for: retired, renamed or mistyped. */
    internal fun modelGone(e: ApiError) =
        e.code in listOf(400, 404, 410, 422, 503) && !e.notJson && modelGonePatterns.any { it.containsMatchIn(e.detail) }

    /** A readable reason for a failed request; with [detail] the raw message follows on its own line. */
    fun explain(e: Throwable, detail: Boolean = true): String {
        val raw = e.message ?: e.javaClass.simpleName
        val why = when (e) {
            is java.net.UnknownHostException -> "找不到服务器：地址里的域名可能写错了，或者手机现在没联网"
            is java.net.ConnectException, is java.net.NoRouteToHostException -> "连不上服务器：地址或端口不对，或者那边的服务没开"
            is java.net.SocketTimeoutException -> "等了很久没有回应：网络不稳，或者服务器太慢"
            is javax.net.ssl.SSLException -> "安全连接没建立起来（证书问题）：确认地址以 https 开头、证书有效；家里局域网的服务可以用 http://"
            is java.net.MalformedURLException -> "接口地址的格式不对，应该像 https://example.com/v1"
            is ApiError -> when {
                e.code == 401 -> "Key 不对，或者已经失效"
                e.code == 402 -> "账户余额不足"
                e.code == 403 -> "没有权限：这个 Key 可能用不了这个模型，或者请求被服务商拦下了"
                e.code == 429 -> "请求太频繁，或者额度用完了"
                modelGone(e) -> "这个模型现在用不了：可能已经下线、改了名字，或者这个接口没有它。到设置里点“查询可用的模型”换一个"
                e.notJson && e.detail.startsWith("<") -> "收到的是一个网页，不是接口数据：地址可能少了 /v1，或者填成了网站首页"
                e.code == 404 -> "接口地址或模型名不对"
                e.code >= 500 -> "服务商那边出错了，可以稍后再试"
                else -> null
            }
            is IllegalArgumentException ->
                if (raw.contains("Unexpected char", ignoreCase = true)) "Key 或模型名里混进了全角字符或中文，重新复制一遍试试" else null
            else -> null
        }
        return when {
            why == null -> raw
            detail -> "$why\n（$raw）"
            else -> why
        }
    }
}
