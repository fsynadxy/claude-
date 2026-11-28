package com.orangeflower.pet

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SkinsTest {

    @Test fun frameNamesAreParsed() {
        assertEquals("idle" to 1, Skins.parseFrameName("idle_01.png"))
        assertEquals("walk" to 12, Skins.parseFrameName("my-pack/walk_12.webp"))
        assertEquals("happy" to 3, Skins.parseFrameName("HAPPY_3.PNG"))
        assertNull(Skins.parseFrameName("dance_01.png"))        // not an animation she uses
        assertNull(Skins.parseFrameName("idle_00.png"))
        assertNull(Skins.parseFrameName("idle.png"))
        assertNull(Skins.parseFrameName("readme.txt"))
    }

    @Test fun missingAnimationsFallBackToIdle() {
        assertEquals("drag", Skins.fallback("fall"))
        assertEquals("sit", Skins.fallback("sleep"))
        assertEquals("idle", Skins.fallback("walk"))
        // every animation reaches idle within a couple of steps
        for ((anim, _) in Skins.ANIMS) {
            var a = anim
            var steps = 0
            while (a != "idle" && steps < 5) { a = Skins.fallback(a); steps++ }
            assertEquals("idle", a)
        }
    }

    @Test fun recognisedTextIsTidied() {
        assertEquals("今天天气不错。", Listen.clean(" 今天 天气 不错。 "))
        assertEquals("我想听 Taylor Swift 的歌", Listen.clean("我想听 Taylor Swift 的歌"))
    }
}
