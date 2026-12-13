package com.orangeflower.pet

import java.util.Calendar
import java.util.TimeZone

/** Times and spans of time in plain Chinese, for her prompt and for the chat window. */
object TimeWords {
    private val weekdays = listOf("星期日", "星期一", "星期二", "星期三", "星期四", "星期五", "星期六")

    private fun cal(at: Long, tz: TimeZone) = Calendar.getInstance(tz).apply { timeInMillis = at }

    private fun hm(c: Calendar) = "%d:%02d".format(c.get(Calendar.HOUR_OF_DAY), c.get(Calendar.MINUTE))

    /** "2026年12月13日 星期日 20:05" */
    fun full(at: Long, tz: TimeZone = TimeZone.getDefault()): String {
        val c = cal(at, tz)
        return "${c.get(Calendar.YEAR)}年${c.get(Calendar.MONTH) + 1}月${c.get(Calendar.DAY_OF_MONTH)}日 " +
            "${weekdays[c.get(Calendar.DAY_OF_WEEK) - 1]} ${hm(c)}"
    }

    /** "12月13日", with the year when it is not this year's. */
    fun date(at: Long, now: Long, tz: TimeZone = TimeZone.getDefault()): String {
        val c = cal(at, tz)
        val year = if (c.get(Calendar.YEAR) != cal(now, tz).get(Calendar.YEAR)) "${c.get(Calendar.YEAR)}年" else ""
        return "$year${c.get(Calendar.MONTH) + 1}月${c.get(Calendar.DAY_OF_MONTH)}日"
    }

    /** "12月14日 8:00" (with the year when it is not this year's): stays right when read later. */
    fun dateTime(at: Long, now: Long, tz: TimeZone = TimeZone.getDefault()) = date(at, now, tz) + " " + hm(cal(at, tz))

    /** "2026-12-14 08:00", the form she writes reminders in. */
    fun machine(at: Long, tz: TimeZone = TimeZone.getDefault()): String {
        val c = cal(at, tz)
        return "%d-%02d-%02d %02d:%02d".format(c.get(Calendar.YEAR), c.get(Calendar.MONTH) + 1, c.get(Calendar.DAY_OF_MONTH),
            c.get(Calendar.HOUR_OF_DAY), c.get(Calendar.MINUTE))
    }

    /** Days between the calendar dates of [at] and [now] (0 = same day, 1 = [at] was yesterday). */
    private fun daysBefore(at: Long, now: Long, tz: TimeZone): Int {
        fun dayNumber(t: Long): Long {
            val c = cal(t, tz)
            return (t + c.get(Calendar.ZONE_OFFSET) + c.get(Calendar.DST_OFFSET)) / 86_400_000L
        }
        return (dayNumber(now) - dayNumber(at)).toInt()
    }

    /** A time label: "20:05", "昨天 20:05", "明天 8:00", "12月13日 20:05" or with the year. */
    fun stamp(at: Long, now: Long, tz: TimeZone = TimeZone.getDefault()): String {
        val c = cal(at, tz)
        return when (daysBefore(at, now, tz)) {
            0 -> hm(c)
            1 -> "昨天 " + hm(c)
            2 -> "前天 " + hm(c)
            -1 -> "明天 " + hm(c)
            -2 -> "后天 " + hm(c)
            else -> date(at, now, tz) + " " + hm(c)
        }
    }

    /** How long [ms] is, roughly: "5个小时", "3天", "2个月"; null under an hour. */
    fun span(ms: Long): String? {
        val hours = ms / 3_600_000L
        val days = ms / 86_400_000L
        return when {
            hours < 1 -> null
            hours < 48 -> "${hours}个小时"
            days < 60 -> "${days}天"
            else -> "${days / 30}个月"
        }
    }

    /**
     * The part of her prompt that says what time it is and, after a while apart, how long it has been
     * since the last message ([lastAt] 0 = not known).
     */
    fun promptNote(now: Long, lastAt: Long, tz: TimeZone = TimeZone.getDefault()): String {
        val sb = StringBuilder("【现在】现在是{{user}}那边的 ${full(now, tz)}。")
        val apart = if (lastAt > 0 && now - lastAt >= 3 * 3_600_000L) span(now - lastAt) else null
        if (apart != null) sb.append("你们上一次说话是在${apart}以前。")
        sb.append("时间只在和话题有关时才提，不用每次都说。")
        return sb.toString()
    }
}
