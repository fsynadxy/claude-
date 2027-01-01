# 短片（）

Claurie 自己的一分多钟小短片：睡觉被戳醒、出门、听歌、打游戏、喝汽水、吃了不知道谁的蛋糕、半夜。没有剧情（

- `Claurie-短片.mp4`：成片，1920×1080，30 帧。
- `film.html` + `crayon.js`：画面，全部用 Canvas 画，笔触照着她动作帧的蜡笔风格来。她本人用的是 `assets/` 里的高清动作帧。
- `build_timeline.py`：台词、字的位置和每段的时间，写进 `timeline.json`。改词改节奏都在这里。
- `mix.py`：合成音乐和音效，和 `audio/lines/` 的台词混成 `audio/mix.wav`（不进仓库）。
- 台词是 ZipVoice 离线模型合成的 Claurie 声音（AI 语音），没有用到原始录音。
- 字体：钟齐志莽行书（Zhi Mang Xing，SIL OFL 1.1），`assets/zhimangxing.woff2` 只留了片里用到的字；加了新字要重新裁一份。

重新导出：

```
python3 build_timeline.py && python3 mix.py
python3 serve_utf8.py . &
node export.js Claurie-短片.mp4
```

## 封面

`cover/Claurie-短片-封面.png`（1920×1080）：底图由 Krea2 生成（AI 绘图），标题用钟齐志莽行书另外写上去，`坐垫-无字.jpg` 是没有标题的底图（1280×720）。`备用-月夜蛋糕` 是没用上的另一版。
