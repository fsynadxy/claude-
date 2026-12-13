# Don't say "lazy" · 聚散动态歌词字幕（v3）

把动态歌词压进《轻音少女》ED「Don't say "lazy"」的视频（硬字幕，单语原词）。

## 动效词汇表

入场和退场成对使用。每一句由“导演”根据句子性格、排版形状挑选，并尽量不和前几句重复。

| 入场 | 退场 | 说明 |
|---|---|---|
| 聚拢 gather | 飘散 scatter | 散在四周的字带缓动聚回原位；退场时向外飘散并化成粉尘。副歌主句固定用这一组 |
| 旋涡 swirl | 卷走 vortex | 绕整句中心螺旋收拢 / 卷走 |
| 粒子凝聚 particles | 化尘 dust | 光点先聚成字再弹出 / 字溶解成粉尘和花瓣 |
| 波浪 wave | 上浮 float | 逐字从下方升起，带回弹 |
| 景深 zoom | 穿镜 zoomout | 从镜头前推近对焦 / 冲出镜头 |
| 坠落 drop | 落下 fall | 带重力加速，落地后回弹、压扁 |
| 滑入 slide | 风吹 wind | 速度拉伸着滑入 / 被风吹走 |
| 翻牌 flip | 翻走 flipout | 3D 翻转 |
| 书写 write | 擦除 wipe | 逐字被“写”出来，带笔尖光点 |
| 墨晕 ink | 墨散 inkout | 从模糊中晕开，像墨滴在纸上 |
| 弧行 orbit | 弧去 orbitout | 沿拱形弧或微笑弧滑入 / 滑出 |
| 解码 scramble | 飘散 scatter | 先闪过一串乱码再落定 |

停留期间，整句字像水波一样轻轻起伏；演唱时逐字从左到右（竖排从上到下）扫亮；副歌句唱到时有细圆环扩散。

**缓动的实现**：给每个字设一个 4 万像素外的旋转中心，转零点几度，看起来就近似直线平移。这样 `\t` 的加速参数就成了缓动曲线，ASS 里也能做出 ease-in、ease-out 和回弹。

## 字体随句子性格

- 主歌：Klee One，铅笔手写体，像课后笔记本上的字。
- 四字熟语句（従順忠実、絶体絶命、五臓六腑……）：Noto Serif CJK JP 明朝。
- 副歌：M PLUS 1 ExtraBold 配 Montserrat。
- lazy / crazy：Dancing Script 花体。

## 排版

每句按画面留白自动选位置：横排（左下、右下、左上、右上等）、左右竖排、顶部拱形弧、底部微笑弧，副歌主句用双行海报式排版。画面暗用白字，画面亮用墨字。

## 关键词动效

- lazy：犯困躺倒，飘出 zzz。
- crazy：乱抖。
- 見えない：唱到前是空心字。
- バタ足：上下扑腾。
- ピッチ：高低错位，像走音。
- 赤点：全片唯一的红色，盖一个红点，加注音 Red Point。
- 美：背后开孔雀扇。
- 砕け / 割れた：字碎开。
- 七変化：快速换色并翻转。
- 眠って：打瞌睡变暗。

## 流程

```bash
python3 align.py lyrics_raw.txt large.json medium.json > lyrics_timed.txt   # Whisper 识别结果 → 逐字时间轴
python3 dsl_fx.py burn lyrics_timed.txt -i src.mp4 -o out.mp4 --crf 18 --preset slow
python3 dsl_fx.py burn lyrics_timed.txt -i src.mp4 -o part.mp4 --start 60 --dur 20   # 只渲染一段
```

歌词表格式：`start | end | layout | 文本`

- `layout` 写 `auto` 就自动排版，也可以手动指定：`bl br bc tl tr tc ml mr`（横排）、`vl vr`（竖排）、`at ab`（拱形弧、微笑弧）。
- 文本里用 `/` 分音节，`<厘秒>` 写时长；`他人（ひと）` 这种括号写法会渲染成注音。

依赖：Python 3、numpy、Pillow、ffmpeg（含 libass）；对齐还需要 pykakasi 和 faster-whisper。
