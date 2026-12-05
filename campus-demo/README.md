# 星见坂学园 · 程序化校园场景（Godot 4.7）

一个二次元风的校园小场景 demo。**所有建筑、树木和道具都是 GDScript 代码生成的**，
不依赖任何外部模型和贴图，打开就能跑，改几个参数就能盖出不一样的学校。

![黄昏，樱花大道上散步的女孩](docs/screenshots/09_girl_golden.jpg)

| | |
|---|---|
| ![黄昏的教学楼](docs/screenshots/01_building_golden.jpg) | ![夜里路灯下](docs/screenshots/10_girl_night.jpg) |
| ![清晨樱花大道](docs/screenshots/02_avenue_dawn.jpg) | ![夜晚](docs/screenshots/03_night.jpg) |
| ![体育馆](docs/screenshots/04_gym_noon.jpg) | ![校门外](docs/screenshots/05_gate_morning.jpg) |
| ![天台](docs/screenshots/06_rooftop.jpg) | ![俯瞰](docs/screenshots/07_aerial.jpg) |
| ![阳台特写（Blender 精细模型）](docs/screenshots/11_balcony_closeup.jpg) | ![西侧疏散楼梯](docs/screenshots/12_fire_escape.jpg) |

## 快速开始

1. 安装 **Godot 4.7**（标准版就行，不需要 .NET 版）。用到了 AgX 色调映射，至少要 4.4。
2. 打开 Godot 项目管理器，点“导入”，选这个文件夹里的 `project.godot`。
3. 第一次打开会先导入资源、生成校园（要等几秒）。生成完按 **F5** 运行。

在编辑器里打开 `main.tscn` 也能直接看到整个校园。选中 `DayNight` 节点拖动 `time_of_day` 滑条，
可以实时预览一天里不同时间的光照。

> 需要支持 Vulkan 的显卡。默认开着体积雾、SSAO/SSIL/SSR、景深和 8192 阴影贴图，比较吃显卡，
> 卡顿的话请看下面的“性能”一节。

## 操作

| 按键 | 作用 |
|---|---|
| `Tab` | 切换镜头：跟拍 → 巡游（11 个机位自动轮播）→ 自由 |
| `1`–`6` | 时间：清晨 / 上午 / 正午 / 黄昏 / 蓝调时刻 / 夜晚 |
| `[` `]` | 时间流速减半 / 加倍（默认 20 秒 = 1 小时） |
| `空格` | 暂停 / 继续时间 |
| `H` | 显示 / 隐藏角色 |
| `L` | 电影黑边 |
| `P` | 樱花飘落 |
| `G` | SDFGI 全局光照（更真实，也更吃显卡） |
| `F1` | 隐藏操作说明 |
| `F11` | 全屏 |
| 自由镜头 | 按住右键转视角，`WASD` 移动，`Q`/`E` 升降，`Shift` 加速，滚轮调速 |

## 场景里有什么

- **主教学楼**：4 层板楼，带通长阳台、教室隔板、壁柱、铝合金窗框和随机拉开的窗帘。
  屋顶有铁丝网、楼梯间、水箱和空调外机。
- **中央钟楼**：表针跟昼夜时间同步，夜里表盘会亮。
- **北楼（特别教室楼）**，用二层连廊和主楼相连。
- **拱顶体育馆**：带风雨连廊和两台自动贩卖机。
- **操场**：塑胶跑道、足球门、看台、围网和体育仓库。
- **高架露天泳池**：泳道绳、出发台、扶梯和更衣室。
- **校门**：石门柱、竖排木名牌、门灯和收起的伸缩门。
- **校外街景**：斑马线、电线杆和电线、路灯、两层民居和砌块矮墙。
- **樱花大道**：樱花树、路灯、长椅、花坛，花瓣会飘落。
- **昼夜循环**：天色、阳光和雾随时间变化。天黑后路灯、教室日光灯、远处楼群的窗户会自动亮起，
  夜里还有萤火光点。

## 建筑模型（Blender）

主教学楼（含钟楼）和北楼是在 Blender 里用 Python 脚本建的精细模型（`models/*.glb`），细节包括：
- **窗户**：真正的窗洞；铝合金外框；双轨推拉窗扇，有几扇是推开的，带月牙锁；上部气窗；
  带坡度和滴水的外窗台；室内窗台板。
- **窗帘**：有褶皱的窗帘，拉开的程度每扇不一样。
- **教室内部**：透过窗户能看到黑板和粉笔槽、讲台、讲桌、25 套课桌椅、日光灯、后墙储物格、
  通往走廊的推拉门。天黑后一部分教室会亮灯。
