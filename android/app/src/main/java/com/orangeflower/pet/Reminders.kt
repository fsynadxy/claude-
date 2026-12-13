package com.orangeflower.pet

import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import java.util.Calendar

/** Something she promised to remind the user of, once, at [at]. [who] is the character who promised. */
data class Reminder(val id: Int, val at: Long, val text: String, val who: String)

/**
 * One-time reminders. She sets one by ending a reply with "【提醒】2026-12-14 08:00 吃药" and drops one
 * with "【取消提醒】吃药" (both lines are taken out of the reply). At the time the phone shows a
 * notification and, when she is on the screen, she says it. Alarms are set again after a restart.
 */
object Reminders {
    const val MAX = 50
    /** Reminders further ahead than this are refused (a wrong year, most likely). */
    private const val HORIZON = 400L * 86_400_000L
    private const val CHANNEL = "reminders"
    const val ACTION_FIRE = "com.orangeflower.pet.REMIND"
    const val ACTION_SNOOZE = "com.orangeflower.pet.SNOOZE"
    const val EXTRA_ID = "id"
    const val EXTRA_TEXT = "text"
    const val EXTRA_WHO = "who"
    /** "Remind me again" waits this long. */
    const val SNOOZE_MS = 10 * 60_000L

    private fun prefs(c: Context) = c.getSharedPreferences("reminders", Context.MODE_PRIVATE)

    @Synchronized
    fun list(c: Context): List<Reminder> = try {
        val arr = JSONArray(prefs(c).getString("list", "[]"))
        (0 until arr.length()).mapNotNull { i ->
            val o = arr.optJSONObject(i) ?: return@mapNotNull null
            Reminder(o.optInt("id"), o.optLong("at"), o.optString("t"), o.optString("who"))
        }.filter { it.text.isNotBlank() && it.at > 0 }.sortedBy { it.at }
    } catch (e: Exception) {
        emptyList()
    }

    // commit(): an alarm can arrive in a moment and must find the list as it is now
    @android.annotation.SuppressLint("ApplySharedPref")
    private fun write(c: Context, list: List<Reminder>) {
        val arr = JSONArray()
        list.forEach { arr.put(JSONObject().put("id", it.id).put("at", it.at).put("t", it.text).put("who", it.who)) }
        prefs(c).edit().putString("list", arr.toString()).commit()
    }

    /** Stores and schedules a reminder; null when the time is not in the future (or too far away). */
    @Synchronized
    fun add(c: Context, at: Long, text: String, who: String, now: Long = System.currentTimeMillis()): Reminder? {
        val t = text.trim().trim('“', '”', '"', '：', ':').replace(Regex("\\s+"), " ").take(60).trim()
        if (t.isEmpty() || at <= now || at - now > HORIZON) return null
        val list = list(c).toMutableList()
        // the same thing at the same minute is one reminder
        list.firstOrNull { it.at == at && it.text == t }?.let { return it }
        val p = prefs(c)
        val id = p.getInt("next", 1).let { if (it >= 1_000_000) 1 else it }
        p.edit().putInt("next", id + 1).apply()
        val r = Reminder(id, at, t, who)
        list += r
        // too many: the furthest ones go
        val kept = list.sortedBy { it.at }.take(MAX)
        list.filter { it !in kept }.forEach { unschedule(c, it) }
        write(c, kept)
        if (r in kept) schedule(c, r)
        return r.takeIf { it in kept }
    }

    /** Cancels the reminders whose text matches [what]; returns them. */
    @Synchronized
    fun cancel(c: Context, what: String): List<Reminder> {
        val key = norm(what)
        if (key.isEmpty()) return emptyList()
        val (gone, kept) = list(c).partition { r -> norm(r.text).let { it.contains(key) || key.contains(it) } }
        if (gone.isEmpty()) return emptyList()
        gone.forEach { unschedule(c, it) }
        write(c, kept)
        return gone
    }

    @Synchronized
    fun remove(c: Context, id: Int) {
        val list = list(c)
        list.firstOrNull { it.id == id }?.let { unschedule(c, it) }
        write(c, list.filter { it.id != id })
    }

    /** Takes a reminder off the list to fire it; null if it is gone (cancelled, or fired already). */
    @Synchronized
    fun take(c: Context, id: Int): Reminder? {
        val list = list(c)
        val r = list.firstOrNull { it.id == id } ?: return null
        write(c, list.filter { it.id != id })
        return r
    }

    private fun norm(s: String) = s.lowercase().replace(Regex("[\\s\\p{P}\\p{S}]"), "")

    // ------------------------------------------------------------------ alarms

    private fun pending(c: Context, id: Int) = PendingIntent.getBroadcast(
        c, id, Intent(c, ReminderReceiver::class.java).setAction(ACTION_FIRE).putExtra(EXTRA_ID, id),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
    )

