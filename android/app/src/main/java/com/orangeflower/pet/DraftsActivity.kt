package com.orangeflower.pet

import android.app.Activity
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import kotlin.math.roundToInt

/** A quiet little room: the drafts Claudette went through before the final look. Static, just to look at. */
class DraftsActivity : Activity() {

    private val paper = Color.parseColor("#FFF9F3")
    private val ink = Color.parseColor("#3B2620")
    private val muted = Color.parseColor("#7A665B")
    private val accent = Color.parseColor("#C9561C")
    private val line = Color.parseColor("#E6D8CC")

    private fun dp(v: Int) = (v * resources.displayMetrics.density).roundToInt()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = paper
        window.navigationBarColor = paper
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(26), dp(20), dp(36))
            setBackgroundColor(paper)
        }
        root.addView(TextView(this).apply {
            text = "展示空间"
            textSize = 24f
            setTypeface(typeface, Typeface.BOLD)
            setTextColor(ink)
        })
        root.addView(TextView(this).apply {
            text = "找到这里啦。定稿之前，Claudette 一共改了五次，这里是那五版。"
            textSize = 13f
            setTextColor(muted)
            setLineSpacing(dp(2).toFloat(), 1f)
        }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })

        for ((file, title, note) in DRAFTS) {
            val card = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(dp(14), dp(14), dp(14), dp(14))
                background = GradientDrawable().apply {
                    cornerRadius = dp(16).toFloat()
                    setColor(Color.WHITE)
                    setStroke(dp(if (file == "final") 2 else 1), if (file == "final") accent else line)
                }
            }
            card.addView(TextView(this).apply {
                text = title
                textSize = 16f
                setTypeface(typeface, Typeface.BOLD)
                setTextColor(if (file == "final") accent else ink)
            })
            card.addView(ImageView(this).apply {
                try {
                    assets.open("art/drafts/$file.webp").use {
                        setImageBitmap(BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply { inSampleSize = 2 }))
                    }
                } catch (_: Exception) {
                }
                adjustViewBounds = true
                scaleType = ImageView.ScaleType.FIT_CENTER
            }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(10) })
            card.addView(TextView(this).apply {
                text = note
                textSize = 13f
                setTextColor(muted)
                setLineSpacing(dp(2).toFloat(), 1f)
            }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
            root.addView(card, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(16) })
        }
        setContentView(ScrollView(this).apply { setBackgroundColor(paper); fitsSystemWindows = true; addView(root) })
    }

    companion object {
        /** (file in assets/art/drafts, title, note) */
        val DRAFTS = listOf(
            Triple("draft_1", "第 1 版 · 太保守", "裙子整个合上、一点也不透，轻飘飘的感觉全没了。"),
            Triple("draft_2", "第 2 版 · 衬裙", "外层的纱留住了，里面加一条衬裙；可上半身和下半身没对上。"),
            Triple("draft_3", "第 3 版 · 方案 B", "V 领更窄、衬裙奶白。最后用了同一轮方案 A 的上半身。"),
            Triple("draft_4", "第 4 版 · 缩水", "照着参考图换了裙子，结果上半身被悄悄缩小了一圈。"),
            Triple("draft_5", "第 5 版 · 候选 2", "裙子对了，只是前面偏米色、层次淡了点。"),
            Triple("final", "定稿", "方案 A 的上半身，配上前短后长的荷叶边裙，再把上下身对齐。就是现在的她。"),
        )
    }
}
