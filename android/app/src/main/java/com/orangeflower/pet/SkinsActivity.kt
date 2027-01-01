package com.orangeflower.pet

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.OpenableColumns
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import kotlin.concurrent.thread
import kotlin.math.roundToInt

/** Choose how she looks; import a picture or a frame pack; export a built-in look as a template. */
class SkinsActivity : Activity() {

    private val ink = Color.parseColor("#3B2620")
    private val muted = Color.parseColor("#7A665B")
    private val accent = Color.parseColor("#C9561C")
    private val paper = Color.parseColor("#FFF9F3")
    private val line = Color.parseColor("#E6D8CC")
    private val main = Handler(Looper.getMainLooper())

    private lateinit var list: LinearLayout
    private lateinit var status: TextView
    private var exportSkin: Skin? = null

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
        root.addView(title("形象", 22f))
        root.addView(small("选一个她在桌面上的样子。选中后马上生效，聊天记录都还在。"),
            LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        root.addView(Switch(this).apply {
            text = "换形象时，一起换上搭配的角色卡和声音"
            textSize = 14f
            setTextColor(ink)
            isChecked = Pairing.enabled(this@SkinsActivity)
            setOnCheckedChangeListener { _, on -> Pairing.setEnabled(this@SkinsActivity, on) }
        }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(10) })
        root.addView(small("Claude 搭配华燕，Claudette 搭配 Melo，Claurie 搭配她自己的声音，角色卡也各用各的。之后在角色卡或语音包里换成别的，也会记住：下次换回这个形象时，用的还是你选的那套。"),
            LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(2) })
        list = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        root.addView(list, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })

        // ---- import
        root.addView(title("导入自己的形象", 17f), LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(24) })
        val row = LinearLayout(this)
        row.addView(outlineButton("导入一张图片") { pick(REQ_IMAGE, arrayOf("image/*")) },
            LinearLayout.LayoutParams(0, dp(42), 1f).apply { rightMargin = dp(8) })
        row.addView(outlineButton("导入素材包 .zip") {
            pick(REQ_ZIP, arrayOf("application/zip", "application/x-zip-compressed", "application/octet-stream"))
        }, LinearLayout.LayoutParams(0, dp(42), 1f))
        root.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        status = small("")
        root.addView(status, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })

        // ---- tutorial
        root.addView(title("简易教程", 17f), LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(24) })
        root.addView(TextView(this).apply {
            text = TUTORIAL
            textSize = 13f
            setTextColor(ink)
            setLineSpacing(dp(3).toFloat(), 1f)
        }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        root.addView(TextView(this).apply {
            text = Skins.ANIMS.joinToString("\n") { (name, what) -> "$name　$what" }
            textSize = 12f
            typeface = Typeface.MONOSPACE
            setTextColor(muted)
            setLineSpacing(dp(2).toFloat(), 1f)
            setPadding(dp(12), dp(10), dp(12), dp(10))
            background = GradientDrawable().apply { cornerRadius = dp(10).toFloat(); setColor(Color.WHITE); setStroke(dp(1), line) }
        }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        root.addView(small("想看看现成的素材包长什么样，可以把内置形象导出来当模板，照着替换图片再导入。"),
            LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(10) })
        val exportRow = LinearLayout(this)
        Skins.all(this).filter { it.builtin }.forEachIndexed { i, skin ->
            exportRow.addView(outlineButton("导出 ${skin.name}") { export(skin) },
                LinearLayout.LayoutParams(0, dp(42), 1f).apply { if (i > 0) leftMargin = dp(8) })
        }
        root.addView(exportRow, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })

        setContentView(ScrollView(this).apply { setBackgroundColor(paper); fitsSystemWindows = true; addView(root) })
    }

    override fun onResume() {
        super.onResume()
        render()
    }

    private fun render() {
        list.removeAllViews()
        val active = Skins.active(this).id
        for (skin in Skins.all(this)) {
            val inUse = skin.id == active
            val card = LinearLayout(this).apply {
                gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(10), dp(10), dp(12), dp(10))
                background = GradientDrawable().apply {
                    cornerRadius = dp(14).toFloat()
                    setColor(Color.WHITE)
                    setStroke(dp(if (inUse) 2 else 1), if (inUse) accent else line)
                }
                setOnClickListener { if (!inUse) use(skin) }
            }
            val preview = ImageView(this).apply {
                skin.frameStream(this@SkinsActivity, "idle_01")?.use { s ->
                    setImageBitmap(BitmapFactory.decodeStream(s, null, BitmapFactory.Options().apply { inSampleSize = 2 }))
                }
                scaleType = ImageView.ScaleType.FIT_CENTER
            }
            card.addView(preview, LinearLayout.LayoutParams(dp(80), dp(100)))
            val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(10), 0, 0, 0) }
            col.addView(TextView(this).apply {
                text = skin.name + if (inUse) "　·　正在使用" else ""
                textSize = 16f
                setTypeface(typeface, Typeface.BOLD)
                setTextColor(if (inUse) accent else ink)
            })
            col.addView(small(skin.blurb + if (!skin.builtin) "（${Skins.counts(this, skin).size} 种动作，其余用待机图代替）" else ""))
            val buttons = LinearLayout(this)
            if (!inUse) buttons.addView(filledButton("使用") { use(skin) }, LinearLayout.LayoutParams(WRAP_CONTENT, dp(34)).apply { rightMargin = dp(6) })
            if (skin.art != null) buttons.addView(outlineButton("立绘") {
                startActivity(Intent(this, ArtActivity::class.java).putExtra(ArtActivity.EXTRA_SKIN, skin.id))
            }, LinearLayout.LayoutParams(WRAP_CONTENT, dp(34)).apply { rightMargin = dp(6) })
            if (!skin.builtin) {
                buttons.addView(outlineButton("改名") { rename(skin) }, LinearLayout.LayoutParams(WRAP_CONTENT, dp(34)).apply { rightMargin = dp(6) })
                buttons.addView(outlineButton("删除") { confirmDelete(skin) }, LinearLayout.LayoutParams(WRAP_CONTENT, dp(34)))
            }
            if (buttons.childCount > 0) col.addView(buttons, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
            if (skin.classicDir != null) col.addView(Switch(this).apply {
                text = "用旧版画风"
                textSize = 13f
                setTextColor(muted)
                isChecked = Skins.isClassic(this@SkinsActivity, skin)
                setOnCheckedChangeListener { _, on -> setClassic(skin, on) }
            }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
            card.addView(col, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            list.addView(card, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(10) })
        }
    }

    /** Old or new drawing of the same look; she changes on screen right away if it is the one in use. */
    private fun setClassic(skin: Skin, on: Boolean) {
        Skins.setClassic(this, skin, on)
        if (PetService.running && Skins.active(this).id == skin.id) {
            startService(Intent(this, PetService::class.java).setAction(PetService.ACTION_SKIN))
        }
        main.post { if (!isDestroyed) render() }   // after the switch has finished its own touch handling
    }

    private fun use(skin: Skin) {
        val out = Pairing.switchLook(this, skin)
        if (PetService.running) startService(Intent(this, PetService::class.java).setAction(PetService.ACTION_SKIN))
        render()
        if (!out.changed) return
        val parts = listOfNotNull(
            out.card?.let { "角色卡换成「${it.name}」" },
            out.voice?.let { "声音换成${it.name}" },
        )
        if (parts.isNotEmpty()) {
            Toast.makeText(this, parts.joinToString("，") + "。想换回来可以去角色卡或语音包里改。", Toast.LENGTH_LONG).show()
        }
        out.waitingFor?.let { askVoice(skin, it) }
    }

    /** The look's voice is not downloaded yet: it switches over once it is; offer to fetch it now if nothing is fetching it. */
    private fun askVoice(skin: Skin, pack: VoicePack) {
        val st = VoiceDownloads.state(pack.id)
        if (st is VoiceDownloads.State.Running || st is VoiceDownloads.State.Queued) {
            Toast.makeText(this, "${pack.name}正在下载，下好后${skin.name}会自动换上这个声音。", Toast.LENGTH_LONG).show()
            return
        }
        AlertDialog.Builder(this)
            .setTitle("${skin.name} 的声音还没下载")
            .setMessage("${skin.name} 搭配的声音是${pack.name}（约 ${pack.downloadMb} MB）。现在下载吗？下好后会自动换上；在那之前先用现在的声音。")
            .setPositiveButton("下载") { _, _ -> VoiceDownloadService.start(this, pack.id) }
            .setNegativeButton("先不用", null)
            .show()
    }

    private fun rename(skin: Skin) {
        val field = EditText(this).apply { setText(skin.name); setSingleLine(true); setSelection(text.length) }
        AlertDialog.Builder(this)
            .setTitle("改个名字")
            .setView(FrameLayout(this).apply { setPadding(dp(20), dp(8), dp(20), 0); addView(field) })
            .setPositiveButton("好") { _, _ -> Skins.rename(this, skin, field.text.toString().ifBlank { skin.name }); render() }
            .setNegativeButton("取消", null)
            .show()
    }

    private fun confirmDelete(skin: Skin) {
        AlertDialog.Builder(this)
            .setTitle("删除「${skin.name}」？")
            .setMessage("导入的图片会从应用里删掉（你手机里的原文件不受影响）。")
            .setPositiveButton("删除") { _, _ ->
                val wasActive = Skins.active(this).id == skin.id
                Skins.delete(this, skin)
                if (wasActive && PetService.running) startService(Intent(this, PetService::class.java).setAction(PetService.ACTION_SKIN))
                render()
            }
            .setNegativeButton("取消", null)
            .show()
    }

    // ------------------------------------------------------------------ import / export

    private fun pick(req: Int, types: Array<String>) {
        val i = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = if (types.size == 1) types[0] else "*/*"
            if (types.size > 1) putExtra(Intent.EXTRA_MIME_TYPES, types)
        }
        try {
            startActivityForResult(i, req)
        } catch (e: Exception) {
            status.text = "这台手机上没有可以选文件的应用"
        }
    }

    private fun export(skin: Skin) {
        exportSkin = skin
        val i = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "application/zip"
            putExtra(Intent.EXTRA_TITLE, "${skin.name}-素材包模板.zip")
        }
        try {
            startActivityForResult(i, REQ_EXPORT)
        } catch (e: Exception) {
            status.text = "这台手机上没有可以保存文件的应用"
        }
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        val uri = data?.data
        if (resultCode != RESULT_OK || uri == null) return
        when (requestCode) {
            REQ_IMAGE, REQ_ZIP -> runImport(requestCode, uri)
            REQ_EXPORT -> exportSkin?.let { runExport(it, uri) }
        }
    }

    private fun displayName(uri: Uri): String = try {
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
            if (c.moveToFirst()) c.getString(0) else null
        }
    } catch (e: Exception) {
        null
    }?.substringBeforeLast('.')?.ifBlank { null } ?: "我的形象"

    private fun runImport(req: Int, uri: Uri) {
        status.text = "正在导入……"
        val name = displayName(uri)
        val app = applicationContext
        thread(name = "skin-import") {
            val result = runCatching {
                if (req == REQ_IMAGE) Skins.importImage(app, uri, name) else Skins.importZip(app, uri, name)
            }
            main.post {
                if (isDestroyed) return@post
                result.onSuccess { skin ->
                    status.text = "导入好了：「${skin.name}」，已经换上。"
                    use(skin)
                }.onFailure { e ->
                    status.text = "没导入成功：${e.message ?: e.javaClass.simpleName}"
                }
            }
        }
    }

    private fun runExport(chosen: Skin, uri: Uri) {
        status.text = "正在导出……"
        val app = applicationContext
        val skin = Skins.find(app, chosen.id) ?: chosen     // in the drawing that is switched on now
        thread(name = "skin-export") {
            val result = runCatching {
                val counts = Skins.counts(app, skin)
                contentResolver.openOutputStream(uri)?.use { out ->
                    ZipOutputStream(out.buffered()).use { zip ->
                        for ((anim, n) in counts) for (i in 1..n) {
                            val frame = "%s_%02d".format(java.util.Locale.US, anim, i)
                            skin.frameStream(app, frame)?.use { s ->
                                zip.putNextEntry(ZipEntry("$frame.webp")); s.copyTo(zip); zip.closeEntry()
                            }
                        }
                        zip.putNextEntry(ZipEntry("skin.json"))
                        zip.write(org.json.JSONObject().put("name", skin.name + "（改）").toString().toByteArray())
                        zip.closeEntry()
                    }
                } ?: error("无法写入")
            }
            main.post {
                if (!isDestroyed) status.text = result.fold({ "导出好了，可以在文件管理里找到这个 zip。" }, { "没导出成功：${it.message}" })
            }
        }
    }

    // ------------------------------------------------------------------ small views

    private fun title(t: String, size: Float) = TextView(this).apply {
        text = t
        textSize = size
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
        textSize = 13f
        setTextColor(accent)
        minHeight = 0
        minimumHeight = 0
        minWidth = 0
        minimumWidth = 0
        setPadding(dp(10), 0, dp(10), 0)
        isSingleLine = true
        background = GradientDrawable().apply { cornerRadius = dp(19).toFloat(); setStroke(dp(1), accent); setColor(Color.TRANSPARENT) }
        setOnClickListener { onClick() }
    }

    private fun filledButton(label: String, onClick: () -> Unit) = Button(this).apply {
        text = label
        isAllCaps = false
        textSize = 13f
        setTextColor(Color.WHITE)
        minHeight = 0
        minimumHeight = 0
        minWidth = 0
        minimumWidth = 0
        setPadding(dp(16), 0, dp(16), 0)
        background = GradientDrawable().apply { cornerRadius = dp(19).toFloat(); setColor(accent) }
        setOnClickListener { onClick() }
    }

    companion object {
        private const val REQ_IMAGE = 1
        private const val REQ_ZIP = 2
        private const val REQ_EXPORT = 3

        private val TUTORIAL = """
            方法一：一张图就够
            · 准备一张全身站立的人物图，最好是背景透明的 PNG；纯白或纯色背景的图片也行，会自动去掉背景。
            · 人物要完整、不要被裁掉，脚在图片下方。
            · 点“导入一张图片”选它就好。走路、被拎起来、开心等动作都会用这一张图，加上轻轻晃动、跳动的效果。

            方法二：做一个完整的素材包（.zip）
            · 每个动作画一组图，文件名写成“动作名_序号.png”，例如 idle_01.png、walk_01.png、walk_02.png……也可以用 .webp。
            · 所有图片的画布大小要一样（推荐 640×800），人物脚底踩在同一条线上：离图片底边大约 2.5%（640×800 时是 780 像素处）。
            · 走路、爬墙画成侧面、面朝左边，她往右走时会自动镜像。
            · 不需要每个动作都画，至少有 idle（待机）；没画的动作会用待机图代替。
            · 可以放一个 skin.json，写上 {"name": "名字"}。
            · 把这些图片直接压成一个 zip（不用套文件夹），点“导入素材包”。

            动作名一览：
        """.trimIndent()
    }
}
