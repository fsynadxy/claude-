# 2D 立绘走路动画生成流程

`characters/orange_girl/` 里的 8 帧侧面走路动画就是用这套流程做的：

1. **画姿势参考图**（`pose_guide.py`）
   直接让图像模型画走路循环，它经常漏掉“摆动腿向前迈”的过渡帧，走起来像在滑。
   所以先用真实步态的关节角度（髋、膝、脚掌）做正向运动学，画出 8 格灰色小人：
   支撑腿基本伸直，摆动腿屈膝经过身体下方再向前伸，最低的脚贴地，身体起伏也是算出来的。
   深灰 = 靠近镜头的腿/手臂，浅灰 = 远侧。
   ```bash
   python3 pose_guide.py pose_guide_walk.png      # 同时输出 pose_guide_walk_anim.gif 预览
   ```
2. **让模型照着参考图画角色**（`gen_image.py` + `prompt_walk.txt`）
   输入两张图：角色立绘 + 姿势参考图。白底输出（绿幕底会让模型把绿色画进半透明的头发里）。
   ```bash
   export GEMINI_API_KEY=...
   python3 gen_image.py out/walk prompt_walk.txt 16:9 4K my_character.png pose_guide_walk.png
   ```
   一次可以多生成几张，挑头饰、配色前后最一致的那张。
3. **抠图、切帧、对齐**（`sheet_white.py`，需要 `pip install "rembg[cpu]" scipy pillow`）
   按行列粗切出 8 帧，每帧用 rembg 的 `isnet-anime` 模型抠成透明背景。
   接着去掉半透明边缘里的白色，把被头发包住的白色空隙挖掉（眼白会保留），
   最后按“脚底贴地、头顶对齐”把 8 帧放进同样大小的画布。
   ```bash
   python3 sheet_white.py out/walk_0.jpg frames walk
   ```
4. **放进游戏**：把帧复制到 `characters/<名字>/`，照 `character.json` 的格式写好尺寸和对齐点：
   - `character_px`：角色像素高度
   - `anchor_x_px`：对齐点的横坐标
   - `frame_advance_px`：每帧身体前进的像素，决定播放速度

   把 `main.tscn` 里 `Walker/ModelSlot/Character` 节点的 `character_dir` 改成你的文件夹就行。
   贴图导入时记得打开 mipmap（`mipmaps/generate=true`），远处才不会闪。
