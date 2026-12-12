# Don't say "lazy" · 留白排版 · 动态字 歌词字幕

把歌词压进《轻音少女》ED「Don't say "lazy"」的视频（硬字幕）。整首单语，只用原词。

## 效果

- **按画面留白排版**：每一句都分析它播放期间的画面，在左下、右下、左上、右上、左右两侧竖排等位置里挑最空的一块，并且不和前两句重叠。
- **自适应、克制的配色**：暗画面用白字配墨色晕边，亮画面用墨字配白色晕边。点缀色只用低饱和的灰粉、灰蓝、灰绿、沙色和灰紫，用在演唱进度细线等小地方。
- **逐字点亮**：没唱到的字半透明，唱到时点亮并轻轻弹一下。字在屏幕上缓慢漂移，横排有时带一点倾斜。
- **副歌主句做成海报式两行**：上行小字「Please don't say」，下行大字「"You are lazy"」。
- **语义动态字**：

| 关键词 | 动效 |
|---|---|
| lazy | 字母依次犯困躺倒，飘出 zzz |
| crazy | 放大，抽风般乱抖，停下后保持歪斜 |
| 見えない | 唱到前是空心字，唱到才填实 |
| バタ足 | 字上下交替扑腾 |
| ピッチ（外れる） | 三个字高低错位，像走音 |
| 赤点（Red Point） | 全片唯一的红色：盖一个红点，上方加注音 Red Point |
| 美 | 放大，背后展开孔雀扇 |
| 砕け / 割れた | 字裂成 4 块 / 2 块 |
| 全力 | 放大并重击 |
| 七変化 | 快速换色并翻转 |
| 眠って / 休憩 / 翼 | 打瞌睡变暗 / 坐下沉 / 向上飞 |
| 他人（ひと） | 注音 |

## 流程

```bash
# 1) Whisper 识别音轨（逐词时间戳）
#    用 faster-whisper 的 medium / large-v3 各跑一遍，输出 JSON：[{start,end,text,words:[{s,e,w}]}]
# 2) 歌词（每行一句）对齐到识别结果 → 逐字时间轴
python3 align.py lyrics_raw.txt large.json medium.json > lyrics_timed.txt
#    对不上的句子会在标准错误输出里列出，手动补时间
# 3) 压制（自动分析画面留白）
python3 dsl_fx.py burn lyrics_timed.txt -i src.mp4 -o out.mp4 --crf 17 --preset slow
#    只渲染一段：--start 60 --dur 20；只要 ASS：dsl_fx.py build lyrics_timed.txt --video src.mp4 -o out.ass
```

歌词表格式：`start | end | layout | 文本`

- 文本里用 `/` 分音节，`<厘秒>` 写时长；`他人（ひと）` 这种括号写法会渲染成注音。
- `layout` 写 `auto` 就自动排版，也可以手动指定 `bl br bc tl tr tc ml mr vl vr`（b/t/m 是下/上/中，l/r/c 是左/右/居中，v 是竖排）。
- 头部可以写 `@title`、`@title_sub`、`@title_time`、`@end_time`，用来显示片头和片尾的标题标签。

依赖：Python 3、numpy、ffmpeg（含 libass）、Pillow；对齐还需要 pykakasi。
字体：MotoyaLMaru（日文圆体）、Comfortaa（英文）、Noto Sans CJK（备用）。
