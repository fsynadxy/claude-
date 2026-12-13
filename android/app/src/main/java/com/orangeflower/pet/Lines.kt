package com.orangeflower.pet

import java.util.Calendar
import kotlin.random.Random

/** What she says without a chat model. Short lines: the bubble fits about two lines of eleven characters. */
object Lines {

    /** Whether the current look carries a book; lines about the book are swapped out when not. */
    @Volatile var book = true

    /** Whether the active card is Claudette, who talks bluntly and a little spaced out. */
    @Volatile var blunt: () -> Boolean = { false }

    private fun pickBook(withBook: List<String>, without: List<String>) = if (book) withBook else without
    private fun <T> byCard(clau: T, claudette: T) = if (blunt()) claudette else clau

    fun greeting(): String {
        val h = Calendar.getInstance().get(Calendar.HOUR_OF_DAY)
        return if (blunt()) when (h) {
            in 5..9 -> "早。……还没醒透。"
            in 10..11 -> "上午好。我在发呆。"
            in 12..13 -> "饭点了，你吃了没？"
            in 14..17 -> "下午了，好困。"
            in 18..22 -> "回来了？嗯，欢迎。"
            else -> "都几点了，还不睡？"
        } else when (h) {
            in 5..9 -> "早安。……还有点困。"
            in 10..11 -> "上午好，今天也一起努力吧。"
            in 12..13 -> "午安，记得吃饭哦。"
            in 14..17 -> "下午好，要来杯茶吗？"
            in 18..22 -> "晚上好，今天辛苦了。"
            else -> "这么晚了……还不睡吗？"
        }
    }

    val poke get() = byCard(
        pickBook(listOf("嗯？", "干什么呀。", "……在看书呢。", "别戳啦。", "有事吗？"),
            listOf("嗯？", "干什么呀。", "……在发呆呢。", "别戳啦。", "有事吗？")),
        listOf("嗯？", "干嘛。", "戳我干嘛。", "有事说事。", "……我记住了。"))
    val angry get() = byCard(
        pickBook(listOf("再戳就生气了！", "哼。", "书可是很硬的哦。"),
            listOf("再戳就生气了！", "哼。", "裙子都被你弄皱了。")),
        listOf("烦死了！", "再戳我骂人了。", "靠，够了啊。"))
    val sad get() = byCard(listOf("……欺负人。", "呜……"), listOf("……欺负人。", "我记仇的。"))
    val pat get() = byCard(listOf("……嗯。", "再一下下也可以。", "头发要乱了啦。"),
        listOf("嗯……还行。", "头发乱了，你负责。", "再摸一下也行。"))
    val shy get() = byCard(listOf("够、够了吧……", "好啦好啦……"), listOf("摸、摸够了没……", "……哼。"))
    val happy get() = byCard(
        pickBook(listOf("嘿嘿。", "今天心情不错。", "找到一本好书了。"),
            listOf("嘿嘿。", "今天心情不错。", "裙摆转起来很好看吧。")),
        listOf("嘿。", "今天还不错。", "裙子转起来挺好看的吧。"))
    val drag get() = byCard(listOf("放我下来……", "要去哪里？", "有点高……"), listOf("放我下来。", "去哪？", "别晃，晕。"))
    val dizzy get() = byCard(listOf("世界在转……", "头好晕……"), listOf("世界在转……", "靠……好晕。"))
    val wake get() = byCard(listOf("唔……再睡五分钟。", "我没睡着哦。", "……刚才在想事情。"),
        listOf("……没睡。", "吵什么，再睡五分钟。", "刚刚在想事情。"))
    private val chatterCommon = listOf(
        "今天也要好好喝水哦。",
        "要休息一下眼睛吗？",
        "我在这里陪你。",
        "外面的天气怎么样？",
        "累了就伸个懒腰吧。",
    )
    private val chatterClaudette = listOf(
        "冰橘子汽水，想喝。",
        "你喝水了没？",
        "光脚踩屏幕，凉凉的。",
        "发呆中，勿扰。",
        "眼睛酸了就闭一会儿。",
        "……刚才想说什么来着。",
    )
    val chatter get() = byCard(chatterCommon + pickBook(listOf("这本书还没看完。", "……嗯，这一页很好看。"),
        listOf("光着脚走来走去，好舒服。", "……这朵花送你。")), chatterClaudette)
    val takeoff get() = byCard(listOf("起飞！", "键盘给你～", "让开让开！", "零档起飞！"), listOf("起飞。", "键盘给你。", "让开让开。"))
    val chatOpen get() = byCard(listOf("嗯，想聊什么？", "我在听。", "说吧。"), listOf("说。", "嗯，你说。", "我听着呢。"))
    val rest get() = if (Calendar.getInstance().get(Calendar.HOUR_OF_DAY) in 0..4) late else
        byCard(listOf("坐太久啦，起来走走吧。", "眼睛也要休息一下哦。", "该喝口水了。"),
            listOf("坐太久了，起来动动。", "该喝水了。", "眼睛歇会儿。"))
    private val late get() = byCard(listOf("已经很晚了，早点睡吧。", "夜深了……明天再继续好不好？", "熬夜对身体不好哦。"),
        listOf("几点了还不睡。", "睡觉。明天再说。", "我都困了，你也睡吧。"))

    /** Said when a reminder goes off (with an expression tag, as a reply would have). */
    fun reminder(what: String) = if (blunt()) "【平静】喂，到点了：$what" else "【开心】提醒你一下：$what"

    fun pick(list: List<String>): String = list[Random.nextInt(list.size)]
}
