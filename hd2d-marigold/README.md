# 橘花小镇 Marigold Town — HD-2D 小游戏（Godot 4.7 + Blender 4.5）

一个 HD-2D 风格的探索小游戏：像素风的 2D 角色行走在 Blender 建模的 3D 秋日小镇里，配合移轴景深、
泛光、体积光、实时阴影、粒子与动态天色。主角来自你提供的立绘与 16 帧行走图。

> 秋灯祭前夜，一阵大风把古树上的「橘灯花」吹散了。帮小橘找回散落在小镇各处的 **8 朵橘灯花**，
> 带到北边山丘上的古树前，点亮秋灯祭。

![广场](docs/screenshots/04_plaza.jpg)

▶ 演示视频：[`docs/demo.mp4`](docs/demo.mp4)（80 秒，Godot Movie Maker 直接录制）

| | |
| --- | --- |
| ![标题](docs/screenshots/01_title.jpg) | ![开场对话](docs/screenshots/02_intro_dialogue.jpg) |
| ![小桥与小溪](docs/screenshots/05_bridge.jpg) | ![南瓜田](docs/screenshots/06_farm.jpg) |
| ![古树](docs/screenshots/09_old_tree.jpg) | ![房屋遮挡时自动半透明](docs/screenshots/07_inn.jpg) |
| ![点亮古树，入夜](docs/screenshots/12_lanterns_dusk.jpg) | ![夜晚的广场](docs/screenshots/14_night_plaza.jpg) |

Blender 里的模型（Cycles 预览）：

![Blender 预览](docs/screenshots/blender_preview.png)

## 运行

1. 安装 [Godot 4.7](https://godotengine.org/download)（标准版即可，不需要 .NET）。
2. 用 Godot 打开 `game/project.godot`，首次打开会自动导入资源（约 10 秒）。
3. 按 **F5** 运行。

| 操作 | 键盘 | 手柄 |
| --- | --- | --- |
| 移动 | WASD / 方向键 | 左摇杆 / 十字键 |
| 奔跑 | Shift | B |
| 调查 / 对话 / 供奉 | E / 空格 / Enter | A |
| 镜头远近 | 鼠标滚轮 / + - | |
| 隐藏操作提示 | H | |

渲染器为 Forward+（Vulkan / D3D12 / Metal）。体积雾、SSAO、景深都比较吃显卡，
低配机器可以在 `scripts/main.gd` 的 `_setup_environment()` 里关掉 `volumetric_fog_enabled`。

> 注意：项目里关掉了 MSAA —— 开启 MSAA 时，Godot 的远景景深会把整个画面都糊掉（移轴效果失效）。

## 这个项目里有什么

```
hd2d-marigold/
├─ source_art/            你提供的原图（正面立绘 + 16 帧行走图，按顺序重命名）
├─ tools/
│  ├─ process_sprites.py  去白底、对齐、缩小成像素精灵（保留线稿的加权缩放 + 统一 48 色调色板）
│  ├─ gen_textures.py     程序生成全部像素贴图（32 像素/米），并按小镇布局绘制整张地面贴图
│  └─ gen_audio.py        用 numpy 合成的配乐（八音盒圆舞曲循环）、环境音和音效
├─ blender/
│  ├─ layout.py           小镇布局（道路、小溪、房屋、花的位置……），贴图脚本和建模脚本共用
│  ├─ build_town.py       Blender 建模脚本：地形、梯田、石阶、小桥、5 栋木骨架房屋、风车、钟楼、
│  │                      古树、喷泉、水井、集市摊、路灯、南瓜田、稻草人、树林、碰撞体和游戏标记点
│  ├─ town.blend          生成的 Blender 场景，可直接打开编辑
│  └─ preview_*.png       Cycles 预览渲染
└─ game/                  Godot 4.7 项目
   ├─ assets/models/town.gltf   从 Blender 导出（直接引用 assets/textures 里的像素贴图）
   ├─ scenes/             main.tscn、player.tscn（16 帧 → walk_left / walk_right 动画）
   ├─ scripts/
   │  ├─ main.gd          流程：标题 → 开场 → 探索收集 → 供奉 → 结局（天色转入黄昏）+ HD-2D 画面参数
   │  ├─ world.gd         处理导入的小镇：像素过滤、树叶摇摆 / 水面着色器、路灯、炊烟、喷泉、草丛、可互动物
   │  ├─ player.gd        角色移动、左右朝向、行走动画、脚步声
   │  ├─ camera_rig.gd    固定朝向的长焦跟随镜头 + 移轴景深
   │  ├─ ui.gd            标题画面、HUD、带立绘的对话框（打字机效果）、提示、结局字幕、暗角
   │  ├─ story.gd         全部剧情文本（想改台词改这里）
   │  ├─ fx.gd            落叶、光尘、炊烟、喷泉、花瓣等粒子
   │  └─ director.gd      自动测试 / 截图 / 演示录像驱动
   └─ shaders/            water / foliage / grass / vignette
```

### HD-2D 是怎么做出来的

- **像素精灵 + 3D 场景**：角色是 `AnimatedSprite3D`（最近邻采样、alpha 裁剪、受光照、投射实时阴影），
  脚下再加一个像素化的圆形投影贴花。
- **像素贴图的 3D 模型**：Blender 里所有材质都用 `Closest` 采样，贴图密度统一 32 像素/米；
  Godot 里用 `NEAREST_WITH_MIPMAPS_ANISOTROPIC`，并在 `project.godot` 里关掉贴图的 VRAM 压缩，避免像素糊掉。
- **移轴镜头**：30° 窄视角 + 33° 俯角，`CameraAttributesPractical` 同时开远景和近景模糊，只有主角附近清晰，
  呈现“微缩模型”的感觉。
- **光影**：低角度的夕阳方向光 + 柔和 PCSS 阴影、体积雾里的光束、SSAO、泛光（Screen 混合）、调色、暗角。
- **遮挡处理**：主角走到房子或大树后面时，挡在镜头前的物体会自动变半透明。
- **会动的世界**：树叶随风摆动的着色器、像素化的水面（深度泡沫、波光闪烁）、草丛实例化、
  落叶和光尘粒子、旋转的风车、烟囱炊烟、喷泉水花。

## 重新生成资源（可选）

所有资源都已生成并放在仓库里。想改布局 / 贴图 / 角色缩放时：

```bash
python3 tools/process_sprites.py 4          # 4 = 缩小倍数，越大越“像素”
python3 tools/gen_textures.py
python3 tools/gen_audio.py                  # 需要带 libvorbis 的 ffmpeg
blender -b -P blender/build_town.py         # 加 `-- --render` 顺便渲染预览图
godot --headless --path game --import
```

改了 `blender/layout.py` 之后，要依次重跑 `gen_textures.py`（地面贴图）和 `build_town.py`（模型）。

## 自动测试与录像

```bash
# 无界面自动通关测试：自动驾驶走完 52 个路点、收集 8 朵花、触发结局
godot --headless --path game -- --selftest

# 截图 / 演示录像
godot --path game -- --shots=/path/to/dir
godot --path game --write-movie demo.avi --fixed-fps 30 -- --demo
```

## 素材与许可

- 角色：你提供的原画（`source_art/`）。
- 字体：[Fusion Pixel Font](https://github.com/TakWolf/fusion-pixel-font)（TakWolf，SIL OFL 1.1，见 `game/assets/fonts/LICENSE-OFL.txt`）。
- 其余模型、贴图、音乐、音效均由本仓库中的脚本程序生成。
