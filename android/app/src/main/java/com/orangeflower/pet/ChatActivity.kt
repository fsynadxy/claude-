package com.orangeflower.pet

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Bundle
import android.provider.MediaStore
import android.text.InputType
import android.text.format.DateUtils
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.WindowInsets
import android.view.inputmethod.EditorInfo
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.PopupMenu
import android.widget.ScrollView
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast
import kotlin.concurrent.thread
import kotlin.math.roundToInt

/** Bottom chat panel. Translucent, so the pet stays visible above it. */
class ChatActivity : Activity() {

    private lateinit var panel: LinearLayout
    private lateinit var list: LinearLayout
    private lateinit var scroll: ScrollView
    private lateinit var input: EditText
    private lateinit var sendButton: Button
    private lateinit var title: TextView
    private lateinit var subtitle: TextView

    private lateinit var card: Card
    private var sessionId = ""
    private var history = mutableListOf<Msg>()
    /** Conversation a reply is on its way for (only one at a time). */
    private var waitingSid: String? = null
    private val waiting get() = waitingSid != null
    private var pending: TextView? = null
    /** A picture picked for the next message (stored name in ChatImages). */
    private var pendingImage: String? = null
    /** The conversation waiting for a place to be saved to (see [exportSession]). */
    private var exportSid: String? = null
    private lateinit var attachBar: LinearLayout
    private lateinit var attachThumb: ImageView

    private val ink = Color.parseColor("#3B2620")
    private val muted = Color.parseColor("#7A665B")
    private val accent = Color.parseColor("#C9561C")
    private val paper = Color.parseColor("#FFF9F3")
    private val herBubble = Color.parseColor("#FFFFFF")
    private val myBubble = Color.parseColor("#FBE2D1")

