package com.orangeflower.pet

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.file.Files
import java.util.Calendar
import java.util.TimeZone

class TimeWordsTest {
    private val tz = TimeZone.getTimeZone("Asia/Shanghai")

    private fun at(y: Int, mo: Int, d: Int, h: Int, mi: Int) =
        Calendar.getInstance(tz).apply { clear(); set(y, mo - 1, d, h, mi) }.timeInMillis

    private val now = at(2026, 12, 13, 20, 5)

    @Test fun fullDateHasTheWeekday() {
        assertEquals("2026年12月13日 星期日 20:05", TimeWords.full(now, tz))
        assertEquals("2025年12月31日 星期三 7:30", TimeWords.full(at(2025, 12, 31, 7, 30), tz))
    }

    @Test fun chatLabelsSayTodayYesterdayOrTheDate() {
        assertEquals("8:01", TimeWords.stamp(at(2026, 12, 13, 8, 1), now, tz))
        assertEquals("昨天 23:59", TimeWords.stamp(at(2026, 12, 12, 23, 59), now, tz))
        assertEquals("前天 0:00", TimeWords.stamp(at(2026, 12, 11, 0, 0), now, tz))
        assertEquals("12月1日 9:00", TimeWords.stamp(at(2026, 12, 1, 9, 0), now, tz))
        assertEquals("2025年12月1日 9:00", TimeWords.stamp(at(2025, 12, 1, 9, 0), now, tz))
    }

    @Test fun reminderTimesAreWrittenOut() {
        assertEquals("明天 8:00", TimeWords.stamp(at(2026, 12, 14, 8, 0), now, tz))
        assertEquals("后天 8:00", TimeWords.stamp(at(2026, 12, 15, 8, 0), now, tz))
        assertEquals("12月14日 8:00", TimeWords.dateTime(at(2026, 12, 14, 8, 0), now, tz))
        assertEquals("2027年1月1日 0:30", TimeWords.dateTime(at(2027, 1, 1, 0, 30), now, tz))
        assertEquals("2026-12-14 08:00", TimeWords.machine(at(2026, 12, 14, 8, 0), tz))
    }

    @Test fun spansAreRough() {
        assertNull(TimeWords.span(30 * 60_000L))
        assertEquals("5个小时", TimeWords.span(5 * 3_600_000L + 20 * 60_000L))
        assertEquals("47个小时", TimeWords.span(47 * 3_600_000L))
        assertEquals("3天", TimeWords.span(3 * 86_400_000L))
        assertEquals("3个月", TimeWords.span(95 * 86_400_000L))
    }

    @Test fun promptTellsTheTimeAndLongPauses() {
        val plain = TimeWords.promptNote(now, 0L, tz)
        assertTrue(plain, plain.contains("2026年12月13日 星期日 20:05"))
        assertFalse(plain.contains("上一次"))
        assertFalse(TimeWords.promptNote(now, now - 2 * 3_600_000L, tz).contains("上一次"))
        assertTrue(TimeWords.promptNote(now, now - 3 * 86_400_000L, tz).contains("你们上一次说话是在3天以前"))
    }

    @Test fun memoriesCarryTheirDates() {
        val c = FakeContext(Files.createTempDirectory("mem").toFile())
        Memories.add(c, "k", "{{user}}不吃香菜", now = at(2026, 12, 10, 9, 0))
        Memories.add(c, "k", "{{user}}在学日语")   // stored now
        val p = Memories.prompt(c, "k", now)
        assertTrue(p, p.contains("- {{user}}不吃香菜（12月10日）"))
        assertTrue(p, p.contains("具体日期"))
    }

    @Test fun messageTimesAreKept() {
        val c = FakeContext()
        ChatStore.save(c, "k", listOf(Msg("user", "早", at = now), Msg("assistant", "早安")))
        val back = ChatStore.load(c, "k")
        assertEquals(now, back[0].at)
        assertEquals(0L, back[1].at)
    }
}
