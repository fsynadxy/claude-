package com.orangeflower.pet

import android.app.Application
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.net.Uri
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File
import java.io.FileOutputStream

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class ChatImagesTest {
    private val app: Application get() = RuntimeEnvironment.getApplication()

    @Test fun bigTransparentPicturesBecomeSmallWhiteBackedJpegs() {
        val src = File(app.cacheDir, "big.png")
        val b = Bitmap.createBitmap(3000, 2000, Bitmap.Config.ARGB_8888)
        Canvas(b).drawColor(Color.TRANSPARENT)
        FileOutputStream(src).use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }

        val name = ChatImages.import(app, Uri.fromFile(src))
        val stored = ChatImages.file(app, name)
        assertTrue(stored.exists())
        val out = BitmapFactory.decodeFile(stored.path)
        assertEquals(1280, maxOf(out.width, out.height))
        assertTrue(minOf(out.width, out.height) in 852..854)
        assertTrue(Color.red(out.getPixel(10, 10)) > 240)
        assertTrue(ChatImages.base64(app, name)!!.isNotEmpty())

        // a conversation that is deleted takes its pictures along
        ChatStore.save(app, "k", listOf(Msg("user", IMAGE_PREFIX, image = name)))
        ChatStore.delete(app, "k", ChatStore.currentId(app, "k"))
        assertFalse(stored.exists())
    }

    @Test fun picturesNobodyUsesAreCleanedUpButFreshOnesStay() {
        val dir = File(app.filesDir, "chat_images").apply { mkdirs() }
        val old = File(dir, "old.jpg").apply { writeText("x"); setLastModified(System.currentTimeMillis() - 3 * 3600_000L) }
        val fresh = File(dir, "fresh.jpg").apply { writeText("x") }
        val used = File(dir, "used.jpg").apply { writeText("x"); setLastModified(System.currentTimeMillis() - 3 * 3600_000L) }
        ChatStore.save(app, "k2", listOf(Msg("user", IMAGE_PREFIX, image = "used.jpg")))
        ChatImages.cleanUp(app)
        assertFalse(old.exists())
        assertTrue(fresh.exists())
        assertTrue(used.exists())
    }
}
