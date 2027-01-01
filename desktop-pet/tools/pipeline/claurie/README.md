# Claurie（卫衣百褶裙）的素材流程

底图由作者提供；动作图用 Codex 自带的生图工具画，抠图沿用上一级目录的 `cut.py`。

1. `jobs3.py`：角色锁定描述和所有动作的提示词。她自己的动作：看书换成戴耳机听歌 `music4`，坐着打掌机，喝带吸管的汽水，行礼换成两指敬礼，害羞时拉起卫衣领子，打瞌睡时戴上兜帽。
2. `gen.py <工作目录> 动作名…`：每张图调用一次 `codex exec`（需要先 `codex login`），参考图是 `ref.png`，走路和爬墙再加三视图。先画 `turnaround`，再画其余的。
3. 在工作目录里依次运行 `base3.py`（抠底图）、`idle3.py`（眨眼只取眼睛、说话只取嘴，并补回闭眼图里丢掉的两颗泪痣）、`frames3.py` + `scales.json`（排到 640×800 画布，脚底在 780）、`pack.py`（打成应用能直接导入的 `Claurie.zip`）。

原图、导入包和动图预览在 `desktop-pet/generated/claurie/`。

## 声音

`voice/quantize.py` 把 ZipVoice-Distill 的编码器、解码器和 Vocos 声码器的权重压成 8 位（计算仍用浮点，音色不掉），`voice/pack.py` 连同几秒参考音频打成应用要下载的 `claurie-voice-1.tar.bz2`，随 1.7.0 的发布一起挂在 GitHub 上。`voice/build.sh` 从公开模型一路做到成品，结果逐字节相同，应用按 SHA-256 核对；发布流程会自动跑它。
