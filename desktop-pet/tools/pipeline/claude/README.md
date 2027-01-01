# Claude（抱着书的最初那位）第二版

原来叫 Clau娘，作者决定直接叫 Claude。脸和衣服没有重新设计，只是把底图画干净，再用 Codex 照着它重画整套动作。

1. 底图分两步：先把 `desktop-pet/base/base_reference_white.png` 重画成线条干净、刺绣清楚的版本（`raw/clean.png`），再用 Claudette 的新底图当笔触参考补回蜡笔颗粒（`jobs6.py` 里的 `base`），得到 `generated/claude/base.png`。
2. `jobs6.py`：所有动作的提示词。用 `JOBS=…/claude/jobs6.py python3 ../claurie/gen.py <工作目录> 动作名…` 来画，先画 `turnaround`。
3. `talk`、`talk_half` 没有单独画，她的脸和 Claudette 完全重合，嘴直接取自那两张。
4. 抠图排帧用 `../claurie/` 的 `base3.py`、`idle3.py`、`frames3.py`（配这里的 `scales.json`）、`pack.py Claude`。

原图、导入包和动图预览在 `desktop-pet/generated/claude/`。
