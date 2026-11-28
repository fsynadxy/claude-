package com.orangeflower.pet

import java.util.Calendar
import kotlin.random.Random

/** What she says. Short lines: the bubble fits about two lines of eleven characters. */
object Lines {

    /** Whether the current look carries a book; lines about the book are swapped out when not. */
    @Volatile var book = true

    private fun pickBook(withBook: List<String>, without: List<String>) = if (book) withBook else without

    fun greeting(): String = when (Calendar.getInstance().get(Calendar.HOUR_OF_DAY)) {
        in 5..9 -> "早安。……还有点困。"
        in 10..11 -> "上午好，今天也一起努力吧。"
        in 12..13 -> "午安，记得吃饭哦。"
        in 14..17 -> "下午好，要来杯茶吗？"
        in 18..22 -> "晚上好，今天辛苦了。"
        else -> "这么晚了……还不睡吗？"
    }

    val poke get() = pickBook(listOf("嗯？", "干什么呀。", "……在看书呢。", "别戳啦。", "有事吗？"),
        listOf("嗯？", "干什么呀。", "……在发呆呢。", "别戳啦。", "有事吗？"))
    val angry get() = pickBook(listOf("再戳就生气了！", "哼。", "书可是很硬的哦。"),
        listOf("再戳就生气了！", "哼。", "裙子都被你弄皱了。"))
    val sad = listOf("……欺负人。", "呜……")
    val pat = listOf("……嗯。", "再一下下也可以。", "头发要乱了啦。")
    val shy = listOf("够、够了吧……", "好啦好啦……")
    val happy get() = pickBook(listOf("嘿嘿。", "今天心情不错。", "找到一本好书了。"),
        listOf("嘿嘿。", "今天心情不错。", "裙摆转起来很好看吧。"))
    val drag = listOf("放我下来……", "要去哪里？", "有点高……")
    val dizzy = listOf("世界在转……", "头好晕……")
    val wake = listOf("唔……再睡五分钟。", "我没睡着哦。", "……刚才在想事情。")
    private val chatterCommon = listOf(
        "今天也要好好喝水哦。",
        "要休息一下眼睛吗？",
        "我在这里陪你。",
        "外面的天气怎么样？",
        "累了就伸个懒腰吧。",
    )
    val chatter get() = chatterCommon + pickBook(listOf("这本书还没看完。", "……嗯，这一页很好看。"),
        listOf("光着脚走来走去，好舒服。", "……这朵花送你。"))
    val takeoff = listOf("起飞！", "键盘给你～", "让开让开！", "零档起飞！")
    val chatOpen = listOf("嗯，想聊什么？", "我在听。", "说吧。")
    val rest = listOf("坐太久啦，起来走走吧。", "眼睛也要休息一下哦。", "该喝口水了。")

    fun pick(list: List<String>): String = list[Random.nextInt(list.size)]
}
