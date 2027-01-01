# Claudette（白裙）的素材流程

和 Clau娘 原版用同一套工具（上一级目录的 `nb.py`、`cut.py`、`fixeyes.py`、`run.py`、`sheet.py`），这里是这个形象专用的部分：

1. `base_v.py`：在作者提供的底图上收窄 V 领、压平胸口（出三张候选，选了 `base_v0`）。
2. `base_skirt2.py`：只用文字描述，把下半身换成前面合上的多层荷叶边高低裙（选了 `base_b0`）；不把参考图交给模型，否则它会连带缩小上半身。
3. 对齐：颈部蝴蝶结、腰扣、两脚中间原本左右差约 25 px，用平滑的水平错切把颈部以下往左挪齐，得到 `generated/whitedress/base.png`。
4. `jobs2.py`：所有动作的提示词（没有书：看书换成提着裙摆轻轻摇摆 `twirl4`，坐着看书换成看一朵小花）。`run.py` 里把 `import jobs` 换成 `import jobs2 as jobs` 来生成。
5. `idle2.py`：眨眼只取两只眼睛的椭圆区域（刘海压着眼睛，用矩形会把头发切出接缝），说话只取嘴巴。
6. `frames2.py` + `scales.json`：抠图、排版到 640×800 画布；坐、睡、挂、爬的缩放按头的大小和待机对齐手动定的。
7. 1.7.0.1 起先跑 `base_cut.py`（待机图），抠图多一步 `paper.py`（清掉头发圈里的白纸）；挥手的脚用 `mend_feet` 补。工作目录里要有 `raw/`（就是 `generated/whitedress/`）、`scales.json` 和 `work/base_reference_white.png`（`raw/base.png` 的副本）。`SCALE=1.6` 可以导出视频用的高清版，后面跟动作名可以只做几个。

## 第二版（精进）

按作者给的新底图，用 Codex 重画的一整套，流程和 Claurie 一样（见 `../claurie/README.md`）：

- `jobs4.py`：新的角色描述，动作沿用 `jobs2.py`；无聊、爬墙、走路重写过。用 `JOBS=…/whitedress/jobs4.py python3 ../claurie/gen.py <工作目录> 动作名…` 来画。
- `scales4.json`：放到工作目录里改名叫 `scales.json`，再依次运行 Claurie 的 `base3.py`、`idle3.py`、`frames3.py`、`pack.py Claudette`。
- `talk_half` 没有单独画：新底图的脸和 Claurie 完全重合，嘴直接取自她那张。
- 原图、导入包和动图预览在 `desktop-pet/generated/whitedress-v2/`。
