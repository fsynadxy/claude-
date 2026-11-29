package com.orangeflower.pet

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.media.ExifInterface
import android.net.Uri
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.util.UUID
import kotlin.math.max

/**
 * Pictures sent in the chat. Each is stored once, downsized to a JPEG, in files/chat_images, and
 * named from its message; deleting a conversation deletes its pictures.
 */
object ChatImages {
    /** Long side in pixels: plenty for a model to read text in a photo, small enough to send quickly. */
    private const val MAX_SIDE = 1280

    private fun dir(c: Context) = File(c.filesDir, "chat_images")
    fun file(c: Context, name: String) = File(dir(c), name.substringAfterLast('/'))

    /** Reads a picked picture, turns it upright, downsizes it and stores it. Returns the stored name. Blocking. */
    fun import(c: Context, uri: Uri): String {
        val cr = c.contentResolver
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        val opened = cr.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, bounds); true }   // bounds only: returns no bitmap
        if (opened != true) throw IOException("读不到这张图片")
        if (bounds.outWidth <= 0 || bounds.outHeight <= 0) throw IOException("这张图片的格式读不了")
        var sample = 1
        while (max(bounds.outWidth, bounds.outHeight) / (sample * 2) >= MAX_SIDE) sample *= 2
        val decoded = cr.openInputStream(uri)?.use {
            BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply { inSampleSize = sample })
        } ?: throw IOException("这张图片的格式读不了")
        val rotation = try {
            cr.openInputStream(uri)?.use { ExifInterface(it).rotationDegrees() } ?: 0
        } catch (e: Exception) {
            0
        }
        val bmp = fit(decoded, rotation)
        val name = UUID.randomUUID().toString().replace("-", "").take(20) + ".jpg"
        dir(c).mkdirs()
        file(c, name).writeBytes(jpeg(bmp))
        if (bmp !== decoded) bmp.recycle()
        decoded.recycle()
        return name
    }

    private fun ExifInterface.rotationDegrees() = when (getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL)) {
        ExifInterface.ORIENTATION_ROTATE_90, ExifInterface.ORIENTATION_TRANSPOSE -> 90
        ExifInterface.ORIENTATION_ROTATE_180 -> 180
        ExifInterface.ORIENTATION_ROTATE_270, ExifInterface.ORIENTATION_TRANSVERSE -> 270
        else -> 0
    }

    /** Scales so the long side is at most [MAX_SIDE] and applies the photo's rotation. */
    internal fun fit(src: Bitmap, rotation: Int): Bitmap {
        val scale = minOf(1f, MAX_SIDE.toFloat() / max(src.width, src.height))
        if (scale >= 1f && rotation == 0) return src
        val m = Matrix().apply { postScale(scale, scale); postRotate(rotation.toFloat()) }
        return Bitmap.createBitmap(src, 0, 0, src.width, src.height, m, true)
    }

    /** JPEG bytes; transparent areas (stickers, screenshots of PNGs) become white rather than black. */
    internal fun jpeg(bmp: Bitmap): ByteArray {
        val flat = if (bmp.hasAlpha()) {
            Bitmap.createBitmap(bmp.width, bmp.height, Bitmap.Config.ARGB_8888).also {
                val canvas = android.graphics.Canvas(it)
                canvas.drawColor(android.graphics.Color.WHITE)
                canvas.drawBitmap(bmp, 0f, 0f, null)
            }
        } else bmp
        val out = ByteArrayOutputStream()
        flat.compress(Bitmap.CompressFormat.JPEG, 85, out)
        if (flat !== bmp) flat.recycle()
        return out.toByteArray()
    }

    /** The stored picture as base64, or null if it is gone. */
    fun base64(c: Context, name: String): String? {
        val f = file(c, name)
        if (!f.exists()) return null
        return java.util.Base64.getEncoder().encodeToString(f.readBytes())
    }

    /** A small version for the chat list. */
    fun thumbnail(c: Context, name: String, maxPx: Int): Bitmap? {
        val f = file(c, name)
        if (!f.exists()) return null
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeFile(f.path, bounds)
        var sample = 1
        while (max(bounds.outWidth, bounds.outHeight) / (sample * 2) >= maxPx) sample *= 2
        return BitmapFactory.decodeFile(f.path, BitmapFactory.Options().apply { inSampleSize = sample })
    }

    fun delete(c: Context, names: Collection<String>) {
        for (n in names) try { file(c, n).delete() } catch (_: Exception) { }
    }

    /**
     * Removes pictures no conversation refers to any more (older messages fall out of long chats).
     * Recent files are kept: one may be picked and waiting to be sent.
     */
    fun cleanUp(c: Context, olderThanMs: Long = 60 * 60 * 1000L) {
        val files = dir(c).listFiles() ?: return
        val used = ChatStore.referencedImages(c)
        val cutoff = System.currentTimeMillis() - olderThanMs
        for (f in files) if (f.name !in used && f.lastModified() < cutoff) f.delete()
    }
}
