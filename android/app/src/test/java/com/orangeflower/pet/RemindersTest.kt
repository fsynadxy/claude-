package com.orangeflower.pet

import android.app.AlarmManager
import android.app.Application
import android.app.NotificationManager
import android.content.Intent
import android.os.Looper
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.shadows.ShadowAlarmManager
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.util.Calendar

class ReminderLinesTest {
    private fun at(y: Int, mo: Int, d: Int, h: Int, mi: Int) = Calendar.getInstance().apply { clear(); set(y, mo - 1, d, h, mi) }.timeInMillis

    @Test fun reminderLinesAreTakenOut() {
        val ex = Reminders.extract("【开心】好，明早叫你。\n【提醒】2026-12-14 08:00 吃药")
        assertEquals("【开心】好，明早叫你。", ex.text)
        assertEquals(listOf(at(2026, 12, 14, 8, 0) to "吃药"), ex.set)
    }

    @Test fun otherWaysOfWritingTheTimeAreRead() {
        assertEquals(listOf(at(2026, 12, 14, 8, 0) to "开会"), Reminders.extract("【提醒】2026年12月14日 8点 开会").set)
        assertEquals(listOf(at(2026, 1, 2, 21, 30) to "给妈妈打电话"), Reminders.extract("[提醒]：2026/1/2 21:30 给妈妈打电话").set)
        assertEquals(listOf(at(2026, 12, 14, 7, 5) to "出门"), Reminders.extract("【提醒】2026-12-14 7:05出门").set)
    }

    @Test fun cancellingAndUnreadableTimes() {
        val ex = Reminders.extract("【平静】好，不提醒了。\n【取消提醒】吃药\n【提醒】明天早上 吃药")
        assertEquals("【平静】好，不提醒了。", ex.text)
        assertEquals(listOf("吃药"), ex.cancel)
        assertTrue(ex.set.isEmpty())
        assertEquals(listOf("明天早上 吃药"), ex.unclear)
    }

    @Test fun ordinaryTextIsLeftAlone() {
        val ex = Reminders.extract("【思考】提醒你一下，明天要降温哦。")
        assertEquals("【思考】提醒你一下，明天要降温哦。", ex.text)
        assertTrue(ex.set.isEmpty() && ex.cancel.isEmpty() && ex.unclear.isEmpty())
    }
}

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class RemindersTest {
    private val app: Application get() = RuntimeEnvironment.getApplication()
    private val alarms get() = shadowOf(app.getSystemService(AlarmManager::class.java))
    private val notifications get() = shadowOf(app.getSystemService(NotificationManager::class.java))
    private val hour = 3_600_000L

    @Before fun setUp() = ShadowAlarmManager.setCanScheduleExactAlarms(true)
    @After fun tearDown() = ShadowAlarmManager.reset()

    private fun idle() = shadowOf(Looper.getMainLooper()).idle()

    @Test fun aReminderIsScheduledAndGoesOffOnce() {
        val now = System.currentTimeMillis()
        val r = Reminders.add(app, now + 2 * hour, "吃药", "Claude大小姐")!!
        val alarm = alarms.scheduledAlarms.single()
        assertEquals(now + 2 * hour, alarm.triggerAtMs)
        assertEquals(ShadowAlarmManager.WINDOW_EXACT, alarm.windowLengthMs)
        assertTrue(alarm.isAllowWhileIdle)

        alarms.fireAlarm(alarm)
        idle()
        val posted = notifications.allNotifications.single()
        assertEquals("Claude大小姐提醒你", posted.extras.getString("android.title"))
        assertEquals("吃药", posted.extras.getString("android.text"))
        assertTrue(Reminders.list(app).isEmpty())
        // a second delivery finds nothing to say
        app.sendBroadcast(Intent(app, ReminderReceiver::class.java).setAction(Reminders.ACTION_FIRE).putExtra(Reminders.EXTRA_ID, r.id))
        idle()
        assertEquals(1, notifications.allNotifications.size)
    }

    @Test fun remindMeAgainInTenMinutes() {
        val now = System.currentTimeMillis()
        val r = Reminders.add(app, now + hour, "吃药", "Claudette", now)!!
        alarms.fireAlarm(alarms.scheduledAlarms.single())
        idle()
        val posted = notifications.allNotifications.single()
        val action = posted.actions.single()
        assertEquals("10 分钟后再提醒", action.title.toString())
        action.actionIntent.send()
        idle()
        val again = Reminders.list(app).single()
        assertEquals("吃药", again.text)
        assertEquals("Claudette", again.who)
        assertTrue(again.at - System.currentTimeMillis() in (Reminders.SNOOZE_MS - 60_000L)..Reminders.SNOOZE_MS)
        assertTrue(again.id != r.id)
        assertTrue(notifications.allNotifications.isEmpty())   // the first one is put away
    }

    @Test fun withoutExactAlarmsItIsStillSet() {
        ShadowAlarmManager.setCanScheduleExactAlarms(false)
        Reminders.add(app, System.currentTimeMillis() + hour, "出门", "")
        val alarm = alarms.scheduledAlarms.single()
        assertTrue(alarm.isAllowWhileIdle)
        assertFalse(Reminders.exact(app))
    }

    @Test fun pastFarAndRepeatedTimesAreHandled() {
        val now = System.currentTimeMillis()
        assertNull(Reminders.add(app, now - hour, "过去的事", "", now))
        assertNull(Reminders.add(app, now + 500L * 86_400_000L, "太远的事", "", now))
        val a = Reminders.add(app, now + hour, "喝水", "", now)
        assertEquals(a, Reminders.add(app, now + hour, "喝水", "", now))
        assertEquals(1, Reminders.list(app).size)
    }

    @Test fun cancelledRemindersLoseTheirAlarm() {
        val now = System.currentTimeMillis()
        Reminders.add(app, now + hour, "吃药", "", now)
        Reminders.add(app, now + 2 * hour, "开会", "", now)
        assertEquals(listOf("吃药"), Reminders.cancel(app, "吃药").map { it.text })
        assertEquals(listOf("开会"), Reminders.list(app).map { it.text })
        assertEquals(1, alarms.scheduledAlarms.size)
    }

    @Test fun afterARestartFutureOnesAreSetAndMissedOnesSaid() {
        val now = System.currentTimeMillis()
        Reminders.add(app, now + hour, "一点", "", now)
        Reminders.add(app, now + 2 * hour, "两点", "", now)
        Reminders.add(app, now + 3 * hour, "三点", "", now)
        // the phone was off until half past two: two went by and are said late, one is still to come
        Reminders.restore(app, now + 5 * hour / 2)
        assertEquals(2, notifications.allNotifications.size)
        assertTrue(notifications.allNotifications.all { (it.extras.getString("android.text") ?: "").contains("原定") })
        assertEquals(listOf("三点"), Reminders.list(app).map { it.text })
        assertTrue(alarms.scheduledAlarms.any { it.triggerAtMs == now + 3 * hour })

        Reminders.add(app, now + 4 * hour, "四点", "", now)
        // back 27½ hours on: three o'clock is more than a day late and let go, four o'clock is still said
        Reminders.restore(app, now + 27 * hour + 30 * 60_000L)
        assertEquals(3, notifications.allNotifications.size)
        assertTrue(Reminders.list(app).isEmpty())
    }

    @Test fun theyTravelInBackups() {
        val now = System.currentTimeMillis()
        Reminders.add(app, now + hour, "吃药", "", now)
        val out = ByteArrayOutputStream()
        Backup.export(app, out, false, "1.6.0")
        Reminders.cancel(app, "吃药")
        val mine = Reminders.add(app, now + 2 * hour, "这台手机上的", "", now)!!
        Backup.stage(app, ByteArrayInputStream(out.toByteArray()))
        Backup.applyStaged(app)
        assertEquals(listOf("吃药"), Reminders.list(app).map { it.text })
        val times = alarms.scheduledAlarms.map { it.triggerAtMs }
        assertTrue(times.toString(), now + hour in times)
        // the alarm of the list that was replaced is gone (its id may now belong to another reminder)
        assertFalse(times.toString(), mine.at in times)
    }
}

