package com.orangeflower.pet

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Rect
import android.graphics.RectF
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** The pet's window follows what is drawn: the frame's visible part, as PetView transforms it, and the effect. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class PetBoundsTest {

    private fun assertRect(expected: RectF, actual: RectF) {
        val msg = "expected $expected, got $actual"
        assertEquals(msg, expected.left, actual.left, 0.05f)
        assertEquals(msg, expected.top, actual.top, 0.05f)
        assertEquals(msg, expected.right, actual.right, 0.05f)
        assertEquals(msg, expected.bottom, actual.bottom, 0.05f)
    }

    /** The same transforms as PetView.onDraw, done by the platform. */
    private fun reference(r: RectF, w: Float, h: Float, mirror: Boolean, breath: Float, rot: Float, pivot: Float, offY: Float): RectF {
        val m = Matrix()
        m.preTranslate(0f, offY)
        m.preRotate(rot, w / 2f, h * pivot)
        m.preScale(1f - breath * 0.5f, 1f + breath, w / 2f, h * PetView.FEET)
        if (mirror) m.preScale(-1f, 1f, w / 2f, 0f)
        return RectF(r).also { m.mapRect(it) }
    }

    @Test fun boundsFollowTheDrawingTransforms() {
        val w = 152f
        val h = 190f
        val body = RectF(40f, 30f, 110f, 186f)
        class Case(val mirror: Boolean, val breath: Float, val rot: Float, val pivot: Float, val offY: Float)
        val cases = listOf(
            Case(false, 0f, 0f, 0.975f, 0f),
            Case(true, 0f, 0f, 0.975f, 0f),
            Case(false, 0.012f, 0f, 0.975f, 0f),
            Case(false, 0f, 16f, 0.17f, 0f),
            Case(true, 0.006f, -12f, 0.05f, 3.5f),
            Case(false, 0f, 7f, 0.975f, -4f),
        )
        for (c in cases) {
            val out = RectF()
            PetView.visibleRect(body.left, body.top, body.right, body.bottom, w, h, c.mirror, c.breath, c.rot, c.pivot, c.offY, out)
            assertRect(reference(body, w, h, c.mirror, c.breath, c.rot, c.pivot, c.offY), out)
        }
    }

    @Test fun clearPixelsAreLeftOut() {
        val bmp = Bitmap.createBitmap(64, 80, Bitmap.Config.ARGB_8888)
        assertNull(Sprites.opaqueBounds(bmp))
        Canvas(bmp).drawRect(20f, 10f, 41f, 70f, Paint().apply { color = Color.RED })
        // faint fringe is ignored
        bmp.setPixel(2, 2, Color.argb(10, 255, 0, 0))
        assertEquals(Rect(20, 10, 41, 70), Sprites.opaqueBounds(bmp))
    }

    @Test fun windowCoversTheBodyAndTheEffectOnly() {
        val view = PetView(RuntimeEnvironment.getApplication())
        view.boxW = 160
        view.boxH = 200
        val frame = Bitmap.createBitmap(160, 200, Bitmap.Config.ARGB_8888)
        Canvas(frame).drawRect(50f, 40f, 110f, 195f, Paint().apply { color = Color.BLUE })
        view.frame = frame
        view.pivotFrac = 0.975f
        val out = RectF()
        view.drawnBounds(Sprites.opaqueBounds(frame), out)
        assertRect(RectF(50f, 40f, 110f, 195f), out)
        // a third of the box on each side no longer catches taps
        assertTrue(out.width() < 160f * 0.4f)
        // a sticker over her head widens it
        view.effect = Bitmap.createBitmap(26, 26, Bitmap.Config.ARGB_8888)
        view.effectAge = 0f
        view.drawnBounds(Sprites.opaqueBounds(frame), out)
        // sticker centred at (0.72 × 160, 0.16 × 200) = (115.2, 32), 26 px square
        assertRect(RectF(50f, 19f, 128.2f, 195f), out)
    }
}
