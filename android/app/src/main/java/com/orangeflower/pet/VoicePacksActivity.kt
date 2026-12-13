package com.orangeflower.pet

import android.app.Activity
import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.content.ContentResolver
import android.content.Intent
import android.net.Uri
import android.provider.DocumentsContract
import android.provider.OpenableColumns
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.media.MediaPlayer
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.EditText
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.ScrollView
import android.widget.SeekBar
import android.widget.TextView
import android.widget.Toast
import java.io.IOException
import kotlin.math.roundToInt

/** Pick, preview, download, import and delete voices. */
class VoicePacksActivity : Activity() {

    companion object {
        private const val REQ_FILES = 31
        private const val REQ_FOLDER = 32
    }

    private val ink = Color.parseColor("#3B2620")
    private val muted = Color.parseColor("#7A665B")
    private val accent = Color.parseColor("#C9561C")
    private val paper = Color.parseColor("#FFF9F3")
    private val line = Color.parseColor("#E6D8CC")

    private lateinit var list: LinearLayout
    private lateinit var speakerBox: LinearLayout
    private lateinit var speakerRow: LinearLayout
    private lateinit var speakerScroll: HorizontalScrollView
    private lateinit var speakerSeek: SeekBar
    private lateinit var speakerSeekLabel: TextView
    private lateinit var speakerHint: TextView
    private lateinit var tryStatus: TextView
    private var player: MediaPlayer? = null
    private var resumed = false
    /** A line under an imported voice's card: how trying it out went. */
    private val notes = HashMap<String, Pair<String, Boolean>>()
    private var tryToken = 0
    private val onChange: () -> Unit = { renderPacks() }

