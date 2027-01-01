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
        for ((id, classic) in listOf(Skins.DEFAULT to false, Skins.DEFAULT to true, Skins.CLAUDETTE to false, Skins.CLAUDETTE to true, Skins.CLAURIE to false)) {
            Skins.setClassic(app, Skins.find(app, id)!!, classic)
            val skin = Skins.find(app, id)!!
            val sprites = Sprites(app, skin)
            sprites.setFrameHeight(200)
            for ((anim, _) in Skins.ANIMS) {
                assertTrue("${skin.assetDir} has $anim", sprites.has(anim))
                for (i in 0 until sprites.count(anim)) {
                    val b = sprites.frame(anim, i)
                    assertTrue("$id $anim $i loads", b != null && b.height == 200)
                }
            }
            assertTrue("$id effect", sprites.effect("heart", 50) != null)
        }
    }

    /** Three people, three shades of orange: Claude light, Claudette towards coral, Claurie the deepest. */
    @Test fun theThreeOfThemHaveTheirOwnHairColour() {
        fun hair(look: String): Triple<Int, Int, Int> {
            val b = android.graphics.BitmapFactory.decodeStream(app.assets.open("skins/$look/idle_01.webp"))
            val px = (285 until 305).flatMap { x -> (165 until 185).map { y -> b.getPixel(x, y) } }
            fun mid(shift: Int) = px.map { (it ushr shift) and 255 }.sorted()[px.size / 2]
            return Triple(mid(16), mid(8), mid(0))
        }
        val (claude, claudette, claurie) = listOf("claude", "claudette", "claurie").map { hair(it) }
        assertTrue("$claude $claudette", claude.second - claudette.second > 12)
        assertTrue("$claude $claurie", claude.second - claurie.second > 15 && claude.third - claurie.third > 20)
        assertTrue("$claudette $claurie", claudette.third - claurie.third > 12)
    }

    /** The first drawings are cut out of white paper: none of it may be left between strands of hair, and her feet stay solid. */
    @Test fun theOldDrawingsHaveNoPaperLeftInThem() {
        fun alpha(path: String, x: Int, y: Int) = android.graphics.BitmapFactory.decodeStream(app.assets.open(path)).getPixel(x, y) ushr 24
        for ((frame, x, y) in listOf(Triple("tea_01", 201, 270), Triple("tea_01", 214, 352), Triple("read_02", 200, 348), Triple("dizzy_01", 250, 316), Triple("tea_01", 333, 722)))
            assertTrue("$frame $x,$y", alpha("skins/whitedress/$frame.webp", x, y) < 30)
        for (frame in listOf("wave_01", "wave_02", "wave_03", "idle_01"))
            for (x in listOf(300, 342)) assertTrue("$frame foot $x", alpha("skins/whitedress/$frame.webp", x, 755) > 230)
        assertTrue(alpha("pet/curtsy_04.webp", 456, 520) < 30)
    }

    @Test fun aRedrawnLookKeepsItsIdentityInBothDrawings() {
        val new = Skins.find(app, Skins.CLAUDETTE)!!
        assertEquals("skins/claudette", new.assetDir)
        assertFalse(Skins.isClassic(app, new))
        Skins.setActive(app, new.id)
        Skins.setClassic(app, new, true)
        val old = Skins.active(app)
        assertEquals("skins/whitedress", old.assetDir)
        assertTrue(Skins.isClassic(app, old))
        assertEquals(listOf(new.id, new.name, new.art, new.builtin), listOf(old.id, old.name, old.art, old.builtin))
        assertEquals(Skins.all(app).size, Skins.all(app).map { it.id }.distinct().size)
        Skins.setClassic(app, old, false)
        assertEquals("skins/claudette", Skins.active(app).assetDir)
        assertEquals("skins/claude", Skins.find(app, Skins.DEFAULT)!!.assetDir)
        Skins.setClassic(app, Skins.find(app, Skins.DEFAULT)!!, true)
        assertEquals("pet", Skins.find(app, Skins.DEFAULT)!!.assetDir)
        // looks without an earlier drawing ignore it
        val claurie = Skins.find(app, Skins.CLAURIE)!!
        Skins.setClassic(app, claurie, true)
        assertFalse(Skins.isClassic(app, claurie))
        assertEquals("skins/claurie", Skins.find(app, Skins.CLAURIE)!!.assetDir)
    }

    @Test fun illustrationsLoad() {
        for (id in listOf(Skins.DEFAULT, Skins.CLAUDETTE, Skins.CLAURIE)) {
            val art = Skins.find(app, id)!!.art!!
            val b = app.assets.open(art).use { BitmapFactory.decodeStream(it) }
            assertTrue("$id art", b != null && b.height >= 1500)
        }
    }
}
