package com.orangeflower.pet

import android.app.Application
import android.content.Context
import android.os.Looper
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import kotlin.math.PI
import kotlin.math.sin

/** Carrying her about must stay cheap: the window moves along, but isn't measured and resized all the time. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], qualifiers = "w411dp-h891dp-xxhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class DragTest {
    private val app: Application get() = RuntimeEnvironment.getApplication()

    /** The real window manager, counting what happens to the pet's own window. */
    private class Counting(private val real: WindowManager) : WindowManager by real {
        var pet: View? = null
        var moves = 0
        var resizes = 0
        private var w = 0
        private var h = 0
        fun reset() { moves = 0; resizes = 0 }
        override fun getCurrentWindowMetrics() = real.currentWindowMetrics       // (default methods aren't delegated by themselves)
        override fun getMaximumWindowMetrics() = real.maximumWindowMetrics
        override fun updateViewLayout(view: View, params: ViewGroup.LayoutParams) {
            if (view === pet) {
                moves++
                if (params.width != w || params.height != h) { resizes++; w = params.width; h = params.height }
            }
            real.updateViewLayout(view, params)
        }
    }

    private val update = PetController::class.java.getDeclaredMethod("update", Float::class.java).apply { isAccessible = true }

    private val running = PetController::class.java.getDeclaredField("running").apply { isAccessible = true }

    private fun touch(c: PetController, action: Int, x: Float, y: Float, ms: Long) {
        val e = MotionEvent.obtain(0L, ms, action, x, y, 0)
        c.view.dispatchTouchEvent(e)
        e.recycle()
    }

    @Test fun swingingHerAboutDoesNotKeepResizingTheWindow() {
        val wm = Counting(app.getSystemService(Context.WINDOW_SERVICE) as WindowManager)
        Voice.setEnabled(app, false)            // no speech process here
        val c = PetController(app, wm)
        wm.pet = c.view
        c.start(1f)
        running.setBoolean(c, false)            // her own redraw loop never ends here; the frames below are stepped by hand
        shadowOf(Looper.getMainLooper()).idle()
        running.setBoolean(c, true)
        assertTrue(c.view.isAttachedToWindow)
        repeat(30) { update.invoke(c, 1f / 60) }
        wm.reset()
        var ms = 1000L
        touch(c, MotionEvent.ACTION_DOWN, 600f, 1500f, ms)
        val frames = 180
        for (i in 1..frames) {
            ms += 16
            touch(c, MotionEvent.ACTION_MOVE, 600f + 300f * sin(i / 60f * 1.3f * 2 * PI.toFloat()), 1500f - i, ms)
            update.invoke(c, 1f / 60)
        }
        println("DRAG frames $frames window updates ${wm.moves} resizes ${wm.resizes}")
        assertTrue("resized ${wm.resizes} times while carried", wm.resizes <= 1)
        assertTrue("moved ${wm.moves} times in $frames frames", wm.moves <= frames)
        wm.reset()
        touch(c, MotionEvent.ACTION_UP, 600f, 1300f, ms + 16)
        repeat(150) { update.invoke(c, 1f / 60) }
        println("DROP window updates ${wm.moves} resizes ${wm.resizes}")
        assertTrue("resized ${wm.resizes} times after letting go", wm.resizes <= 2)
        // and then the window hugs her again, so taps beside her reach the app below
        val p = c.view.layoutParams
        assertTrue("${p.width} x ${p.height} of ${c.view.boxW} x ${c.view.boxH}", p.width < c.view.boxW && p.height < c.view.boxH)
        c.stop()
    }
}