    private fun dp(v: Int) = (v * resources.displayMetrics.density).roundToInt()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = paper
        window.navigationBarColor = paper
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(24), dp(20), dp(32))
            setBackgroundColor(paper)
        }
        root.addView(TextView(this).apply {
            text = "语音包"
            textSize = 22f
            setTypeface(typeface, Typeface.BOLD)
            setTextColor(ink)
        })
        root.addView(small("挑一个你喜欢的声音。除了内置的华燕，其他声音都要先下载一次，之后完全离线、不联网也能说话。点“试听”可以先听听样音再决定。也可以导入自己找的声音（在下面）。"),
            LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })

        list = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        root.addView(list, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(10) })

        // ---- voice settings
        root.addView(title("声音设置"), LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(24) })
        val speedLabel = TextView(this).apply { textSize = 14f; setTextColor(ink) }
        fun showSpeed(v: Float) { speedLabel.text = "语速：${"%.2f".format(java.util.Locale.US, v)}×" }
        showSpeed(VoiceSettings.speed(this))
        root.addView(speedLabel, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        root.addView(SeekBar(this).apply {
            max = 70   // 0.70 .. 1.40
            progress = ((VoiceSettings.speed(this@VoicePacksActivity) - 0.7f) * 100).roundToInt().coerceIn(0, 70)
            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(s: SeekBar, p: Int, fromUser: Boolean) {
                    val v = 0.7f + p / 100f
                    showSpeed(v)
                    if (fromUser) VoiceSettings.setSpeed(this@VoicePacksActivity, v)
                }
                override fun onStartTrackingTouch(s: SeekBar) {}
                override fun onStopTrackingTouch(s: SeekBar) {}
            })
        }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))

        speakerBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        speakerBox.addView(TextView(this).apply { text = "声线"; textSize = 14f; setTextColor(ink) })
        speakerRow = LinearLayout(this)
        speakerScroll = HorizontalScrollView(this).apply { isHorizontalScrollBarEnabled = false; addView(speakerRow) }
        speakerBox.addView(speakerScroll, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(4) })
        // voices with lots of speakers (some imported ones have hundreds) get a slider instead of buttons
        speakerSeekLabel = TextView(this).apply { textSize = 13f; setTextColor(ink) }
        speakerSeek = SeekBar(this)
        speakerBox.addView(speakerSeekLabel, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(4) })
        speakerBox.addView(speakerSeek, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        speakerHint = small("")
        speakerBox.addView(speakerHint)
        root.addView(speakerBox, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(12) })

        tryStatus = small("")
        root.addView(outlineButton("用现在的声音试读") { tryVoice() },
            LinearLayout.LayoutParams(MATCH_PARENT, dp(42)).apply { topMargin = dp(12) })
        root.addView(tryStatus, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(4) })

        // ---- download route
        root.addView(title("下载线路"), LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(24) })
        val group = RadioGroup(this)
        VoicePacks.routes.forEachIndexed { i, (label, _) ->
            group.addView(RadioButton(this).apply {
                id = View.generateViewId()
                text = label
                setTextColor(ink)
                isChecked = i == VoiceSettings.route(this@VoicePacksActivity)
                setOnCheckedChangeListener { _, on -> if (on) VoiceSettings.setRoute(this@VoicePacksActivity, i) }
            })
        }
        root.addView(group)
        root.addView(small("GitHub 在国内有时很慢，可以换镜像。一条线路失败时会自动试其他线路；下载的文件都会核对校验码，镜像改不了内容。中断后再点下载会接着下。"))

        setContentView(ScrollView(this).apply { setBackgroundColor(paper); fitsSystemWindows = true; addView(root) })
    }

    override fun onResume() {
        super.onResume()
        resumed = true
        VoiceDownloads.listen(onChange)
        renderPacks()
    }

    override fun onPause() {
        super.onPause()
        resumed = false
        VoiceDownloads.unlisten(onChange)
        stopSample()
    }

    // ------------------------------------------------------------------ pack cards

    private fun renderPacks() {
        list.removeAllViews()
        val selected = VoiceSettings.packId(this)
        for (pack in VoicePacks.catalog) list.addView(card(pack, selected), cardParams())
        renderImported(selected)
        list.addView(title("语音输入"), LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(22) })
        list.addView(small("下载后，聊天框和她头顶的输入框旁会出现麦克风，点一下就能说话。"),
            LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(4) })
        list.addView(card(VoicePacks.ASR, selected), cardParams())
        renderSpeakers()
        CustomVoices.justImported?.let { id ->
            if (resumed) {
                CustomVoices.justImported = null
                list.post { if (!isDestroyed) greet(id) }
            }
        }
    }

    private fun cardParams() = LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(10) }

    private fun card(pack: VoicePack, selected: String): View {
        val asr = pack.kind == VoiceKind.ASR
        val installed = VoicePacks.isInstalled(this, pack)
        val inUse = !asr && pack.id == selected
        val state = VoiceDownloads.state(pack.id)
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(14), dp(12), dp(14), dp(12))
            background = GradientDrawable().apply {
                cornerRadius = dp(14).toFloat()
                setColor(Color.WHITE)
                setStroke(dp(if (inUse) 2 else 1), if (inUse) accent else line)
            }
        }
        val head = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        head.addView(TextView(this).apply {
            text = pack.name
            textSize = 16f
            setTypeface(typeface, Typeface.BOLD)
            setTextColor(ink)
        }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        head.addView(TextView(this).apply {
            text = when {
                inUse -> "正在使用"
                asr && installed -> "已下载，可以说话了"
                pack.custom -> "已导入"
                pack.builtin -> "内置"
                installed -> "已下载"
                else -> "约 ${pack.downloadMb} MB"
            }
            textSize = 12f
            setTextColor(if (inUse) accent else muted)
        })
        card.addView(head)
        card.addView(TextView(this).apply {
            text = pack.blurb
            textSize = 13f
            setTextColor(ink)
            setLineSpacing(dp(2).toFloat(), 1f)
        }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(4) })

        when (state) {
            is VoiceDownloads.State.Running -> {
                card.addView(ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
                    max = 1000
                    progress = if (state.total > 0) (state.done * 1000 / state.total).toInt() else 0
                    isIndeterminate = state.phase != "下载中"
                }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
                card.addView(small("${state.phase}  ${state.done / 1_048_576} / ${state.total / 1_048_576} MB"))
            }
            is VoiceDownloads.State.Queued -> card.addView(small("排队中，前一个下载完就开始"))
            is VoiceDownloads.State.Failed -> card.addView(small("没下载成功：${state.message}").apply { setTextColor(accent) })
            else -> {
                val part = if (!installed && !pack.builtin && !pack.custom) VoicePacks.partialBytes(this, pack) else 0L
                if (part > 0) card.addView(small("已下载 ${part / 1_048_576} MB，点“继续下载”接着下"))
            }
        }
        notes[pack.id]?.let { (note, bad) ->
            card.addView(small(note).apply { if (bad) setTextColor(accent) },
                LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        }

        val buttons = LinearLayout(this)
        if (!asr) buttons.addView(outlineButton("试听") { if (pack.custom) tryOut(pack, null) else playSample(pack) },
            LinearLayout.LayoutParams(0, dp(38), 1f).apply { rightMargin = dp(6) })
        val busy = state is VoiceDownloads.State.Running || state is VoiceDownloads.State.Queued
        when {
            busy -> buttons.addView(outlineButton("取消") { VoiceDownloadService.cancel(this, pack.id) },
                LinearLayout.LayoutParams(0, dp(38), 1f))
            !installed && !pack.custom -> {
                val part = VoicePacks.partialBytes(this, pack)
                buttons.addView(filledButton(if (part > 0) "继续下载" else "下载") { VoiceDownloadService.start(this, pack.id) },
                    LinearLayout.LayoutParams(0, dp(38), 1f))
            }
            asr -> buttons.addView(filledButton("试一试") {
                startActivity(Intent(this, VoiceInputActivity::class.java))
            }, LinearLayout.LayoutParams(0, dp(38), 1f))
            else -> {
                buttons.addView(filledButton(if (inUse) "使用中" else "使用") { use(pack) }.apply { isEnabled = !inUse; alpha = if (inUse) 0.55f else 1f },
                    LinearLayout.LayoutParams(0, dp(38), 1f))
            }
        }
        if (pack.custom) {
            buttons.addView(outlineButton("改名") { askName(pack, "改个名字", null) },
                LinearLayout.LayoutParams(0, dp(38), 0.8f).apply { leftMargin = dp(6) })
        }
        if (!pack.builtin && (installed || (!busy && !pack.custom && VoicePacks.partialBytes(this, pack) > 0))) {
            buttons.addView(outlineButton("删除") { confirmDelete(pack) },
                LinearLayout.LayoutParams(0, dp(38), 0.8f).apply { leftMargin = dp(6) })
        }
        card.addView(buttons, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(10) })
        val fine = buildString {
            if (pack.heavy) append("建议在性能较好的手机上使用。")
            if (pack.custom) append("占用约 ${pack.diskMb} MB。")
            else if (!pack.builtin) append("安装后占用约 ${pack.diskMb} MB。")
            append(pack.note)
        }
        card.addView(small(fine), LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        return card
    }

    // ------------------------------------------------------------------ imported voices

    private fun renderImported(selected: String) {
        list.addView(title("导入的声音"), LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(22) })
        list.addView(small("可以导入自己找的离线声音：sherpa-onnx 打包的 VITS / Matcha / Kokoro / Kitten 声音（.tar.bz2、.tar.gz、.zip 压缩包都行，解压好的文件夹也行），" +
            "或者 Piper 的声音（.onnx 和 .onnx.json 两个文件一起选）。导入时会自动认出是哪种模型，只在手机上运行，不会上传。"),
            LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(4) })
        for (pack in CustomVoices.list(this)) list.addView(card(pack, selected), cardParams())

        when (val st = VoiceDownloads.state(CustomVoices.JOB)) {
            is VoiceDownloads.State.Running -> {
                val box = LinearLayout(this).apply {
                    orientation = LinearLayout.VERTICAL
                    setPadding(dp(14), dp(12), dp(14), dp(12))
                    background = GradientDrawable().apply { cornerRadius = dp(14).toFloat(); setColor(Color.WHITE); setStroke(dp(1), line) }
                }
                box.addView(TextView(this).apply { text = "正在导入…"; textSize = 15f; setTypeface(typeface, Typeface.BOLD); setTextColor(ink) })
                box.addView(ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
                    max = 1000
                    isIndeterminate = st.total <= 0 || st.phase != "读取中"
                    progress = if (st.total > 0) (st.done * 1000 / st.total).toInt() else 0
                }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
                box.addView(small(st.phase + if (st.total > 0) "  ${st.done / 1_048_576} / ${st.total / 1_048_576} MB" else if (st.done > 0) "  ${st.done / 1_048_576} MB" else ""))
                box.addView(outlineButton("取消") { CustomVoices.cancel() }, LinearLayout.LayoutParams(MATCH_PARENT, dp(38)).apply { topMargin = dp(8) })
                list.addView(box, cardParams())
                return
            }
            is VoiceDownloads.State.Failed -> {
                list.addView(small("没导入成功：${st.message}").apply { setTextColor(accent) },
                    LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(10) })
            }
            else -> {}
        }
        val row = LinearLayout(this)
        row.addView(filledButton("导入压缩包或文件") { pickFiles() }, LinearLayout.LayoutParams(0, dp(40), 1.3f).apply { rightMargin = dp(6) })
        row.addView(outlineButton("导入文件夹") { pickFolder() }, LinearLayout.LayoutParams(0, dp(40), 1f))
        list.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(10) })
        list.addView(TextView(this).apply {
            text = "去哪里找声音？"
            textSize = 13f
            setTextColor(accent)
            setPadding(0, dp(8), 0, dp(4))
            setOnClickListener { showWhereToFind() }
        })
    }

    private fun showWhereToFind() {
        AlertDialog.Builder(this)
            .setTitle("去哪里找声音")
            .setMessage(
                "• sherpa-onnx 的语音模型：在 GitHub 搜 k2-fsa/sherpa-onnx，Releases 里的 tts-models 有上百个现成的压缩包（vits-…、matcha-…、kokoro-…、kitten-…），下载后直接导入。\n\n" +
                "• Piper 的声音：在 Hugging Face 搜 rhasspy/piper-voices，每个声音下载 .onnx 和 .onnx.json 两个文件，一起选上导入。中文和英文的直接能用；其他语言建议用 sherpa-onnx 打包好的 vits-piper-… 版本（里面带发音数据）。\n\n" +
                "• Matcha 模型还要一个声码器（比如 vocos-22khz-univ.onnx，在 sherpa-onnx 的 vocoder-models 里），和模型压缩包一起选。\n\n" +
                "• 用 GPT-SoVITS、CosyVoice 这类需要参考录音的“克隆声音”模型，或者 .pth / .ckpt 训练文件，手机上用不了。\n\n" +
                "• 声音模型都有各自的使用许可，自己用没问题；公开发布或商用前请看清楚。小一点（几十 MB）的模型反应更快，几百 MB 的大模型在手机上可能要等好几秒才开口。"
            )
            .setPositiveButton("知道了", null)
            .show()
    }

    private fun pickFiles() {
        if (CustomVoices.running) return
        val i = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "*/*"
            putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION)
        }
        try {
            startActivityForResult(i, REQ_FILES)
        } catch (e: ActivityNotFoundException) {
            Toast.makeText(this, "这台手机没有文件选择器", Toast.LENGTH_LONG).show()
        }
    }

    private fun pickFolder() {
        if (CustomVoices.running) return
        val i = Intent(Intent.ACTION_OPEN_DOCUMENT_TREE).apply {
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION)
        }
        try {
            startActivityForResult(i, REQ_FOLDER)
        } catch (e: ActivityNotFoundException) {
            Toast.makeText(this, "这台手机不支持选择文件夹，可以把文件夹里的文件全选后用“导入压缩包或文件”", Toast.LENGTH_LONG).show()
        }
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode != RESULT_OK || data == null) return
        val uris = when (requestCode) {
            REQ_FILES -> data.clipData?.let { clip -> List(clip.itemCount) { clip.getItemAt(it).uri } } ?: listOfNotNull(data.data)
            REQ_FOLDER -> listOfNotNull(data.data)
            else -> return
        }
        if (uris.isEmpty()) return
        val folder = requestCode == REQ_FOLDER
        val cr = contentResolver
        // keep reading rights for the whole import, even if this screen goes away meanwhile
        val held = uris.filter { u ->
            try { cr.takePersistableUriPermission(u, Intent.FLAG_GRANT_READ_URI_PERMISSION); true } catch (e: Exception) { false }
        }
        CustomVoices.start(this, collect = {
            if (folder) folderFiles(cr, uris[0]) else uris.map { picked(cr, it) }
        }, done = {
            held.forEach { u -> try { cr.releasePersistableUriPermission(u, Intent.FLAG_GRANT_READ_URI_PERMISSION) } catch (_: Exception) {} }
        })
        renderPacks()
    }

    private fun picked(cr: ContentResolver, uri: Uri): CustomVoices.Picked {
        var name = uri.lastPathSegment?.substringAfterLast('/') ?: "file"
        var size = -1L
        try {
            cr.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE), null, null, null)?.use { c ->
                if (c.moveToFirst()) {
                    c.getString(0)?.let { name = it }
                    if (!c.isNull(1)) size = c.getLong(1)
                }
            }
        } catch (_: Exception) {
        }
        return CustomVoices.Picked(name, size) { cr.openInputStream(uri) ?: throw IOException("打不开「$name」") }
    }

    /** Every file below a picked folder, with paths relative to (and including) the folder's name. */
    private fun folderFiles(cr: ContentResolver, tree: Uri): List<CustomVoices.Picked> {
        val rootId = DocumentsContract.getTreeDocumentId(tree)
        var rootName = "folder"
        try {
            cr.query(DocumentsContract.buildDocumentUriUsingTree(tree, rootId), arrayOf(DocumentsContract.Document.COLUMN_DISPLAY_NAME), null, null, null)?.use { c ->
                if (c.moveToFirst()) c.getString(0)?.let { rootName = it }
            }
        } catch (_: Exception) {
        }
        val out = ArrayList<CustomVoices.Picked>()
        fun walk(docId: String, prefix: String, depth: Int) {
            if (depth > 8) return
            val children = DocumentsContract.buildChildDocumentsUriUsingTree(tree, docId)
            val cols = arrayOf(DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME,
                DocumentsContract.Document.COLUMN_MIME_TYPE, DocumentsContract.Document.COLUMN_SIZE)
            cr.query(children, cols, null, null, null)?.use { c ->
                while (c.moveToNext()) {
                    val id = c.getString(0) ?: continue
                    val name = c.getString(1) ?: continue
                    if (c.getString(2) == DocumentsContract.Document.MIME_TYPE_DIR) {
                        walk(id, "$prefix$name/", depth + 1)
                    } else {
                        if (out.size >= 20_000) throw CustomVoices.Problem("文件夹里的文件太多了，不像是一个语音包")
                        val size = if (c.isNull(3)) -1L else c.getLong(3)
                        val uri = DocumentsContract.buildDocumentUriUsingTree(tree, id)
                        out += CustomVoices.Picked("$prefix$name", size) { cr.openInputStream(uri) ?: throw IOException("打不开「$name」") }
                    }
                }
            }
        }
        walk(rootId, "$rootName/", 0)
        if (out.isEmpty()) throw CustomVoices.Problem("这个文件夹是空的（或者读不到里面的文件）")
        return out
    }

    /** Just imported: name it, and maybe start using it. */
    private fun greet(id: String) {
        val pack = VoicePacks.find(this, id) ?: return
        askName(pack, "导入好了", "${pack.blurb}\n占用约 ${pack.diskMb} MB。给它起个名字吧：")
    }

    private fun askName(pack: VoicePack, title: String, message: String?) {
        val input = EditText(this).apply {
            setText(pack.name)
            setSelection(text.length)
            isSingleLine = true
            hint = "名字"
        }
        val box = LinearLayout(this).apply { setPadding(dp(20), dp(4), dp(20), 0); addView(input, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT)) }
        val save = {
            try { CustomVoices.rename(this, pack.id, input.text.toString()) } catch (_: Exception) {}
            renderPacks()
        }
        val b = AlertDialog.Builder(this).setTitle(title).setView(box)
        if (message != null) b.setMessage(message)
        if (message != null && VoiceSettings.packId(this) != pack.id) {
            b.setPositiveButton("用这个声音") { _, _ -> save(); VoicePacks.find(this, pack.id)?.let { use(it) } }
            b.setNegativeButton("先放着") { _, _ -> save() }
        } else {
            b.setPositiveButton("好") { _, _ -> save() }
            b.setNegativeButton("取消", null)
        }
        b.show()
    }

    /** Speaks a line with an imported voice, without falling back to 华燕; with [revertTo], switches back there if it fails. */
    private fun tryOut(pack: VoicePack, revertTo: String?) {
        stopSample()
        CustomVoices.loadingMarker(this, pack.id).delete()   // asked for by hand: try it again even if it crashed before
        val token = ++tryToken
        notes[pack.id] = "正在加载…（大模型要等几秒）" to false
        renderPacks()
        val started = System.currentTimeMillis()
        val choice = VoiceChoice(pack.id, VoiceSettings.sid(this, pack), VoiceSettings.speed(this) * pack.baseSpeed)
        VoiceClient.speak(this, VoiceClient.testLines(this), onSentence = { i, _ ->
            if (i == 0 && token == tryToken && !isDestroyed) {
                notes[pack.id] = "正在朗读（加载用了 ${(System.currentTimeMillis() - started) / 100 / 10.0} 秒）" to false
                renderPacks()
            }
        }, onDone = { ok ->
            if (token == tryToken && !isDestroyed) {
                if (ok) {
                    notes[pack.id] = ("读完了。" + if (revertTo != null) "已经换上这个声音。" else "") to false
                } else {
                    val why = VoiceClient.lastError ?: "未知原因"
                    var text = "没能出声：$why"
                    if (revertTo != null && VoiceSettings.packId(this) == pack.id) {
                        VoiceSettings.setPack(this, revertTo)
                        text += "\n先换回了原来的声音。"
                    }
                    notes[pack.id] = text to true
                }
                renderPacks()
            }
        }, choice = choice, strict = true)
    }

    private fun renderSpeakers() {
        val pack = VoicePacks.find(this, VoiceSettings.packId(this))
        speakerRow.removeAllViews()
        if (pack == null || pack.speakers.isEmpty()) {
            speakerBox.visibility = View.GONE
            return
        }
        speakerBox.visibility = View.VISIBLE
        val current = VoiceSettings.sid(this, pack)
        speakerHint.text = if (pack.id == "kokoro") "从左到右声音由高到低。换了声线后点下面的“试读”听听；第一次用这个声音要先加载几秒。"
            else "换了声线后点下面的“试读”听听。"
        val many = pack.speakers.size > 16
        speakerScroll.visibility = if (many) View.GONE else View.VISIBLE
        speakerSeek.visibility = if (many) View.VISIBLE else View.GONE
        speakerSeekLabel.visibility = speakerSeek.visibility
        if (many) {
            fun label(sid: Int) {
                speakerSeekLabel.text = "第 ${sid + 1} 个，共 ${pack.speakers.size} 个" +
                    (pack.speakers.getOrNull(sid)?.label?.takeIf { !it.endsWith(" 号") }?.let { "（$it）" } ?: "")
            }
            speakerSeek.setOnSeekBarChangeListener(null)
            speakerSeek.max = pack.speakers.size - 1
            speakerSeek.progress = current
            label(current)
            speakerSeek.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(s: SeekBar, p: Int, fromUser: Boolean) {
                    label(p)
                    if (fromUser) VoiceSettings.setSid(this@VoicePacksActivity, pack, p)
                }
                override fun onStartTrackingTouch(s: SeekBar) {}
                override fun onStopTrackingTouch(s: SeekBar) {}
            })
            return
        }
        for (s in pack.speakers) {
            val on = s.sid == current
            speakerRow.addView(Button(this).apply {
                text = s.label
                isAllCaps = false
                textSize = 13f
                minWidth = 0
                minimumWidth = 0
                minHeight = dp(34)
                minimumHeight = dp(34)
                setPadding(dp(12), 0, dp(12), 0)
                setTextColor(if (on) Color.WHITE else ink)
                background = GradientDrawable().apply {
                    cornerRadius = dp(17).toFloat()
                    setColor(if (on) accent else Color.WHITE)
                    setStroke(dp(1), if (on) accent else line)
                }
                setOnClickListener {
                    VoiceSettings.setSid(this@VoicePacksActivity, pack, s.sid)
                    renderSpeakers()
                }
            }, LinearLayout.LayoutParams(WRAP_CONTENT, dp(34)).apply { rightMargin = dp(6) })
        }
    }

    private fun use(pack: VoicePack) {
        val previous = VoiceSettings.packId(this)
        VoiceSettings.setPack(this, pack.id)
        Pairing.clearPending(this)   // picked by hand: don't switch away when another download finishes
        if (pack.custom) {
            // an imported voice may not load at all: try it right away, and go back if it stays silent
            tryStatus.text = "已换成「${pack.name}」"
            tryOut(pack, previous)
            return
        }
        VoiceClient.prepare(this)   // load it now, so her next sentence starts quickly
        tryStatus.text = "已换成「${pack.name}」" + if (pack.heavy) "，第一次加载要多等几秒" else ""
        renderPacks()
    }

    private fun confirmDelete(pack: VoicePack) {
        AlertDialog.Builder(this)
            .setTitle("删除「${pack.name}」？")
            .setMessage("会释放约 ${pack.diskMb} MB 空间，" + (if (pack.custom) "以后想用要重新导入。" else "以后想用可以再下载。") +
                if (VoiceSettings.packId(this) == pack.id) "\n删除后改用内置的华燕。" else "")
            .setPositiveButton("删除") { _, _ ->
                VoicePacks.delete(this, pack)
                VoiceDownloads.set(pack.id, VoiceDownloads.State.Idle)
                notes.remove(pack.id)
                renderPacks()
            }
            .setNegativeButton("取消", null)
            .show()
    }

    // ------------------------------------------------------------------ listening

    /** Plays the bundled sample, so a voice can be heard before downloading it. */
    private fun playSample(pack: VoicePack) {
        stopSample()
        VoiceClient.stop()
        try {
            val fd = assets.openFd("voice-samples/${pack.id}.m4a")
            player = MediaPlayer().apply {
                setDataSource(fd.fileDescriptor, fd.startOffset, fd.length)
                fd.close()
                setOnCompletionListener { stopSample() }
                prepare()
                start()
            }
        } catch (e: Exception) {
            tryStatus.text = "样音播放失败：${e.message ?: e.javaClass.simpleName}"
        }
    }

    private fun stopSample() {
        player?.let {
            try { it.stop() } catch (_: Exception) {}
            it.release()
        }
        player = null
    }

    private fun tryVoice() {
        stopSample()
        val pack = VoicePacks.find(this, VoiceSettings.packId(this)) ?: return
        tryStatus.text = "正在准备「${pack.name}」……"
        val started = System.currentTimeMillis()
        VoiceClient.speak(this, VoiceClient.testLines(this), onSentence = { i, _ ->
            if (i == 0) tryStatus.text = "正在朗读（准备用了 ${(System.currentTimeMillis() - started) / 100 / 10.0} 秒）"
        }, onDone = { ok ->
            if (!isDestroyed) tryStatus.text = if (ok) "读完了" else "没能播放：${VoiceClient.lastError ?: "未知原因"}"
        })
    }

    // ------------------------------------------------------------------ small views

    private fun title(t: String) = TextView(this).apply {
        text = t
        textSize = 17f
        setTypeface(typeface, Typeface.BOLD)
        setTextColor(ink)
    }

    private fun small(t: String) = TextView(this).apply {
        text = t
        textSize = 12f
        setTextColor(muted)
        setLineSpacing(dp(2).toFloat(), 1f)
    }

    private fun outlineButton(label: String, onClick: () -> Unit) = Button(this).apply {
        text = label
        isAllCaps = false
        textSize = 14f
        setTextColor(accent)
        minHeight = 0
        minimumHeight = 0
        background = GradientDrawable().apply { cornerRadius = dp(19).toFloat(); setStroke(dp(1), accent); setColor(Color.TRANSPARENT) }
        setOnClickListener { onClick() }
    }

    private fun filledButton(label: String, onClick: () -> Unit) = Button(this).apply {
        text = label
        isAllCaps = false
        textSize = 14f
        setTextColor(Color.WHITE)
        minHeight = 0
        minimumHeight = 0
        background = GradientDrawable().apply { cornerRadius = dp(19).toFloat(); setColor(accent) }
        setOnClickListener { onClick() }
    }
}
