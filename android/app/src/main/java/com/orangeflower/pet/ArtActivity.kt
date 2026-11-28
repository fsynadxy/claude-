package com.orangeflower.pet

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.os.SystemClock
import android.view.GestureDetector
import android.view.Gravity
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/** Full illustration of a look: pinch to zoom, drag to look around. */
class ArtActivity : Activity() {

    private val paper = Color.parseColor("#FFF9F3")
    private val ink = Color.parseColor("#3B2620")
    private val muted = Color.parseColor("#7A665B")
    private lateinit var hint: TextView
    private var taps = 0
    private var lastTap = 0L

    private fun dp(v: Int) = (v * resources.displayMetrics.density).roundToInt()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = paper
        window.navigationBarColor = paper
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
        val skin = Skins.find(this, intent.getStringExtra(EXTRA_SKIN))
        val path = skin?.art
        val bmp = path?.let { p -> try { assets.open(p).use { BitmapFactory.decodeStream(it) } } catch (e: Exception) { null } }
        if (skin == null || bmp == null) { finish(); return }

        val root = FrameLayout(this).apply { setBackgroundColor(paper) }
        val art = ZoomView(this, bmp) { onTap(skin) }
        root.addView(art, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT))
        val label = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(dp(18), dp(10), dp(18), dp(10))
            background = GradientDrawable().apply { cornerRadius = dp(18).toFloat(); setColor(Color.argb(225, 255, 249, 243)) }
        }
        label.addView(TextView(this).apply {
            text = skin.name
            textSize = 18f
            setTypeface(typeface, Typeface.BOLD)
            setTextColor(ink)
            gravity = Gravity.CENTER
        })
        hint = TextView(this).apply {
            text = "双指缩放 · 拖动查看"
            textSize = 12f
            setTextColor(muted)
            gravity = Gravity.CENTER
        }
        label.addView(hint)
        root.addView(label, FrameLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT, Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL).apply {
            bottomMargin = dp(28)
        })
        setContentView(root.apply { fitsSystemWindows = true })
    }

    private fun onTap(skin: Skin) {
        if (skin.id != DRAFTS_SKIN) return
        val now = SystemClock.uptimeMillis()
        taps = if (now - lastTap < 700) taps + 1 else 1
        lastTap = now
        when (taps) {
            3 -> hint.text = "……？"
            4 -> hint.text = "再点一下？"
            5 -> {
                taps = 0
                hint.text = "双指缩放 · 拖动查看"
                startActivity(Intent(this, DraftsActivity::class.java))
            }
        }
    }

    /** A picture that fits the screen and can be pinched up to 4x and dragged around. */
    @SuppressLint("ViewConstructor", "ClickableViewAccessibility")
    private class ZoomView(c: Context, private val bmp: Bitmap, private val tapped: () -> Unit) : View(c) {
        private val m = Matrix()
        private val paint = Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG)
        private var base = 1f
        private var zoom = 1f
        private var tx = 0f
        private var ty = 0f

        private val scaler = ScaleGestureDetector(c, object : ScaleGestureDetector.SimpleOnScaleGestureListener() {
            override fun onScale(d: ScaleGestureDetector): Boolean {
                val old = zoom
                zoom = (zoom * d.scaleFactor).coerceIn(1f, 4f)
                val k = zoom / old
                tx = d.focusX - (d.focusX - tx) * k
                ty = d.focusY - (d.focusY - ty) * k
                clampAndDraw()
                return true
            }
        })
        private val gestures = GestureDetector(c, object : GestureDetector.SimpleOnGestureListener() {
            override fun onDown(e: MotionEvent) = true
            override fun onScroll(e1: MotionEvent?, e2: MotionEvent, dx: Float, dy: Float): Boolean {
                tx -= dx; ty -= dy; clampAndDraw(); return true
            }
            override fun onSingleTapUp(e: MotionEvent): Boolean { tapped(); return true }
        })

        override fun onSizeChanged(w: Int, h: Int, ow: Int, oh: Int) {
            base = min(w.toFloat() / bmp.width, h.toFloat() / bmp.height)
            zoom = 1f
            tx = (w - bmp.width * base) / 2f
            ty = (h - bmp.height * base) / 2f
            clampAndDraw()
        }

        private fun clampAndDraw() {
            val s = base * zoom
            val bw = bmp.width * s
            val bh = bmp.height * s
            tx = if (bw <= width) (width - bw) / 2f else tx.coerceIn(width - bw, 0f)
            ty = if (bh <= height) (height - bh) / 2f else ty.coerceIn(height - bh, 0f)
            m.reset(); m.postScale(s, s); m.postTranslate(tx, ty)
            invalidate()
        }

        override fun onTouchEvent(e: MotionEvent): Boolean {
            scaler.onTouchEvent(e)
            if (!scaler.isInProgress) gestures.onTouchEvent(e)
            return true
        }

        override fun onDraw(canvas: Canvas) {
            canvas.drawBitmap(bmp, m, paint)
        }
    }

    companion object {
        const val EXTRA_SKIN = "skin"
        private const val DRAFTS_SKIN = "whitedress"
    }
}