- **阳台**：扶手、教室之间的隔板、排水口、空调外机。
- **屋顶**：铁丝网、楼梯间（门、门灯、百叶）、FRP 水箱（带爬梯）、空调主机、电视天线。
- **钟楼**：三层叠涩檐口、侧面百叶、门廊圆柱（带柱础、柱头）、玻璃大门、消防栓箱。
- **西侧山墙**：钢制折返式疏散楼梯，每层有疏散门和绿色出口指示灯。

模型的材质名和 `scripts/mats.gd` 对应。导入后 `campus.gd` 会按名字换成程序化材质，
墙面污渍、砖缝、夜间发光都还在。

- **重新生成**：装 Blender 4.2 或更新版本（这里用的是 5.3），然后运行
  ```bash
  cd tools/blender
  blender -b --factory-startup --python build_school.py -- ../../models
  ```
  会覆盖 `models/*.glb`，并在旁边存一份 `school_buildings.blend`，可以直接用 Blender 打开继续改。
  楼层数、长度、开间、亮灯比例等参数在脚本最后的 `main()` 里。
- **用回简化版**：在检查器里关掉 `Campus` 节点的 `use_blender_models`，就会用代码生成的简化版教学楼。

## 文件结构

```
campus-demo/
├── project.godot
├── main.tscn                 主场景（节点很少，内容都由脚本生成）
├── scripts/
│   ├── main.gd               入口：连接各模块、键盘操作、命令行参数
│   ├── campus.gd             校园总布局（各建筑放在哪、树、路灯、机位……）
│   ├── mesh_kit.gd           网格拼装工具：盒子/圆柱/多边形/面片，按材质合并
│   ├── mats.gd               材质库（想换配色改这里）
│   ├── day_night.gd          昼夜循环（关键帧表 + 天空/太阳/雾/灯光）
│   ├── camera_director.gd    跟拍 / 巡游 / 自由 三种镜头
│   ├── walker.gd             散步路线 + 角色插槽（没有角色时显示占位人偶）
│   ├── sprite_character.gd   2D 立绘角色：走路/待机动画、朝向镜像、步速同步
│   ├── effects.gd            樱花瓣 / 萤火粒子
│   ├── hud.gd                黑边、暗角、时间显示、提示文字
│   └── build/
│       ├── school.gd         教学楼、钟楼、连廊、体育馆
│       ├── props.gd          路灯、长椅、车棚、贩卖机、电线杆、民居、花坛、泳池……
│       └── trees.gd          程序化樱花树 / 绿树
├── shaders/                  墙面、铺装、地面、树冠、铁丝网、天空、水面等着色器
├── characters/orange_girl/   角色立绘：走路 8 帧 + 正面待机 + character.json
├── models/                   Blender 导出的精细建筑模型（main_building.glb / north_building.glb）
└── tools/
    ├── blender/              建模脚本 build_school.py + school_buildings.blend 源文件
    └── sprite_pipeline/      走路 / 转身帧生成流程：步态参考图、提示词、抠图对齐脚本
```

## 角色

场景里散步的是一张 2D 立绘做成的“纸片人”（`characters/orange_girl/`）：

- **侧面走路 8 帧**：用 Nano Banana 2.1 按程序生成的步态参考图逐格绘制，再抠图、对齐。
  整套流程见 [`tools/sprite_pipeline/`](tools/sprite_pipeline/README.md)。
- **向左走 8 帧**：单独生成，不是镜像。她的花朵头饰只戴在左边，所以往左走时头饰会露在外侧。
- **正面待机 1 帧**：原始立绘抠图。走到路线尽头停下时切成正面，出发时再切回侧面走路。

`scripts/sprite_character.gd` 负责播放，是一个小状态机：走路 → 待机 → 走路。
如果在 `character.json` 里加上 `turn_r` / `turn_l`（侧面转到正面的过渡帧），会自动在中间插入转身动画。
- 立绘始终朝向镜头，会接收场景光照、投出影子。
- 根据移动方向在镜头里是向左还是向右，选用对应的那套帧，不靠镜像。
- 播放速度 = 走路速度 ÷ 每帧前进的距离，所以脚步不会打滑。

**换成别的 2D 角色**：按 `tools/sprite_pipeline/README.md` 生成帧，放进 `characters/<名字>/`，
写好 `character.json`，再把 `Walker/ModelSlot/Character` 节点的 `character_dir` 指过去。

