package com.orangeflower.pet

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.LruCache
import kotlin.math.roundToInt

/**
 * Loads the frames of a [Skin]. Every character frame shares one 640x800 canvas with the feet on a
 * common baseline, so frames are simply scaled to the window height. Animations the skin lacks
 * fall back (see [Skins.fallback]), ending at idle. Effect stickers are shared by all skins.
 */
class Sprites(private val context: Context, val skin: Skin = Skins.active(context)) {

    private val counts: Map<String, Int> = Skins.counts(context, skin)
    private var frameHeight = 0

    private val cache = object : LruCache<String, Bitmap>(56 * 1024 * 1024) {
        override fun sizeOf(key: String, value: Bitmap) = value.byteCount
    }

    /** Whether the skin has its own frames for [anim] (otherwise a fallback is shown). */
    fun has(anim: String) = (counts[anim] ?: 0) > 0

    /** The animation actually shown for [anim]. */
    fun resolve(anim: String): String {
        var a = anim
        while (!has(a) && a != "idle") a = Skins.fallback(a)
        return a
    }

    fun count(anim: String): Int = counts[resolve(anim)] ?: 0

    fun setFrameHeight(height: Int) {
        if (height != frameHeight) {
            frameHeight = height
            cache.evictAll()
        }
    }

    /** Frame [index] (0-based, wraps around) of [anim], scaled to the current window height. */
    fun frame(anim: String, index: Int): Bitmap? {
        val a = resolve(anim)
        val n = counts[a] ?: 0
        if (n == 0 || frameHeight <= 0) return null
        val name = String.format(java.util.Locale.US, "%s_%02d", a, Math.floorMod(index, n) + 1)
        return load("frame:$name", frameHeight, fitLongestSide = false) { skin.frameStream(context, name) }
    }

    /** Effect sticker scaled so its longest side is [size] px. */
    fun effect(name: String, size: Int): Bitmap? =
        load("fx:$name", size, fitLongestSide = true) { context.assets.open("pet/fx_$name.webp") }

    private fun load(key0: String, size: Int, fitLongestSide: Boolean, open: () -> java.io.InputStream?): Bitmap? {
        val key = "$key0@$size"
        cache.get(key)?.let { return it }
        val src = try {
            open()?.use { BitmapFactory.decodeStream(it) }
        } catch (e: Exception) {
            null
        } ?: return null
        val scale = if (fitLongestSide) size.toFloat() / maxOf(src.width, src.height) else size.toFloat() / src.height
        val w = (src.width * scale).roundToInt().coerceAtLeast(1)
        val h = (src.height * scale).roundToInt().coerceAtLeast(1)
        val bmp = if (w == src.width && h == src.height) src else Bitmap.createScaledBitmap(src, w, h, true).also {
            if (it !== src) src.recycle()
        }
        cache.put(key, bmp)
        return bmp
    }
}