    private fun dp(v: Int) = (v * resources.displayMetrics.density).roundToInt()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) window.setDecorFitsSystemWindows(false)

        val root = FrameLayout(this).apply { setOnClickListener { finish() } }
        panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            isClickable = true
            background = GradientDrawable().apply {
                setColor(paper)
                val r = dp(20).toFloat()
                cornerRadii = floatArrayOf(r, r, r, r, 0f, 0f, 0f, 0f)
            }
            setPadding(dp(16), dp(14), dp(16), dp(12))
        }
        val height = (resources.displayMetrics.heightPixels * 0.56f).roundToInt()
        root.addView(panel, FrameLayout.LayoutParams(MATCH_PARENT, height, Gravity.BOTTOM))

        // header
        val header = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        title = TextView(this).apply {
            textSize = 17f; setTypeface(typeface, Typeface.BOLD); setTextColor(ink)
            setSingleLine(true); ellipsize = android.text.TextUtils.TruncateAt.END
        }
        subtitle = TextView(this).apply { textSize = 12f; setTextColor(muted); setSingleLine(true); ellipsize = android.text.TextUtils.TruncateAt.END }
        val titles = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(title)
            addView(subtitle)
            setOnClickListener { showSessions() }
        }
        header.addView(titles, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        header.addView(smallButton("新话题") { onNewTopic() })
        header.addView(smallButton("对话") { showSessions() })
        header.addView(smallButton("记忆") { showMemories() })
        header.addView(smallButton("换角色") { startActivity(Intent(this, CardsActivity::class.java)) })
        panel.addView(header, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))

        // messages
        list = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(0, dp(8), 0, dp(8)) }
        scroll = ScrollView(this).apply { addView(list); isFillViewport = true }
        panel.addView(scroll, LinearLayout.LayoutParams(MATCH_PARENT, 0, 1f))

        // picked picture, waiting to be sent
        attachBar = LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL
            visibility = View.GONE
            setPadding(dp(6), dp(6), dp(6), dp(6))
            background = GradientDrawable().apply { cornerRadius = dp(12).toFloat(); setColor(myBubble) }
        }
        attachThumb = ImageView(this).apply { scaleType = ImageView.ScaleType.CENTER_CROP }
        attachBar.addView(attachThumb, LinearLayout.LayoutParams(dp(48), dp(48)))
        attachBar.addView(TextView(this).apply {
            text = "图片已选好，可以再说点什么，也可以直接发送"
            textSize = 13f
            setTextColor(muted)
            setPadding(dp(10), 0, dp(6), 0)
        }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        attachBar.addView(TextView(this).apply {
            text = "×"
            textSize = 20f
            setTextColor(muted)
            gravity = Gravity.CENTER
            contentDescription = "不发这张图片"
            setOnClickListener { setPendingImage(null, deleteOld = true) }
        }, LinearLayout.LayoutParams(dp(36), dp(36)))
        panel.addView(attachBar, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { bottomMargin = dp(6) })

        // input row
        val row = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        input = EditText(this).apply {
            hint = "和她说点什么……"
            textSize = 15f
            setTextColor(ink)
            setHintTextColor(muted)
            maxLines = 4
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE or InputType.TYPE_TEXT_FLAG_CAP_SENTENCES
            imeOptions = EditorInfo.IME_ACTION_SEND
            background = GradientDrawable().apply { cornerRadius = dp(18).toFloat(); setColor(Color.WHITE); setStroke(dp(1), Color.parseColor("#E6D8CC")) }
            setPadding(dp(14), dp(8), dp(14), dp(8))
            setOnEditorActionListener { _, id, ev ->
                if (id == EditorInfo.IME_ACTION_SEND || (ev?.keyCode == KeyEvent.KEYCODE_ENTER && ev.action == KeyEvent.ACTION_DOWN)) {
                    onSend(); true
                } else false
            }
        }
        row.addView(input, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row.addView(TextView(this).apply {
            text = "🖼"
            textSize = 19f
            gravity = Gravity.CENTER
            contentDescription = "发图片"
            setOnClickListener { pickImage() }
        }, LinearLayout.LayoutParams(dp(38), dp(40)).apply { leftMargin = dp(4) })
        row.addView(TextView(this).apply {
            text = "🎤"
            textSize = 20f
            gravity = Gravity.CENTER
            contentDescription = "说话输入"
            setOnClickListener { startActivityForResult(Intent(this@ChatActivity, VoiceInputActivity::class.java), REQ_VOICE) }
        }, LinearLayout.LayoutParams(dp(38), dp(40)))
        sendButton = Button(this).apply {
            text = "发送"
            isAllCaps = false
            setTextColor(Color.WHITE)
            background = GradientDrawable().apply { cornerRadius = dp(18).toFloat(); setColor(accent) }
            setOnClickListener { onSend() }
        }
        row.addView(sendButton, LinearLayout.LayoutParams(dp(72), dp(40)).apply { leftMargin = dp(8) })
        panel.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))

        // Keyboard: use IME insets where available, and also measure the visible frame, because
        // translucent windows on some phones are neither resized nor given IME insets.
        var insetBottom = 0
        fun applyBottom() {
            val r = android.graphics.Rect()
            root.getWindowVisibleDisplayFrame(r)
            val covered = (root.rootView.height - r.bottom).coerceAtLeast(0)
            val bottom = maxOf(insetBottom, covered)
            if (panel.paddingBottom != dp(12) + bottom) panel.setPadding(dp(16), dp(14), dp(16), dp(12) + bottom)
        }
        root.setOnApplyWindowInsetsListener { _, insets ->
            insetBottom = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                insets.getInsets(WindowInsets.Type.ime() or WindowInsets.Type.navigationBars()).bottom
            } else {
                @Suppress("DEPRECATION") insets.systemWindowInsetBottom
            }
            applyBottom()
            insets
        }
        root.viewTreeObserver.addOnGlobalLayoutListener { applyBottom() }
        setContentView(root)

        savedInstanceState?.getString(STATE_IMAGE)?.let { setPendingImage(it) }
        exportSid = savedInstanceState?.getString(STATE_EXPORT)
        // pictures of messages that fell out of long chats
        val app = applicationContext
        thread(name = "chat-images-cleanup") { try { ChatImages.cleanUp(app) } catch (_: Exception) { } }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        pendingImage?.let { outState.putString(STATE_IMAGE, it) }
        exportSid?.let { outState.putString(STATE_EXPORT, it) }
    }

    private fun pickImage() {
        if (waiting) return
        val picker = if (Build.VERSION.SDK_INT >= 33) Intent(MediaStore.ACTION_PICK_IMAGES) else null
        val chooser = Intent(Intent.ACTION_GET_CONTENT).setType("image/*").addCategory(Intent.CATEGORY_OPENABLE)
        for (i in listOfNotNull(picker, chooser)) {
            try {
                @Suppress("DEPRECATION")
                startActivityForResult(i, REQ_IMAGE)
                return
            } catch (_: Exception) {
            }
        }
        Toast.makeText(this, "这台手机上没有可以选图片的应用", Toast.LENGTH_SHORT).show()
    }

    private fun setPendingImage(name: String?, deleteOld: Boolean = false) {
        val old = pendingImage
        if (deleteOld && old != null && old != name) ChatImages.delete(this, listOf(old))
        pendingImage = name
        attachBar.visibility = if (name == null) View.GONE else View.VISIBLE
        attachThumb.setImageBitmap(name?.let { ChatImages.thumbnail(this, it, dp(96)) })
    }

    override fun onResume() {
        super.onResume()
        reload()
    }

    private fun reload() {
        card = CardStore.active(this)
        sessionId = ChatStore.currentId(this, card.id)
        history = ChatStore.load(this, card.id, sessionId)
        render()
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == REQ_IMAGE && resultCode == RESULT_OK) {
            val uri = data?.data ?: return
            val app = applicationContext
            thread(name = "chat-image") {
                val r = runCatching { ChatImages.import(app, uri) }
                runOnUiThread {
                    if (isDestroyed) return@runOnUiThread
                    r.onSuccess { setPendingImage(it, deleteOld = true) }
                        .onFailure { Toast.makeText(this, it.message ?: "这张图片读不了", Toast.LENGTH_SHORT).show() }
                }
            }
            return
        }
        if (requestCode == REQ_EXPORT) {
            val uri = data?.data
            if (resultCode == RESULT_OK && uri != null) writeExport(uri) else exportSid = null
            return
        }
        if (requestCode == REQ_VOICE && resultCode == RESULT_OK) {
            val text = data?.getStringExtra(VoiceInputActivity.EXTRA_TEXT) ?: return
            val now = input.text.toString()
            input.setText(if (now.isBlank()) text else "$now$text")
            input.setSelection(input.text.length)
        }
    }

    private fun smallButton(label: String, onClick: () -> Unit) = Button(this).apply {
        text = label
        isAllCaps = false
        textSize = 13f
        setTextColor(accent)
        background = null
        minWidth = 0
        minimumWidth = 0
        setPadding(dp(8), 0, dp(8), 0)
        setOnClickListener { onClick() }
    }

    private fun render() {
        title.text = card.name
        subtitle.text = ChatStore.current(this, card.id).shownTitle() + "  ▾"
        list.removeAllViews()
        pending = null
        if (!ChatConfig.isReady(this)) {
            addBubble("还没有填写聊天用的 API。在主界面的“聊天设置”里填好 API Key，她就能说话了。", mine = false, note = true)
            list.addView(Button(this).apply {
                text = "去填写"
                isAllCaps = false
                setTextColor(accent)
                setOnClickListener { startActivity(Intent(this@ChatActivity, MainActivity::class.java)); finish() }
            }, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT))
        }
        if (history.isEmpty() && card.greeting.isNotBlank()) {
            addBubble(card.greeting.replace("{{user}}", ChatConfig.userName(this)), mine = false)
        }
        history.forEach {
            when {
                it.role == "user" && it.content.startsWith(ACTION_PREFIX) ->
                    addBubble("（你" + it.content.removePrefix(ACTION_PREFIX) + "）", mine = true, note = true)
                it.role == "user" && (it.image != null || it.content.startsWith(IMAGE_PREFIX)) ->
                    addPicture(it.image, it.content.removePrefix(IMAGE_PREFIX).trim())
                it.role == "user" -> addBubble(it.content, mine = true)
                else -> {
                    addBubble(Emotion.strip(it.content), mine = false).also { tv -> tv.text = ActionText.dim(tv.text, muted) }
                    it.note?.let { n -> addNote(n) }
                }
            }
        }
        if (waitingSid == sessionId) pending = addBubble("……", mine = false, note = true)
        scrollToEnd()
    }

    private fun addBubble(text: String, mine: Boolean, note: Boolean = false): TextView {
        val tv = TextView(this).apply {
            this.text = text
            textSize = 15f
            setTextColor(if (note) muted else ink)
            setTextIsSelectable(true)
            setLineSpacing(dp(2).toFloat(), 1f)
            setPadding(dp(12), dp(8), dp(12), dp(8))
            maxWidth = (resources.displayMetrics.widthPixels * 0.78f).roundToInt()
            background = GradientDrawable().apply {
                cornerRadius = dp(14).toFloat()
                setColor(if (mine) myBubble else herBubble)
                if (!mine) setStroke(dp(1), Color.parseColor("#EADBCF"))
            }
        }
        list.addView(tv, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply {
            gravity = if (mine) Gravity.END else Gravity.START
            topMargin = dp(6)
        })
        return tv
    }

    /** The user's message with a picture: a thumbnail (tap for the full picture) and the words, if any. */
    private fun addPicture(image: String?, text: String) {
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(6), dp(6), dp(6), dp(6))
            background = GradientDrawable().apply { cornerRadius = dp(14).toFloat(); setColor(myBubble) }
        }
        val bmp = image?.let { ChatImages.thumbnail(this, it, dp(360)) }
        if (bmp != null) {
            box.addView(ImageView(this).apply {
                setImageBitmap(bmp)
                adjustViewBounds = true
                maxWidth = dp(180)
                maxHeight = dp(220)
                scaleType = ImageView.ScaleType.FIT_CENTER
                contentDescription = "你发的图片"
                setOnClickListener { showPicture(image) }
            }, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT))
        } else {
            box.addView(TextView(this).apply { this.text = "［图片］"; textSize = 14f; setTextColor(muted); setPadding(dp(6), dp(2), dp(6), dp(2)) })
        }
        if (text.isNotEmpty()) {
            box.addView(TextView(this).apply {
                this.text = text
                textSize = 15f
                setTextColor(ink)
                setTextIsSelectable(true)
                setLineSpacing(dp(2).toFloat(), 1f)
                maxWidth = (resources.displayMetrics.widthPixels * 0.7f).roundToInt()
                setPadding(dp(6), dp(6), dp(6), dp(2))
            })
        }
        list.addView(box, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { gravity = Gravity.END; topMargin = dp(6) })
    }

    private fun showPicture(image: String) {
        val bmp = ChatImages.thumbnail(this, image, resources.displayMetrics.widthPixels) ?: return
        AlertDialog.Builder(this)
            .setView(ImageView(this).apply { setImageBitmap(bmp); adjustViewBounds = true; setPadding(dp(8), dp(8), dp(8), dp(8)) })
            .setPositiveButton("关闭", null)
            .show()
    }

    /** A small remark under her reply, e.g. that the model could not see the picture. */
    private fun addNote(text: String) {
        list.addView(TextView(this).apply {
            this.text = text.replace("{{user}}", ChatConfig.userName(this@ChatActivity)).replace("{{char}}", card.name)
            textSize = 12f
            setTextColor(muted)
            setPadding(dp(4), dp(2), dp(4), 0)
        }, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { gravity = Gravity.START })
    }

    private fun scrollToEnd() = scroll.post { scroll.fullScroll(View.FOCUS_DOWN) }

    private fun onSend() {
        val text = input.text.toString().trim()
        val image = pendingImage
        if ((text.isEmpty() && image == null) || waiting) return
        if (!ChatConfig.isReady(this)) {
            render()
            return
        }
        input.setText("")
        val cardNow = card
        if (image != null) {
            setPendingImage(null)
            addPicture(image, text)
        } else {
            addBubble(text, mine = true)
        }
        sendButton.isEnabled = false
        pending = addBubble("……", mine = false, note = true)
        scrollToEnd()
        PetService.thinking()

        val app = applicationContext
        val content = if (image != null) IMAGE_PREFIX + text else text
        val sid = ChatClient.ask(this, cardNow, content, imageFile = image) { result ->
            val sameView = !isDestroyed && card.id == cardNow.id && sessionId == waitingSid
            waitingSid = null
            result.onSuccess { reply ->
                PetService.speak(reply.text)
                if (sameView) {
                    history = ChatStore.load(app, cardNow.id, sessionId)
                    pending?.let { it.text = ActionText.dim(Emotion.strip(reply.text), muted); it.setTextColor(ink) }
                    pending = null
                    if (reply.imageDropped) addNote(ChatClient.NOTE_NO_VISION)
                    reply.memoryNotes.forEach { addNote(it) }
                }
            }.onFailure { e ->
                PetService.speak("……好像没连上。")
                if (sameView) {
                    pending?.text = "没连上：${ChatClient.explain(e)}\n可以检查一下聊天设置里的地址、模型和 Key。"
                    pending = null
                }
            }
            if (!isDestroyed) {
                sendButton.isEnabled = true
                scrollToEnd()
            }
        }
        waitingSid = sid
        history = ChatStore.load(this, cardNow.id, sid)
        subtitle.text = ChatStore.current(this, cardNow.id).shownTitle() + "  ▾"
    }

    /** Starts a fresh conversation; the old ones stay in the list. */
    private fun onNewTopic() {
        val before = sessionId
        ChatStore.startNew(this, card.id)
        reload()
        Toast.makeText(this, if (before == sessionId) "已经是新话题啦" else "开始新话题，之前的对话还在“对话”里", Toast.LENGTH_SHORT).show()
    }

    private fun showSessions() {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(12), dp(4), dp(12), dp(4)) }
        val dialog = AlertDialog.Builder(this)
            .setTitle("${card.name} 的对话")
            .setView(ScrollView(this).apply { addView(box) })
            .setPositiveButton("开新话题") { _, _ -> onNewTopic() }
            .setNegativeButton("关闭", null)
            .create()

        fun fill() {
            box.removeAllViews()
            val now = System.currentTimeMillis()
            val cur = ChatStore.currentId(this, card.id)
            ChatStore.sessions(this, card.id).forEach { session ->
                val isCur = session.id == cur
                val row = LinearLayout(this).apply {
                    gravity = Gravity.CENTER_VERTICAL
                    setPadding(dp(12), dp(10), dp(4), dp(10))
                    background = GradientDrawable().apply {
                        cornerRadius = dp(12).toFloat()
                        setColor(if (isCur) myBubble else Color.TRANSPARENT)
                    }
                }
                val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
                col.addView(TextView(this).apply {
                    text = session.shownTitle()
                    textSize = 15f
                    setTextColor(ink)
                    setSingleLine(true)
                    ellipsize = android.text.TextUtils.TruncateAt.END
                    if (isCur) setTypeface(typeface, Typeface.BOLD)
                })
                val n = ChatStore.userCount(this, card.id, session.id)
                val time = DateUtils.getRelativeTimeSpanString(session.updated, now, DateUtils.MINUTE_IN_MILLIS)
                col.addView(TextView(this).apply {
                    text = listOfNotNull(time, if (n > 0) "$n 句" else "还没开始", if (isCur) "正在聊" else null).joinToString(" · ")
                    textSize = 12f
                    setTextColor(muted)
                })
                row.addView(col, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
                val more = TextView(this).apply {
                    text = "⋯"
                    textSize = 20f
                    setTextColor(muted)
                    gravity = Gravity.CENTER
                    contentDescription = "改名、导出或删除"
                }
                more.setOnClickListener {
                    PopupMenu(this, more).apply {
                        menu.add(0, 1, 0, "改名")
                        menu.add(0, 3, 1, "导出为文字")
                        menu.add(0, 2, 2, "删除")
                        setOnMenuItemClickListener { item ->
                            when (item.itemId) {
                                1 -> renameSession(session) { fill(); render() }
                                3 -> exportSession(session)
                                else -> deleteSession(session) { fill(); reload() }
                            }
                            true
                        }
                    }.show()
                }
                row.addView(more, LinearLayout.LayoutParams(dp(44), dp(44)))
                row.setOnClickListener {
                    ChatStore.select(this, card.id, session.id)
                    dialog.dismiss()
                    reload()
                }
                box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(4) })
            }
            box.addView(TextView(this).apply {
                text = "点一下切换到那段对话；⋯ 可以改名、导出成文字或删除。桌面上的她和头顶输入框都接着“正在聊”的那段说。"
                textSize = 12f
                setTextColor(muted)
                setPadding(dp(4), dp(10), dp(4), 0)
            })
        }
        fill()
        dialog.show()
    }

    // ------------------------------------------------------------------ export

    private fun transcriptOf(sid: String): String {
        val title = ChatStore.sessions(this, card.id).firstOrNull { it.id == sid }?.shownTitle() ?: "对话"
        return ChatStore.transcript(this, card.id, sid, card.name, ChatConfig.userName(this), title)
    }

    /** Share a conversation as text, or save it as a .txt file. */
    private fun exportSession(session: Session) {
        val n = ChatStore.load(this, card.id, session.id).size
        if (n == 0) {
            Toast.makeText(this, "这段对话还没有内容", Toast.LENGTH_SHORT).show()
            return
        }
        val text = transcriptOf(session.id)
        // very long texts don't fit through the system's sharing; a file always works
        val canShare = text.length <= SHARE_LIMIT
        val b = AlertDialog.Builder(this)
            .setTitle("导出“${session.shownTitle()}”")
            .setMessage("$n 条消息，表情标记会去掉，图片写成 [图片]。" + if (canShare) "" else "\n这段对话太长了，没法直接分享，可以先存成文件。")
            .setPositiveButton("存成文件") { _, _ ->
                exportSid = session.id
                val name = "${card.name}-${session.shownTitle()}".replace(Regex("[\\\\/:*?\"<>|\\s]+"), "_").take(60) + ".txt"
                val i = Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("text/plain")
                    .putExtra(Intent.EXTRA_TITLE, name)
                try {
                    @Suppress("DEPRECATION")
                    startActivityForResult(i, REQ_EXPORT)
                } catch (_: Exception) {
                    Toast.makeText(this, "这台手机上没有可以保存文件的地方", Toast.LENGTH_SHORT).show()
                }
            }
            .setNegativeButton("取消", null)
        if (canShare) b.setNeutralButton("分享") { _, _ ->
            val send = Intent(Intent.ACTION_SEND).setType("text/plain")
                .putExtra(Intent.EXTRA_SUBJECT, "${card.name} · ${session.shownTitle()}")
                .putExtra(Intent.EXTRA_TEXT, text)
            try {
                startActivity(Intent.createChooser(send, "分享对话"))
            } catch (_: Exception) {
                Toast.makeText(this, "没有可以分享的应用", Toast.LENGTH_SHORT).show()
            }
        }
        b.show()
    }

    private fun writeExport(uri: android.net.Uri) {
        val sid = exportSid ?: return
        exportSid = null
        val text = transcriptOf(sid)
        val app = applicationContext
        thread(name = "chat-export") {
            val r = runCatching {
                (app.contentResolver.openOutputStream(uri, "w") ?: throw java.io.IOException("打不开保存位置")).use {
                    it.write(text.toByteArray(Charsets.UTF_8))
                }
            }
            runOnUiThread {
                Toast.makeText(app, r.fold({ "存好了" }, { "没存成功：${it.message ?: it.javaClass.simpleName}" }), Toast.LENGTH_SHORT).show()
            }
        }
    }

    // ------------------------------------------------------------------ memory

    /** What this character remembers about the user: look, add, forget. */
    private fun showMemories() {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(12), dp(4), dp(12), dp(4)) }
        val dialog = AlertDialog.Builder(this)
            .setTitle("${card.name} 记得的事")
            .setView(ScrollView(this).apply { addView(box) })
            .setPositiveButton("添加一条", null)
            .setNegativeButton("关闭", null)
            .create()
        val user = ChatConfig.userName(this)

        fun fill() {
            box.removeAllViews()
            val on = Memories.enabled(this)
            box.addView(Switch(this).apply {
                text = "让她记下重要的事"
                textSize = 15f
                setTextColor(ink)
                isChecked = on
                setOnCheckedChangeListener { _, v -> Memories.setEnabled(this@ChatActivity, v); box.post { fill() } }
            }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(4) })
            if (!on) box.addView(hint("关着的时候，她不会记新的事，也用不上已经记得的事；记录都还在，打开就恢复。"))
            val list = Memories.list(this, card.id)
            if (list.isEmpty()) {
                box.addView(hint("还没有记下什么。聊天时说到你的生日、喜好、忌口、重要的安排，她会自己记下来；也可以点“添加一条”。"))
            }
            val now = System.currentTimeMillis()
            for (i in list.indices.reversed()) {
                val m = list[i]
                val row = LinearLayout(this).apply {
                    gravity = Gravity.CENTER_VERTICAL
                    setPadding(dp(12), dp(8), dp(4), dp(8))
                    background = GradientDrawable().apply { cornerRadius = dp(12).toFloat(); setColor(myBubble) }
                }
                val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
                col.addView(TextView(this).apply { text = m.text.replace("{{user}}", user); textSize = 14f; setTextColor(ink) })
                if (m.at > 0) col.addView(TextView(this).apply {
                    text = if (now - m.at < 60_000) "刚刚" else DateUtils.getRelativeTimeSpanString(m.at, now, DateUtils.MINUTE_IN_MILLIS)
                    textSize = 11f
                    setTextColor(muted)
                })
                row.addView(col, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
                row.addView(TextView(this).apply {
                    text = "×"
                    textSize = 20f
                    setTextColor(muted)
                    gravity = Gravity.CENTER
                    contentDescription = "忘掉这一条"
                    setOnClickListener { Memories.removeAt(this@ChatActivity, card.id, i); fill() }
                }, LinearLayout.LayoutParams(dp(40), dp(40)))
                box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
            }
            if (list.isNotEmpty()) box.addView(TextView(this).apply {
                text = "全部忘掉"
                textSize = 13f
                setTextColor(accent)
                setPadding(dp(4), dp(10), dp(4), dp(2))
                setOnClickListener {
                    AlertDialog.Builder(this@ChatActivity)
                        .setTitle("让${card.name}全部忘掉？")
                        .setMessage("${list.size} 条记忆都会删除，不能恢复。聊天记录不受影响。")
                        .setPositiveButton("全部忘掉") { _, _ -> Memories.clear(this@ChatActivity, card.id); fill() }
                        .setNegativeButton("取消", null)
                        .show()
                }
            })
            box.addView(hint("每个角色各记各的，最多 ${Memories.MAX} 条，满了会忘掉最早的。记忆只存在这台手机上，聊天时会和对话一起发给模型服务商。"))
        }
        dialog.setOnShowListener {
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener { addMemory { fill() } }
        }
        fill()
        dialog.show()
    }

    private fun hint(t: String) = TextView(this).apply {
        text = t
        textSize = 12f
        setTextColor(muted)
        setPadding(dp(4), dp(8), dp(4), 0)
    }

    private fun addMemory(after: () -> Unit) {
        val field = EditText(this).apply {
            hint = "比如：对猫过敏、生日是 3 月 5 日"
            setSingleLine(false)
            maxLines = 3
        }
        AlertDialog.Builder(this)
            .setTitle("想让${card.name}记住什么？")
            .setView(FrameLayout(this).apply { setPadding(dp(20), dp(8), dp(20), 0); addView(field) })
            .setPositiveButton("记住") { _, _ ->
                // "我…" is about the user, not about her
                val t = field.text.toString().trim().let { if (it.startsWith("我") && !it.startsWith("我们")) "{{user}}" + it.drop(1) else it }
                if (Memories.add(this, card.id, t) == null && t.isNotEmpty()) Toast.makeText(this, "她已经记得这件事了", Toast.LENGTH_SHORT).show()
                after()
            }
            .setNegativeButton("取消", null)
            .show()
    }

    private fun renameSession(session: Session, after: () -> Unit) {
        val field = EditText(this).apply {
            setText(if (session.named) session.title else "")
            hint = session.title.ifBlank { "新对话" }
            setSingleLine(true)
            setSelection(text.length)
        }
        AlertDialog.Builder(this)
            .setTitle("改个名字")
            .setView(FrameLayout(this).apply { setPadding(dp(20), dp(8), dp(20), 0); addView(field) })
            .setPositiveButton("好") { _, _ -> ChatStore.rename(this, card.id, session.id, field.text.toString()); after() }
            .setNeutralButton("用自动标题") { _, _ -> ChatStore.rename(this, card.id, session.id, ""); after() }
            .setNegativeButton("取消", null)
            .show()
    }

    private fun deleteSession(session: Session, after: () -> Unit) {
        AlertDialog.Builder(this)
            .setTitle("删除「${session.shownTitle()}」？")
            .setMessage("这段对话会被删除，不能恢复。其他对话不受影响。")
            .setPositiveButton("删除") { _, _ -> ChatStore.delete(this, card.id, session.id); after() }
            .setNegativeButton("取消", null)
            .show()
    }

    companion object {
        private const val REQ_VOICE = 21
        private const val REQ_IMAGE = 22
        private const val REQ_EXPORT = 23
        private const val STATE_EXPORT = "export_sid"
        /** Characters that still go through a share intent comfortably. */
        private const val SHARE_LIMIT = 100_000
        private const val STATE_IMAGE = "pending_image"
    }
}