**换成 3D 模型**：删掉 `Character` 节点，把模型拖到 `Walker/ModelSlot` 下面
（面朝 +Z、脚底在 y = 0）。VRoid 导出的 VRM 可以用
[godot-vrm](https://github.com/V-Sekai/godot-vrm) 插件导入（请选和你 Godot 版本匹配的版本）。
走路动画可以用 Mixamo 的 Walk / Idle，导入时用 BoneMap 重定向到人形骨架，
再在 `walker.gd` 的 `_animate()` 里按 `moving` 切换动画。
`ModelSlot` 下面一个节点都没有的时候，会显示水手服占位人偶。

## 想改造型

| 想改什么 | 去哪改 |
|---|---|
| 墙面、屋顶、樱花等配色 | `scripts/mats.gd` |
| 教学楼长度、进深、层数、开间、有没有阳台、屋顶铁丝网 | `campus.gd` 的 `_main_building()`，即传给 `School.block()` 的参数 |
| 建筑和道具摆在哪 | `campus.gd` 里各个 `_xxx()` 函数中的坐标（文件开头有俯视布局图） |
| 树的形状 | `scripts/build/trees.gd`。`sakura` 樱花偏横向舒展，`green` 绿树偏竖直 |
| 一天里各时段的天色、雾、曝光 | `day_night.gd` 的 `_build_keys()` 关键帧表 |
| 巡游镜头机位 | `campus.gd` 最后的 `shots` 数组 |

在编辑器里选中 `Campus` 节点，勾一下 `regenerate` 就会按新参数重新生成。

## 录视频 / 截图

可以用 Godot 自带的 Movie Maker，它按固定帧率逐帧渲染，电脑再卡录出来也是流畅的：

```bash
# 黄昏的跟拍长镜头，录 60 秒（30fps × 1800 帧）
godot --path . --write-movie out/campus.avi --fixed-fps 30 --quit-after 1800 -- --time=16.6 --nohud

# 输出 PNG 序列：在第 2 个机位（钟楼）定格，蓝调时刻
godot --path . --write-movie out/shot.png --fixed-fps 30 --quit-after 5 -- --shot=2 --time=18.5 --speed=0 --nohud
```

`--` 后面可以跟这些参数：

| 参数 | 作用 |
|---|---|
| `--time=17.2` | 初始时间（小时） |
| `--speed=0` | 时间流速（小时/秒），0 表示定格 |
| `--cam=track\|tour\|free` | 镜头模式 |
| `--shot=3` / `--progress=0.5` | 巡游镜头定格在第 3 个机位的某个进度 |
| `--walk=150` / `--still` | 人偶站到路线 150 米处 / 原地不动 |
| `--free=x,y,z,yaw,pitch` | 自由镜头摆位（角度制） |
| `--nohud` / `--nopetals` | 只留黑边和暗角 / 关掉花瓣 |

## 性能

太卡的话，按效果从大到小可以这样减：

- `project.godot` 里把 `directional_shadow/size` 从 8192 改成 4096。
- `day_night.gd` 的 `_setup()` 里关掉 `volumetric_fog_enabled`（体积雾）、`ssil_enabled`、`ssr_enabled`。
- `project.godot` 里把 `msaa_3d` 设为 0（关掉 MSAA）。
- 在 `campus.gd` 的检查器里关掉 `build_town`（校外街区）。

## 实现思路（简要）

- **MeshKit 合批**：一栋楼由几千个盒子拼成，但按材质合并后只有十几个 surface，draw call 很少。
- **窗洞的进深**：玻璃贴在楼体“芯”的表面，窗间墙、窗下墙、壁柱、阳台再往外凸出 0.3–1.6 米。
  这样窗户自然有阴影和层次，不用做布尔挖洞。
- **不用贴图**：墙面、铺装、地面、铁丝网、金属屋面都用世界坐标噪声在着色器里程序化生成，模型不需要展 UV。
- **樱花树**：递归分枝的树干，加上几千张面片组成的花簇。面片上用 Worley 思路撒出一团团小花，
  法线指向树冠外侧，看起来就像一团有体积的花。alpha scissor 让地上能投出斑驳的花影。
- **昼夜**：自定义天空着色器（渐变 + 光晕 + 程序化云 + 星星）。一组时间关键帧插值出天色、阳光、
  雾和曝光，同时驱动路灯、窗户和钟面的发光。
- **电影感**：AgX 色调映射、辉光、体积雾、SSAO/SSIL/SSR、跟拍景深，加上手持晃动、黑边和暗角。
