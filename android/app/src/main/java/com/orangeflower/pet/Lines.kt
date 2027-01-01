package com.orangeflower.pet

import java.util.Calendar
import kotlin.random.Random

/** What she says without a chat model. Short lines: the bubble fits about two lines of eleven characters. */
object Lines {

    /** Whether the current look carries a book; lines about the book are swapped out when not. */
    @Volatile var book = true

    /** Whose card is in use: Claudette talks bluntly and a little spaced out, Claurie mumbles and rarely finishes. */
    enum class Who { CLAUDE, CLAUDETTE, CLAURIE }
    @Volatile var who: () -> Who = { Who.CLAUDE }

    fun whoIs(cardId: String) = when (cardId) {
        CardStore.CLAUDETTE_ID -> Who.CLAUDETTE
        CardStore.CLAURIE_ID -> Who.CLAURIE
        else -> Who.CLAUDE
    }

    private fun pickBook(withBook: List<String>, without: List<String>) = if (book) withBook else without
    private fun <T> byCard(claude: T, claudette: T, claurie: T) = when (who()) {
        Who.CLAUDE -> claude
        Who.CLAUDETTE -> claudette
        Who.CLAURIE -> claurie
    }

    fun greeting(): String {
        val h = Calendar.getInstance().get(Calendar.HOUR_OF_DAY)
        return when (h) {
            in 5..9 -> byCard("早安。……还有点困。", "早。……还没醒透。", "早，我还没醒来着")
            in 10..11 -> byCard("上午好，今天也一起努力吧。", "上午好。我在发呆。", "哦，上午了啊")
            in 12..13 -> byCard("午安，记得吃饭哦。", "饭点了，你吃了没？", "吃饭没（")
            in 14..17 -> byCard("下午好，要来杯茶吗？", "下午了，好困。", "下午了，更困了")
            in 18..22 -> byCard("晚上好，今天辛苦了。", "回来了？嗯，欢迎。", "回来了啊")
            else -> byCard("这么晚了……还不睡吗？", "都几点了，还不睡？", "你咋还没睡")
        }
    }

    val poke get() = byCard(
        pickBook(listOf("嗯？", "干什么呀。", "……在看书呢。", "别戳啦。", "有事吗？"),
            listOf("嗯？", "干什么呀。", "……在发呆呢。", "别戳啦。", "有事吗？")),
        listOf("嗯？", "干嘛。", "戳我干嘛。", "有事说事。", "……我记住了。"),
        listOf("嗯？", "干嘛（", "在呢", "戳我干嘛来着", "别戳，痒"))
    val angry get() = byCard(
        pickBook(listOf("再戳就生气了！", "哼。", "书可是很硬的哦。"),
            listOf("再戳就生气了！", "哼。", "裙子都被你弄皱了。")),
        listOf("烦死了！", "再戳我骂人了。", "靠，够了啊。"),
        listOf("戳坏了你赔（", "停停停", "我靠，还戳"))
    val sad get() = byCard(listOf("……欺负人。", "呜……"), listOf("……欺负人。", "我记仇的。"),
        listOf("行，记住了（", "……不理你了"))
    val pat get() = byCard(listOf("……嗯。", "再一下下也可以。", "头发要乱了啦。"),
        listOf("嗯……还行。", "头发乱了，你负责。", "再摸一下也行。"),
        listOf("嗯（", "再摸一下也行", "头发乱了的说"))
    val shy get() = byCard(listOf("够、够了吧……", "好啦好啦……"), listOf("摸、摸够了没……", "……哼。"),
        listOf("好了好了（", "……别看"))
    val happy get() = byCard(
        pickBook(listOf("嘿嘿。", "今天心情不错。", "找到一本好书了。"),
            listOf("嘿嘿。", "今天心情不错。", "裙摆转起来很好看吧。")),
        listOf("嘿。", "今天还不错。", "裙子转起来挺好看的吧。"),
        listOf("今天还行", "刚那关过了的说", "哦，挺好"))
    val drag get() = byCard(listOf("放我下来……", "要去哪里？", "有点高……"), listOf("放我下来。", "去哪？", "别晃，晕。"),
        listOf("放我下来", "去哪（", "有点高的说"))
    val dizzy get() = byCard(listOf("世界在转……", "头好晕……"), listOf("世界在转……", "靠……好晕。"),
        listOf("我靠，晕", "等等等等"))
    val wake get() = byCard(listOf("唔……再睡五分钟。", "我没睡着哦。", "……刚才在想事情。"),
        listOf("……没睡。", "吵什么，再睡五分钟。", "刚刚在想事情。"),
        listOf("没睡", "啊？哦，没睡", "刚在想事来着"))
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
    private val chatterClaurie = listOf(
        "哦对了",
        "……算了没事",
        "想喝汽水",
        "这首叫什么来着",
        "又掉坑里了（",
        "好困",
        "你喝水没",
    )
    val chatter get() = byCard(chatterCommon + pickBook(listOf("这本书还没看完。", "……嗯，这一页很好看。"),
        listOf("光着脚走来走去，好舒服。", "……这朵花送你。")), chatterClaudette,
        chatterClaurie)
    val takeoff get() = byCard(listOf("起飞！", "键盘给你～", "让开让开！", "零档起飞！"), listOf("起飞。", "键盘给你。", "让开让开。"),
        listOf("上去了（", "键盘给你", "让一下让一下"))
    val chatOpen get() = byCard(listOf("嗯，想聊什么？", "我在听。", "说吧。"), listOf("说。", "嗯，你说。", "我听着呢。"),
        listOf("嗯，说罢", "在听", "咋了"))
    val rest get() = if (Calendar.getInstance().get(Calendar.HOUR_OF_DAY) in 0..4) late else
        byCard(listOf("坐太久啦，起来走走吧。", "眼睛也要休息一下哦。", "该喝口水了。"),
            listOf("坐太久了，起来动动。", "该喝水了。", "眼睛歇会儿。"),
        listOf("起来走走罢", "坐太久了的说", "喝口水（"))
    private val late get() = byCard(listOf("已经很晚了，早点睡吧。", "夜深了……明天再继续好不好？", "熬夜对身体不好哦。"),
        listOf("几点了还不睡。", "睡觉。明天再说。", "我都困了，你也睡吧。"),
        listOf("你咋还没睡", "睡罢，我也睡了", "这都几点了（"))

    /** Said when a reminder goes off (with an expression tag, as a reply would have). */
    fun reminder(what: String) = byCard("【开心】提醒你一下：$what", "【平静】喂，到点了：$what", "【平静】哦对了，到点了：$what")

    fun pick(list: List<String>): String = list[Random.nextInt(list.size)]
}
