# Don't say "lazy" · 轻音风双语特效字幕

把带时间轴的歌词表变成特效 ASS 字幕，并压制进视频（硬字幕）。

风格：马卡龙配色的“贴纸字”（白字 + 彩色内描边 + 墨色外描边，白底、暗底都清楚）。唱到的字会果冻弹跳，并飘出音符、泡泡和星星。副歌开头有彩带礼炮和彩虹描边。中文译文用霞鹜文楷，逐字晕开，下面有波浪丝带。

| 模式 | 入场 | 演唱中 | 退场 |
|---|---|---|---|
| `verse` 主歌 | 泡泡浮起 + 果冻回弹 | 变色弹跳、音符/泡泡 | 轻飘飘上升缩小 |
| `pre` 导歌 | 彩色打字机 + 光标 | 波浪下划线逐段画出 | 退格删除 |
| `chorus` 副歌 | 从下方蹦入旋转 | 大幅弹跳、星星、冲击环；段落首句彩带礼炮 | 蹦起下落 |
| `flip` 英文 | 翻牌 | 变色弹跳 | 翻转消失 |

## 用法

```bash
# 1) LRC（网易云/QQ音乐可导出）→ 歌词表；有单独译文 LRC 可加 --trans
python3 dsl_fx.py lrc2txt song.lrc > lyrics.txt
# 2) 编辑 lyrics.txt：填中文译文、调整模式/音节
# 3) 预览一段 / 整首压制
python3 dsl_fx.py preview lyrics.txt -i video.mp4 --start 20 --dur 30 -o preview.mp4
python3 dsl_fx.py burn    lyrics.txt -i video.mp4 -o dont_say_lazy_hardsub.mp4
# 只要 ASS 字幕（用播放器外挂）：
python3 dsl_fx.py build   lyrics.txt -o dont_say_lazy_fx.ass
```

依赖：Python 3、ffmpeg（含 libass）。装了 Pillow 时排版更准。
字体：MotoyaLMaru（日文圆体）、Comfortaa（英文）、LXGW WenKai / 霞鹜文楷（中文）、Noto Sans CJK（音符）。
在歌词表里用 `@font_ja 字体名|1` 这种写法可以换字体（`|1` 表示加粗）。

- `demo_lyrics.txt` / `demo.ass`：风格演示。里面的句子是原创占位句，**不是**原曲歌词。
- `lyrics_template.txt`：给真实歌词用的空模板。