/** The whole way: her reply sets a reminder, the line is not shown, and the next prompt knows about it. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class ReminderRoundTripTest {
    private val app: Application get() = RuntimeEnvironment.getApplication()
    private lateinit var server: FakeModelServer

    @Before fun setUp() {
        server = FakeModelServer()
        ChatConfig.save(app, ChatConfig.CUSTOM, "test-model", "", "小明", server.base, ChatConfig.FORMAT_OPENAI)
    }

    @After fun tearDown() = server.close()

    private fun ask(text: String): Reply {
        var got: Result<Reply>? = null
        ChatClient.ask(app, CardStore.active(app), text) { got = it }
        waitFor { got != null }
        return got!!.getOrThrow()
    }

    @Test fun herReplySetsAReminder() {
        val t = Calendar.getInstance().apply { add(Calendar.DAY_OF_YEAR, 1); set(Calendar.HOUR_OF_DAY, 8); set(Calendar.MINUTE, 0) }
        val line = "%d-%02d-%02d 08:00".format(t.get(Calendar.YEAR), t.get(Calendar.MONTH) + 1, t.get(Calendar.DAY_OF_MONTH))
        server.reply = "【开心】好，明早八点叫你。\n【提醒】$line 吃药"
        val r = ask("明早8点提醒我吃药")
        assertEquals("【开心】好，明早八点叫你。", r.text)
        val note = "⏰ " + TimeWords.dateTime(t.timeInMillis, System.currentTimeMillis()) + " 提醒你：吃药"
        assertTrue(note, note.endsWith(" 8:00 提醒你：吃药"))
        assertEquals(listOf(note), r.memoryNotes)
        assertNotNull(Reminders.list(app).singleOrNull { it.text == "吃药" })
        assertEquals(note, ChatStore.load(app, CardStore.active(app).id).last().note)

        server.reply = "【平静】嗯。"
        ask("还有别的提醒吗")
        val system = server.messages(1).first().second
        assertTrue(system, system.contains("已经定好的提醒") && system.contains("吃药"))
        assertTrue(system, system.contains("例如：【提醒】$line 吃药"))   // the example is tomorrow at eight
    }
}
