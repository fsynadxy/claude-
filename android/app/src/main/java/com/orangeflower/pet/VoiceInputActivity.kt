package com.orangeflower.pet

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import kotlin.math.roundToInt

/**
 * Speak instead of typing. Records until you stop talking (or tap "说完了"), recognises offline,
 * then lets you fix the text before sending. Opened from the chat panel (the text goes back into
 * its input box) or from the bubble above her (the text is sent to her directly).
 */
class VoiceInputActivity : Activity() {

    private lateinit var panel: LinearLayout
    private lateinit var title: TextView
    private lateinit var hint: TextView
    private lateinit var meter: Meter
    private lateinit var edit: EditText
    private lateinit var buttons: LinearLayout
    private var recorder: Listen.Recorder? = null
    private var cancelled = false

    private val ink = Color.parseColor("#3B2620")
    private val muted = Color.parseColor("#7A665B")
    private val accent = Color.parseColor("#C9561C")
    private val paper = Color.parseColor("#FFF9F3")

    private val toPet get() = intent.getBooleanExtra(EXTRA_TO_PET, false)

    private fun dp(v: Int) = (v * resources.displayMetrics.density).roundToInt()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) window.setDecorFitsSystemWindows(false)
        val root = FrameLayout(this).apply { setOnClickListener { cancel() } }
        panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            isClickable = true
            setPadding(dp(20), dp(18), dp(20), dp(24))
            background = GradientDrawable().apply {
                setColor(paper)
                val r = dp(20).toFloat()
                cornerRadii = floatArrayOf(r, r, r, r, 0f, 0f, 0f, 0f)
            }
        }
        title = TextView(this).apply { textSize = 17f; setTypeface(typeface, Typeface.BOLD); setTextColor(ink); gravity = Gravity.CENTER }
        hint = TextView(this).apply { textSize = 13f; setTextColor(muted); gravity = Gravity.CENTER }
        meter = Meter(this)
        edit = EditText(this).apply {
            textSize = 16f
            setTextColor(ink)
            visibility = View.GONE
            background = GradientDrawable().apply { cornerRadius = dp(14).toFloat(); setColor(Color.WHITE); setStroke(dp(1), Color.parseColor("#E6D8CC")) }
            setPadding(dp(14), dp(10), dp(14), dp(10))
        }
        buttons = LinearLayout(this).apply { gravity = Gravity.CENTER }
        panel.addView(title, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        panel.addView(meter, LinearLayout.LayoutParams(dp(110), dp(110)).apply { topMargin = dp(10) })
        panel.addView(edit, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(10) })
        panel.addView(hint, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        panel.addView(buttons, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(14) })
        root.addView(panel, FrameLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT, Gravity.BOTTOM))
        root.setOnApplyWindowInsetsListener { _, insets ->
            @Suppress("DEPRECATION")
            val bottom = insets.systemWindowInsetBottom
            panel.setPadding(dp(20), dp(18), dp(20), dp(24) + bottom)
            insets
        }
        setContentView(root)
        begin()
    }

    private fun begin() {
        if (!Listen.isReady(this)) {
            showMessage("还没有语音识别模型", "第一次用要先下载一次（约 155 MB），之后完全离线识别，录音不会上传。",
                "去下载" to { startActivity(Intent(this, VoicePacksActivity::class.java)); finish() })
            return
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), REQ_MIC)
            return
        }
        listen()
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != REQ_MIC) return
        if (grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) listen()
        else showMessage("没有麦克风权限", "需要允许使用麦克风才能听你说话。可以在系统设置里给 Clau娘 打开麦克风权限。")
    }

    private fun listen() {
        Listen.warmUp(this)
        cancelled = false
        edit.visibility = View.GONE
        meter.visibility = View.VISIBLE
        meter.level = 0f
        title.text = "我在听，说吧"
        hint.text = "说完停一下会自动结束，也可以点“说完了”"
        setButtons("说完了" to { recorder?.stop() }, "取消" to { cancel() })
        val r = Listen.Recorder(level = { meter.level = it }, finished = { samples -> onRecorded(samples) })
        recorder = r
        if (!r.start()) showMessage("麦克风打不开", "可能被别的应用占用了，等一下再试试。")
    }

    private fun onRecorded(samples: FloatArray) {
        recorder = null
        if (cancelled || isDestroyed) return
        if (samples.size < Listen.RATE / 2) { listen(); return }
        meter.level = 0f
        title.text = "正在识别……"
        hint.text = "第一次识别要先加载模型，会慢一点"
        setButtons("取消" to { cancel() })
        Listen.recognize(this, samples) { result ->
            if (cancelled || isDestroyed) return@recognize
            result.onSuccess { text ->
                if (text.isBlank()) {
                    showMessage("没听清", "再说一次吧，离手机近一点会更清楚。", "重说" to { listen() })
                } else {
                    showResult(text)
                }
            }.onFailure { e -> showMessage("识别失败", e.message ?: e.javaClass.simpleName, "重说" to { listen() }) }
        }
    }

    private fun showResult(text: String) {
        title.text = "听到的是"
        meter.visibility = View.GONE
        edit.visibility = View.VISIBLE
        edit.setText(text)
        edit.setSelection(text.length)
        hint.text = "可以先改一改再发送"
        setButtons(
            (if (toPet) "发给她" else "放进输入框") to { send() },
            "重说" to { listen() },
            "取消" to { cancel() },
        )
    }

    private fun send() {
        val text = edit.text.toString().trim()
        if (text.isEmpty()) return
        if (toPet) {
            PetService.chat(text)
        } else {
            setResult(RESULT_OK, Intent().putExtra(EXTRA_TEXT, text))
        }
        finish()
    }

    private fun showMessage(t: String, h: String, action: Pair<String, () -> Unit>? = null) {
        recorder?.stop()
        title.text = t
        hint.text = h
        meter.visibility = View.GONE
        edit.visibility = View.GONE
        if (action != null) setButtons(action, "关闭" to { cancel() }) else setButtons("关闭" to { cancel() })
    }

    private fun setButtons(vararg items: Pair<String, () -> Unit>) {
        buttons.removeAllViews()
        items.forEachIndexed { i, (label, onClick) ->
            buttons.addView(Button(this).apply {
                text = label
                isAllCaps = false
                textSize = 14f
                minHeight = 0
                minimumHeight = 0
                setTextColor(if (i == 0) Color.WHITE else accent)
                background = GradientDrawable().apply {
                    cornerRadius = dp(20).toFloat()
                    if (i == 0) setColor(accent) else { setColor(Color.TRANSPARENT); setStroke(dp(1), accent) }
                }
                setOnClickListener { onClick() }
            }, LinearLayout.LayoutParams(0, dp(42), 1f).apply { if (i > 0) leftMargin = dp(8) })
        }
    }

    private fun cancel() {
        cancelled = true
        recorder?.stop()
        finish()
    }

    override fun onStop() {
        super.onStop()
        // leaving the screen stops the microphone
        if (recorder?.isRunning == true) { cancelled = true; recorder?.stop(); finish() }
    }

    /** A pulsing microphone circle that follows the loudness. */
    private class Meter(c: Activity) : View(c) {
        var level = 0f
            set(v) { field = field * 0.5f + v * 0.5f; invalidate() }
        private val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#33C9561C") }
        private val dot = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#C9561C") }
        private val icon = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE; textAlign = Paint.Align.CENTER }
        override fun onDraw(canvas: Canvas) {
            val cx = width / 2f; val cy = height / 2f; val r = minOf(cx, cy)
            canvas.drawCircle(cx, cy, r * (0.62f + 0.38f * level), ring)
            canvas.drawCircle(cx, cy, r * 0.55f, dot)
            icon.textSize = r * 0.55f
            canvas.drawText("🎤", cx, cy + icon.textSize * 0.35f, icon)
        }
    }

    companion object {
        const val EXTRA_TO_PET = "to_pet"
        const val EXTRA_TEXT = "text"
        private const val REQ_MIC = 7
    }
}
