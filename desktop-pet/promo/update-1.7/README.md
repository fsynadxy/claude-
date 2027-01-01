# Clau娘 1.7.0 更新短片

三分四十一秒。Claude 和 Claudette（旧版画风）在台上把 1.5.1 到 1.6.1 一版一版讲过去，讲到 1.7 的时候 Claurie 从天上掉下来，被捆进被子里审了一顿，然后被派去干活：把她俩塞进衣柜，出来就是新版。最后是新旧对比、切换开关和 1.7.0 的其他改动。片尾黑屏用文字附上 1.7.0.1、1.7.0.2 的说明，右上角是三个人的线稿脑袋，各用自己发色的橙，两帧来回动（`assets/head_*.webp`，从 `generated/lineart/` 的线稿裁的）。

- `Clau娘更新短片-1.5.1到1.7.0.mp4`：成片，1920×1080，30 帧。
- `film.html`：画面，用 Canvas 画，蜡笔笔触用的是 `../claurie/crayon.js`。三个人用的是 `assets/` 里的动作帧：`c_` Claude、`d_` Claudette、`r_` Claurie，`oc_`、`od_` 是前两位的旧版。
- `build_timeline.py`：台词、字幕位置和每段的时间，写进 `timeline.json`。改词改节奏都在这里。
- `mix.py`：合成音乐和音效，和 `audio/lines/` 的台词混成 `audio/mix.wav`（不进仓库）。
- 台词全部是离线模型合成的 AI 语音，就是应用里那三个声音：Claude 用华燕，Claudette 用 Melo，Claurie 用她自己的。
- 字体：钟齐志莽行书（Zhi Mang Xing，SIL OFL 1.1），`assets/zhimangxing.woff2` 只留了片里用到的字；加了新字要用 `font.py` 重新裁一份。

重新导出：

```
python3 build_timeline.py && python3 mix.py
python3 serve_utf8.py ..                 # 从上一级目录提供页面，因为用到了 ../claurie/crayon.js
node export.js out.mp4 4                 # 分 4 段并行渲染，再接上声音
ffmpeg -i out.mp4 -c:v libx264 -preset medium -crf 26 -tune animation -c:a copy -movflags +faststart 成片.mp4   # 直接导出的有两百来 MB，压到 61 MB
node stills.js 输出目录 12.5 40 93.5       # 只看某几秒的画面
```

## 封面

`cover/Clau娘更新短片-封面.png`（1920×1080）：用片子自己的画法和三个人的动作图搭的，由 `film.html` 里的 `cover()` 画出来。开着 `serve_utf8.py` 时运行 `node cover.js 输出.png` 可以重新导出；后面加 `4:3` 是另外排的 4:3 版（`cover/Clau娘更新短片-封面-4比3.png`，1920×1440）。
