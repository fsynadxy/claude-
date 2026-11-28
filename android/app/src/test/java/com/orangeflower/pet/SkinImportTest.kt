package com.orangeflower.pet

import android.app.Application
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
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
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class SkinImportTest {

    private val app: Application get() = RuntimeEnvironment.getApplication()

    /** A 300x500 picture: white background with a red "figure" in the middle. */
    private fun picture(file: File, transparent: Boolean) {
        val b = Bitmap.createBitmap(300, 500, Bitmap.Config.ARGB_8888)
        val c = Canvas(b)
        c.drawColor(if (transparent) Color.TRANSPARENT else Color.WHITE)
        c.drawRect(100f, 50f, 200f, 450f, Paint().apply { color = Color.RED })
        FileOutputStream(file).use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    private fun alphaAt(b: Bitmap, x: Int, y: Int) = Color.alpha(b.getPixel(x, y))

    @Test fun singlePictureBecomesStandingIdle() {
        val f = File(app.cacheDir, "me.png"); picture(f, transparent = false)
        val skin = Skins.importImage(app, Uri.fromFile(f), "测试")
        assertEquals("测试", skin.name)
        assertEquals(mapOf("idle" to 1), Skins.counts(app, skin))
        val idle = skin.frameStream(app, "idle_01")!!.use { BitmapFactory.decodeStream(it) }
        assertEquals(640, idle.width); assertEquals(800, idle.height)
        assertEquals(0, alphaAt(idle, 5, 5))                    // white background removed
        assertEquals(255, alphaAt(idle, 320, 500))              // figure kept, centred
        // feet stand on the baseline (row 779 filled, row 785 empty)
        assertEquals(255, alphaAt(idle, 320, 778))
        assertEquals(0, alphaAt(idle, 320, 786))
        // everything falls back to it
        val sprites = Sprites(app, skin)
        assertEquals("idle", sprites.resolve("walk"))
        assertEquals(1, sprites.count("sleep"))
        assertFalse(sprites.has("walk"))
    }

    @Test fun framePackIsImportedRenumberedAndNamed() {
        val src = File(app.cacheDir, "frame.png"); picture(src, transparent = true)
        val zip = File(app.cacheDir, "pack.zip")
        ZipOutputStream(FileOutputStream(zip)).use { z ->
            for (name in listOf("pack/idle_01.png", "pack/walk_02.png", "pack/walk_05.png", "pack/walk_2.png", "pack/notes.txt")) {
                z.putNextEntry(ZipEntry(name)); src.inputStream().use { it.copyTo(z) }; z.closeEntry()
            }
            z.putNextEntry(ZipEntry("pack/skin.json")); z.write("""{"name":"小橘"}""".toByteArray()); z.closeEntry()
        }
        val skin = Skins.importZip(app, Uri.fromFile(zip), "pack")
        assertEquals("小橘", skin.name)
        assertEquals(mapOf("idle" to 1, "walk" to 2), Skins.counts(app, skin))
        for (n in listOf("walk_01", "walk_02")) assertTrue(n, File(skin.dir, "$n.png").exists())
        assertFalse(File(skin.dir, "walk_05.png").exists())
        val w = BitmapFactory.decodeFile(File(skin.dir, "walk_01.png").path)
        assertEquals(640, w.width); assertEquals(800, w.height)
        // 300x500 canvas scaled by 1.6 to 480x800, centred: the figure sits at x 240..400
        assertEquals(255, alphaAt(w, 320, 400))
        assertEquals(0, alphaAt(w, 100, 400))
        Skins.setActive(app, skin.id)
        assertEquals(skin.id, Skins.active(app).id)
        Skins.delete(app, skin)
        assertEquals(Skins.DEFAULT, Skins.active(app).id)
    }

    @Test fun builtInLooksHaveEveryFrame() {
        for (id in listOf(Skins.DEFAULT, "whitedress")) {
            val skin = Skins.find(app, id)!!
            val sprites = Sprites(app, skin)
            sprites.setFrameHeight(200)
            for ((anim, _) in Skins.ANIMS) {
                assertTrue("$id has $anim", sprites.has(anim))
                for (i in 0 until sprites.count(anim)) {
                    val b = sprites.frame(anim, i)
                    assertTrue("$id $anim $i loads", b != null && b.height == 200)
                }
            }
            assertTrue("$id effect", sprites.effect("heart", 50) != null)
        }
    }

    @Test fun illustrationsAndDraftsLoad() {
        for (id in listOf(Skins.DEFAULT, "whitedress")) {
            val art = Skins.find(app, id)!!.art!!
            val b = app.assets.open(art).use { BitmapFactory.decodeStream(it) }
            assertTrue("$id art", b != null && b.height >= 1500)
        }
        for ((file, _, _) in DraftsActivity.DRAFTS) {
            val b = app.assets.open("art/drafts/$file.webp").use { BitmapFactory.decodeStream(it) }
            assertTrue(file, b != null && b.width > 900)
        }
    }
}