    /** Whether alarms can go off at the exact minute (otherwise the system may hold them back a few minutes). */
    fun exact(c: Context): Boolean {
        val am = c.getSystemService(AlarmManager::class.java) ?: return false
        return Build.VERSION.SDK_INT < Build.VERSION_CODES.S || am.canScheduleExactAlarms()
    }

    private fun schedule(c: Context, r: Reminder) {
        val am = c.getSystemService(AlarmManager::class.java) ?: return
        val pi = pending(c, r.id)
        try {
            if (exact(c)) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, r.at, pi)
            else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, r.at, pi)
        } catch (e: SecurityException) {
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, r.at, pi)
        }
    }

    private fun unschedule(c: Context, r: Reminder) {
        c.getSystemService(AlarmManager::class.java)?.cancel(pending(c, r.id))
    }

    /**
     * After a restart, an update or a force stop the system has dropped the alarms: set them again,
     * and say the ones whose time went by meanwhile (those more than a day old are let go quietly).
     */
    fun restore(c: Context, now: Long = System.currentTimeMillis()) {
        for (r in list(c)) {
            if (r.at > now) schedule(c, r)
            else take(c, r.id)?.let { if (now - it.at <= 86_400_000L) fire(c, it, late = now - it.at > 2 * 60_000L) }
        }
    }

    /** Takes every alarm back (before a backup replaces the list); [restore] sets them again. */
    fun cancelAlarms(c: Context) = list(c).forEach { unschedule(c, it) }

    // ------------------------------------------------------------------ going off

    fun fire(c: Context, r: Reminder, late: Boolean) {
        notify(c, r, late)
        if (PetService.running) PetService.speak(Lines.reminder(r.text))
    }

    private fun notify(c: Context, r: Reminder, late: Boolean) {
        val nm = c.getSystemService(NotificationManager::class.java) ?: return
        if (nm.getNotificationChannel(CHANNEL) == null) {
            nm.createNotificationChannel(NotificationChannel(CHANNEL, "提醒", NotificationManager.IMPORTANCE_HIGH).apply {
                description = "她答应到点提醒你的事"
            })
        }
        val open = PendingIntent.getActivity(
            c, 3, Intent(c, ChatActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE,
        )
        val text = r.text + if (late) "（原定 ${TimeWords.stamp(r.at, System.currentTimeMillis())}）" else ""
        val snooze = PendingIntent.getBroadcast(
            c, 100_000 + r.id,
            Intent(c, ReminderReceiver::class.java).setAction(ACTION_SNOOZE)
                .putExtra(EXTRA_ID, r.id).putExtra(EXTRA_TEXT, r.text).putExtra(EXTRA_WHO, r.who),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        nm.notify(1000 + r.id, Notification.Builder(c, CHANNEL)
            .setSmallIcon(R.drawable.ic_stat_flower)
            .setContentTitle("${r.who.ifBlank { "Clau娘" }}提醒你")
            .setContentText(text)
            .setStyle(Notification.BigTextStyle().bigText(text))
            .setWhen(r.at)
            .setShowWhen(true)
            .setCategory(Notification.CATEGORY_REMINDER)
            .setAutoCancel(true)
            .setContentIntent(open)
            .addAction(Notification.Action.Builder(null, "10 分钟后再提醒", snooze).build())
            .build())
    }

    /** The "remind me again" button: the same thing once more, [SNOOZE_MS] from now. */
    fun snooze(c: Context, id: Int, text: String, who: String, now: Long = System.currentTimeMillis()): Reminder? {
        c.getSystemService(NotificationManager::class.java)?.cancel(1000 + id)
        return add(c, now + SNOOZE_MS, text, who, now)
    }

    // ------------------------------------------------------------------ talking to the model

    /** The part of the system prompt about reminders. */
    fun prompt(c: Context, now: Long = System.currentTimeMillis()): String {
        val list = list(c).filter { it.at > now }
        val set = if (list.isEmpty()) "现在没有定好的提醒。"
            else "已经定好的提醒：\n" + list.joinToString("\n") { "- " + TimeWords.full(it.at) + " " + it.text }
        // the example is tomorrow at eight, so it never shows a date that has gone by
        val example = Calendar.getInstance().apply {
            timeInMillis = now
            add(Calendar.DAY_OF_YEAR, 1)
            set(Calendar.HOUR_OF_DAY, 8)
            set(Calendar.MINUTE, 0)
        }.timeInMillis
        return "【提醒】$set\n" +
            "{{user}}让你到某个时间提醒一件事时，答应下来，并在回复的最后另起一行写【提醒】加时间和要提醒的事，" +
            "时间写成具体的年月日和几点几分（{{user}}那边的时间，必须在现在之后），例如：【提醒】${TimeWords.machine(example)} 吃药。" +
            "只能定一次性的提醒，每天重复的提醒做不到，要照实说。{{user}}要取消某个提醒时，另起一行写【取消提醒】加那件事。" +
            "这些行不会显示给{{user}}看，到时间会由手机通知并由你说出来。"
    }

    /**
     * A reply with its reminder lines taken out: [set] are (time, what), [cancel] are what to drop,
     * [unclear] are reminder lines whose time could not be read.
     */
    class Extracted(val text: String, val set: List<Pair<Long, String>>, val cancel: List<String>, val unclear: List<String> = emptyList())

    private val setLine = Regex(
        "[【\\[]\\s*提醒\\s*[】\\]][ \\t]*[:：]?[ \\t]*(\\d{4})\\s*[-/.年]\\s*(\\d{1,2})\\s*[-/.月]\\s*(\\d{1,2})\\s*日?[ \\tT]*(\\d{1,2})\\s*[:：点时]\\s*(\\d{1,2})?\\s*分?[ \\t]*([^\\n]*)",
    )
    private val cancelLine = Regex("[【\\[]\\s*取消提醒\\s*[】\\]][ \\t]*[:：]?[ \\t]*([^\\n]*)")
    /** Any other reminder line (a time in words, say): taken out all the same. */
    private val looseLine = Regex("[【\\[]\\s*提醒\\s*[】\\]][ \\t]*[:：]?[ \\t]*([^\\n]*)")

    fun extract(text: String): Extracted {
        val set = mutableListOf<Pair<Long, String>>()
        val cancel = mutableListOf<String>()
        val unclear = mutableListOf<String>()
        var out = cancelLine.replace(text) { m -> m.groupValues[1].trim().takeIf { it.isNotEmpty() }?.let { cancel += it }; "" }
        out = setLine.replace(out) { m ->
            val g = m.groupValues
            val at = time(g[1].toInt(), g[2].toInt(), g[3].toInt(), g[4].toInt(), g[5].toIntOrNull() ?: 0)
            val what = g[6].trim()
            if (at != null && what.isNotEmpty()) set += at to what else unclear += m.value.substringAfter('】').trim()
            ""
        }
        out = looseLine.replace(out) { m -> m.groupValues[1].trim().takeIf { it.isNotEmpty() }?.let { unclear += it }; "" }
        out = out.replace(Regex("\\n{3,}"), "\n\n").trim()
        return Extracted(out, set, cancel, unclear)
    }

    private fun time(y: Int, mo: Int, d: Int, h: Int, mi: Int): Long? {
        if (mo !in 1..12 || d !in 1..31 || h !in 0..24 || mi !in 0..59) return null
        return Calendar.getInstance().apply {
            isLenient = true
            clear()
            set(y, mo - 1, d, h, mi)
        }.timeInMillis
    }

    /** Sets and cancels what she said; returns the notes shown under her reply. */
    fun apply(c: Context, who: String, ex: Extracted, now: Long = System.currentTimeMillis()): List<String> {
        val notes = mutableListOf<String>()
        ex.cancel.forEach { what -> cancel(c, what).forEach { notes += "已取消提醒：${it.text}" } }
        ex.unclear.forEach { notes += "提醒没定上：没看懂时间（$it），可以说得具体一点，比如“明天早上8点提醒我…”" }
        val set = ex.set
        set.take(3).forEach { (at, what) ->
            val r = add(c, at, what, who, now)
            // kept under her reply for good, so the date is written out rather than "tomorrow"
            notes += if (r != null) "⏰ ${TimeWords.dateTime(r.at, now)} 提醒你：${r.text}"
                else "提醒没定上：${TimeWords.dateTime(at, now)} 已经过了，或者太远了（$what）"
        }
        if (set.isNotEmpty() && notes.any { it.startsWith("⏰") }) {
            val nm = c.getSystemService(NotificationManager::class.java)
            if (nm != null && !nm.areNotificationsEnabled()) notes += "通知被关掉了：到时候只有她在屏幕上的时候才会说出来"
        }
        return notes
    }
}

/** Alarms going off. */
class ReminderReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        when (intent.action) {
            Reminders.ACTION_FIRE -> {
                val r = Reminders.take(context, intent.getIntExtra(Reminders.EXTRA_ID, -1)) ?: return
                Reminders.fire(context, r, late = System.currentTimeMillis() - r.at > 10 * 60_000L)
            }
            Reminders.ACTION_SNOOZE -> {
                val text = intent.getStringExtra(Reminders.EXTRA_TEXT) ?: return
                Reminders.snooze(context, intent.getIntExtra(Reminders.EXTRA_ID, -1), text, intent.getStringExtra(Reminders.EXTRA_WHO) ?: "")
            }
        }
    }
}

/** The phone restarted or the app was updated: the alarms are gone and are set again. */
class ReminderRestoreReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        when (intent.action) {
            Intent.ACTION_BOOT_COMPLETED, Intent.ACTION_MY_PACKAGE_REPLACED,
            AlarmManager.ACTION_SCHEDULE_EXACT_ALARM_PERMISSION_STATE_CHANGED -> Reminders.restore(context)
        }
    }
}
