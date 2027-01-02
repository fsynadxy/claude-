package com.orangeflower.pet

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Rect
import android.util.LruCache
import java.util.Collections
import java.util.WeakHashMap
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Executors
import kotlin.math.roundToInt

/**
 * Loads the frames of a [Skin]. Every character frame shares one 640x800 canvas with the feet on a
 * common baseline, so frames are simply scaled to the window height. Animations the skin lacks
 * fall back (see [Skins.fallback]), ending at idle. Effect stickers are shared by all skins.
 */
class Sprites(private val context: Context, val skin: Skin = Skins.active(context)) {

    private val counts: Map<String, Int> = Skins.counts(context, skin)
    @Volatile private var frameHeight = 0

    private val cache = object : LruCache<String, Bitmap>(56 * 1024 * 1024) {
        override fun sizeOf(key: String, value: Bitmap) = value.byteCount
    }

    /** Pictures that must not keep a finger waiting: loaded ahead by [keepReady] and never dropped. */
    private val kept = ConcurrentHashMap<String, Bitmap>()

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
            kept.clear()
        }
    }

    /** Frame [index] (0-based, wraps around) of [anim], scaled to the current window height. */
    fun frame(anim: String, index: Int): Bitmap? {
        val a = resolve(anim)
        val n = counts[a] ?: 0
        if (n == 0 || frameHeight <= 0) return null
        val name = String.format(java.util.Locale.US, "%s_%02d", a, Math.floorMod(index, n) + 1)
        return load(frameKey(name), frameHeight, fitLongestSide = false) { skin.frameStream(context, name) }
    }

    private fun frameKey(name: String) = "frame:$name"

    /**
     * Loads all frames of [anims] and the [stickers] in the background, measures them and hands them to the
     * graphics card, so that the first touch doesn't have to wait for a picture to be unpacked.
     */
    fun keepReady(anims: List<String>, stickers: List<String>, stickerSize: Int) {
        val h = frameHeight
        if (h <= 0) return
        warmer.execute {
            fun keep(key: String, bmp: Bitmap?) {
                if (bmp == null) return
                kept[key] = bmp
                if (frameHeight != h) { kept.remove(key); return }
                bmp.prepareToDraw()
            }
            for (a in anims.map { resolve(it) }.distinct()) for (i in 1..(counts[a] ?: 0)) {
                if (frameHeight != h) return@execute
                val name = String.format(java.util.Locale.US, "%s_%02d", a, i)
                val bmp = load(frameKey(name), h, fitLongestSide = false) { skin.frameStream(context, name) }
                bmp?.let { opaqueBounds(it) }
                keep("${frameKey(name)}@$h", bmp)
            }
            for (s in stickers) keep("fx:$s@$stickerSize", effect(s, stickerSize))
        }
    }

    private val opaque: MutableMap<Bitmap, Rect> = Collections.synchronizedMap(WeakHashMap())

    /**
     * The part of [bmp] that is not see-through, in its own pixels (null when it is all clear).
     * Worked out once per scaled frame; the pet's window is shrunk to it so taps beside her reach the app below.
     */
    fun opaqueBounds(bmp: Bitmap): Rect? {
        opaque[bmp]?.let { return if (it.isEmpty) null else it }
        val r = Sprites.opaqueBounds(bmp)
        opaque[bmp] = r ?: Rect()
        return r
    }

    /** Effect sticker scaled so its longest side is [size] px. */
    fun effect(name: String, size: Int): Bitmap? =
        load("fx:$name", size, fitLongestSide = true) { context.assets.open("pet/fx_$name.webp") }

    private fun load(key0: String, size: Int, fitLongestSide: Boolean, open: () -> java.io.InputStream?): Bitmap? {
        val key = "$key0@$size"
        kept[key]?.let { return it }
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

    companion object {
        private val warmer = Executors.newSingleThreadExecutor { r -> Thread(r, "sprites").apply { isDaemon = true; priority = Thread.MIN_PRIORITY } }

        /** Smallest rectangle holding every pixel of [bmp] that is more than faintly visible; null if none. */
        fun opaqueBounds(bmp: Bitmap): Rect? {
            val w = bmp.width
            val h = bmp.height
            val row = IntArray(w)
            var left = w
            var right = -1
            var top = -1
            var bottom = -1
            for (y in 0 until h) {
                bmp.getPixels(row, 0, w, 0, y, w, 1)
                var first = -1
                var last = -1
                for (x in 0 until w) {
                    if ((row[x] ushr 24) > 16) {
                        if (first < 0) first = x
                        last = x
                    }
                }
                if (first < 0) continue
                if (top < 0) top = y
                bottom = y
                if (first < left) left = first
                if (last > right) right = last
            }
            return if (top < 0) null else Rect(left, top, right + 1, bottom + 1)
        }
    }
}
