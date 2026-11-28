# Clau娘更新合集（1.2.0 → 1.5.0）

- `clau-update.html`：Canvas 逐帧绘制的更新合集动画（72 秒，1920×1080），附播放进度条。人物帧来自 App（`a` = Clau娘，`b` = Claudette）。
- 内容：开场时间线 → 1.2.0 回顾（连点三下识图）→ 1.3.0 多会话、更新提醒与覆盖安装 → 1.4.0 语音包 → 1.5.0 语音输入 → 1.5.0 换形象，Claudette 从手机里飞出来自我介绍 → 两人同框。
- `audio/`：全部用 App 里的离线语音合成（`lines.json` 记录文本、声音和时长）：Clau娘 用内置华燕；语音包那段分别是小雅、Melo、Kokoro；“你说”的那句用超文；Claudette 用 Kokoro 的 40 号女声。每句都用 SenseVoice 回听核对过。
- `Clau娘更新合集-1.2到1.5.mp4`：导出的成片（H.264 + AAC）。

重新导出：

```
python3 serve_utf8.py .
node export.js "$PWD" "$PWD/Clau娘更新合集-1.2到1.5.mp4"
```
