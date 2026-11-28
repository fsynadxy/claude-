# Clau娘更新合集（1.3.0 → 1.5.1）

- `clau-update.html`：Canvas 逐帧绘制的更新合集动画（73 秒，1920×1080），附播放进度条。人物帧来自 App（`a` = Clau娘，`b` = Claudette），立绘来自 `assets/art`。
  场景按原来的时间轴写（`renderScene`），1.2 回顾那段被剪掉：`oldTime`/`newTime` 负责换算；之后是 1.5.1 立绘段和结尾（`renderGallery`、`renderEnding`，直接用成片时间）。
- 内容：开场时间线 → 1.3.0 多会话、更新提醒与覆盖安装 → 1.4.0 语音包 → 1.5.0 语音输入 → 1.5.0 换形象，Claudette 从手机里飞出来自我介绍 → 1.5.1 立绘鉴赏（Clau娘 的立绘；Claudette 从卡片后面探出来问“我的呢？”，Clau娘 回“回 App 里去看”）→ 两人同框。
- `audio/`：全部用 App 里的离线语音合成（`lines.json` 记录文本、声音和时长）：Clau娘 用内置华燕；语音包那段分别是小雅、Melo、Kokoro；“你说”的那句用超文；Claudette 用 Melo。Clau娘 那句“回 App 里去看”合成时写成“回诶屁屁里去看”（华燕不会读英文单词），识别出来正是“回APP里去看”。每句都用 SenseVoice 回听核对过。
- `Clau娘更新合集-1.3到1.5.1.mp4`：导出的成片（H.264 + AAC）。

重新导出：

```
python3 serve_utf8.py .
node export.js "$PWD" "$PWD/Clau娘更新合集-1.3到1.5.1.mp4"
```
