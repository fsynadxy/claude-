# 星见坂学园 · 程序化校园场景（Godot 4.7）

一个二次元风的校园小场景 demo。校园建在一座大都市里，**角色可以用键盘自由走动**。
建筑、树木、道具和整座城市都是代码生成的，主教学楼和天际线上的几座地标是 Blender 脚本建模，
不用任何外部贴图，打开就能跑，改几个参数就能盖出不一样的学校和城市。

![黄昏，天台上远眺市中心](docs/screenshots/13_city_rooftop_golden.jpg)

| | |
|---|---|
| ![夜里的天际线](docs/screenshots/14_city_rooftop_night.jpg) | ![校门外的大街](docs/screenshots/15_city_avenue.jpg) |
| ![夜里经过校园南墙外的高架电车](docs/screenshots/16_city_train_night.jpg) | ![围网外的城市夜景](docs/screenshots/17_city_fence_night.jpg) |
| ![从城市上空看校园](docs/screenshots/18_city_aerial.jpg) | ![民居小巷，远处是市中心的塔楼](docs/screenshots/19_city_lane.jpg) |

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
| `W` `A` `S` `D` / 方向键 | 走路（方向相对镜头），按住 `Shift` 小跑；也支持手柄左摇杆 |
| 鼠标左键或右键拖动 | 转视角（第三人称）；滚轮拉远 / 拉近，`Q` / `E` 也能左右转 |
| `R` | 切换手动操控 / 自动散步（沿樱花大道来回走） |
| `Tab` | 切换镜头：第三人称 → 跟拍（固定从南边侧拍）→ 巡游（15 个机位自动轮播）→ 自由 |
| `1`–`6` | 时间：清晨 / 上午 / 正午 / 黄昏 / 蓝调时刻 / 夜晚 |
| `[` `]` | 时间流速减半 / 加倍（默认 20 秒 = 1 小时） |
| `空格` | 暂停 / 继续时间 |
| `H` | 显示 / 隐藏角色 |
| `L` | 电影黑边 |
| `P` | 樱花飘落 |
| `G` | SDFGI 全局光照（更真实，也更吃显卡） |
| `F1` | 隐藏操作说明 |
| `F11` | 全屏 |
| 自由镜头 | 按住右键转视角，`WASD` 移动，`Q`/`E` 升降，`Shift` 加速，滚轮调速（这时键盘不控制角色） |

角色有碰撞：撞墙会顺着墙滑开，能走上台阶和路缘石。第三人称镜头被墙挡住时会自动往前收。
可以从校门走出去，过斑马线到对面的民居小巷；再往外有空气墙，城市只能看不能逛。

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
- **昼夜循环**：天色、阳光和雾随时间变化。天黑后路灯、教室日光灯、整座城市的窗户会自动亮起，
  夜里还有萤火光点。

### 大都市背景

校园外是一座半径约 3.6 公里的城市（`scripts/build/city.gd`），每次启动用固定的随机种子在 0.5 秒左右生成：

- **路网**：规则的方格路网，每隔几条是带 4 车道的干道。马路、人行道、斑马线、车道线、
  停车场、公园都是地面着色器（`shaders/city_ground.gdshader`）直接画出来的。
- **约 1.5 万栋楼**，越往市中心越高：
  - 近处：坡屋顶独栋住宅、小公寓，临街的商住楼首层是商铺，侧面挂着竖招牌。
  - 中间：5~16 层的公寓和写字楼。
  - 远处：几个市中心的摩天楼群，北边的 CBD 正好在教学楼背后。
  - 楼顶有电梯机房、水箱、空调外机、天线，高楼四角有闪烁的红色航空障碍灯。
- **地标**：在 Blender 里建的 4 座地标（见下一节），撑起天际线的轮廓。
- **车流**：约 8000 辆小车按靠左行驶在路上跑，夜里车头灯和尾灯拉出光带。更远的马路上，车流由地面着色器画出来。
- **高架铁路**：贴着校园南墙外面经过，电车大约每分钟一班，夜里车窗是亮的。
- **路灯、行道树、公园、远山**：近处的路灯是带灯杆的模型，远处只剩一个个光点，几公里外也看得见。
- **夜景**：窗户在黄昏按随机顺序一盏盏亮起来，办公楼常常整层亮。远处的窗格小到一个像素以下时，
  会合并成随机亮灭的光点：不会闪，也不会糊成一片。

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

城市天际线上的 4 座地标也是 Blender 脚本建的（`models/landmarks/*.glb`）：

| 模型 | 高度 | 造型 |
|---|---|---|
| `crown_tower` | 356 米 | 八角形平面、三段退台、竖向金属翼片、阶梯冠顶 + 尖塔，每段顶上有灯带 |
| `twist_tower` | 288 米 | 60 层，每层转一点，整栋楼扭过 90°；顶部是镂空框架 |
| `twin_towers` | 250 米 | 石材竖线条 + 腰线、方向相反的斜切冠顶，150 米高处有空中连廊 |
| `sky_tower` | 428 米 | 三角形钢桁架电视塔，两层圆形展望台（夜里亮灯），顶上是天线 |

玻璃幕墙面的 UV 以米为单位，Godot 里由城市楼宇着色器画出幕墙分格和夜里亮着的窗，
和程序生成的楼看起来是一套。重新生成：

```bash
cd tools/blender
blender -b --factory-startup --python build_landmarks.py -- ../../models/landmarks
```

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
│   ├── camera_director.gd    第三人称 / 跟拍 / 巡游 / 自由 四种镜头
│   ├── player.gd             可操控的角色：键盘移动、碰撞、上台阶、自动散步（没有立绘时显示占位人偶）
│   ├── sprite_character.gd   2D 立绘角色：走路/待机动画、朝向镜像、步速同步
│   ├── effects.gd            樱花瓣 / 萤火粒子
│   ├── hud.gd                黑边、暗角、时间显示、提示文字
│   └── build/
│       ├── school.gd         教学楼、钟楼、连廊、体育馆
│       ├── props.gd          路灯、长椅、车棚、贩卖机、电线杆、民居、花坛、泳池……
│       ├── trees.gd          程序化樱花树 / 绿树
│       └── city.gd           大都市：路网、街区、各类楼、车流、高架铁路、路灯、行道树、地标、远山
├── shaders/                  墙面、铺装、地面、树冠、铁丝网、天空、水面等着色器
│                             城市：building（楼宇立面）、city_ground（路网）、car（车流和电车）、city_lights（灯点）
├── characters/orange_girl/   角色立绘：走路 8 帧 + 正面待机 + character.json
├── models/                   Blender 导出的模型：教学楼（main / north_building.glb）、landmarks/ 城市地标
└── tools/
    ├── blender/              建模脚本 build_school.py / build_landmarks.py + .blend 源文件
    └── sprite_pipeline/      走路 / 转身帧生成流程：步态参考图、提示词、抠图对齐脚本
```

## 角色

场景里的角色是一张 2D 立绘做成的“纸片人”（`characters/orange_girl/`），可以用键盘操控：

- **侧面走路 8 帧**：用 Nano Banana 2.1 按程序生成的步态参考图逐格绘制，再抠图、对齐。
  整套流程见 [`tools/sprite_pipeline/`](tools/sprite_pipeline/README.md)。
- **向左走 8 帧**：单独生成，不是镜像。她的花朵头饰只戴在左边，所以往左走时头饰会露在外侧。
- **正面待机 1 帧**：原始立绘抠图。停下时切成正面，出发时再切回侧面走路。

> 目前只有侧面走路帧：往画面左右走最自然；朝镜头或背对镜头走时，会沿用上一次的左 / 右侧面帧
> （类似横版游戏）。要做正面 / 背面走路，可以按同一套流程再生成 `walk_front` / `walk_back` 两组帧。

`scripts/sprite_character.gd` 负责播放，是一个小状态机：走路 → 待机 → 走路。
如果在 `character.json` 里加上 `turn_r` / `turn_l`（侧面转到正面的过渡帧），会自动在中间插入转身动画。
- 立绘始终朝向镜头，会接收场景光照、投出影子。
- 根据移动方向在镜头里是向左还是向右，选用对应的那套帧，不靠镜像。
- 播放速度 = 走路速度 ÷ 每帧前进的距离，所以脚步不会打滑。

**换成别的 2D 角色**：按 `tools/sprite_pipeline/README.md` 生成帧，放进 `characters/<名字>/`，
写好 `character.json`，再把 `Player/ModelSlot/Character` 节点的 `character_dir` 指过去。

**换成 3D 模型**：删掉 `Character` 节点，把模型拖到 `Player/ModelSlot` 下面
（面朝 +Z、脚底在 y = 0）。VRoid 导出的 VRM 可以用
[godot-vrm](https://github.com/V-Sekai/godot-vrm) 插件导入（请选和你 Godot 版本匹配的版本）。
走路动画可以用 Mixamo 的 Walk / Idle，导入时用 BoneMap 重定向到人形骨架，
再在 `player.gd` 的 `_animate()` 里按 `moving` / `speed` 切换动画。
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
| 城市的范围、路网间距、市中心位置和高度、楼的配色 | `scripts/build/city.gd` 开头的常量（改路网要同步改 `city_ground.gdshader`） |
| 走路 / 小跑速度、能迈上的台阶高度 | `Player` 节点的 `walk_speed` / `run_speed` / `step_height` |

在编辑器里选中 `Campus` 节点，勾一下 `regenerate` 就会按新参数重新生成。

## 录视频 / 截图

可以用 Godot 自带的 Movie Maker，它按固定帧率逐帧渲染，电脑再卡录出来也是流畅的：

```bash
# 黄昏的跟拍长镜头，自动散步，录 60 秒（30fps × 1800 帧）
godot --path . --write-movie out/campus.avi --fixed-fps 30 --quit-after 1800 -- --time=16.6 --nohud --cam=track --walk=60

# 在民居小巷里自由走动：先往左走（后半段小跑），停一下，再往右走
godot --path . --write-movie out/walk.avi --fixed-fps 30 --quit-after 300 -- --time=17.25 --nohud \
  --pos=-200,1,270 --follow=0,0,5.5 "--keys=a@0.6-4.6,shift@2.2-3.2,d@6-9.6"

# 输出 PNG 序列：在第 2 个机位（钟楼）定格，蓝调时刻
godot --path . --write-movie out/shot.png --fixed-fps 30 --quit-after 5 -- --shot=2 --time=18.5 --speed=0 --nohud
```

`--` 后面可以跟这些参数：

| 参数 | 作用 |
|---|---|
| `--time=17.2` | 初始时间（小时） |
| `--speed=0` | 时间流速（小时/秒），0 表示定格 |
| `--cam=follow\|track\|tour\|free` | 镜头模式 |
| `--shot=3` / `--progress=0.5` | 巡游镜头定格在第 3 个机位的某个进度 |
| `--walk=150` / `--auto` / `--still` | 角色站到散步路线 150 米处并自动散步 / 自动散步 / 停下 |
| `--pos=x,z,yaw` | 角色瞬移到任意位置（yaw 角度制，0 朝南、90 朝东） |
| `--follow=yaw,pitch,dist` | 第三人称镜头摆位（yaw 0 = 从南往北看） |
| `--keys=a@0-3,w@3-6` | 按时间段按住按键（秒），录自由走动的演示 |
| `--traffic=50` | 车流和电车的时间往后拨 50 秒（让电车正好开进画面） |
| `--free=x,y,z,yaw,pitch` | 自由镜头摆位（角度制） |
| `--nohud` / `--nopetals` | 只留黑边和暗角 / 关掉花瓣 |

## 性能

太卡的话，按效果从大到小可以这样减：

- `project.godot` 里把 `directional_shadow/size` 从 8192 改成 4096。
- `day_night.gd` 的 `_setup()` 里关掉 `volumetric_fog_enabled`（体积雾）、`ssil_enabled`、`ssr_enabled`。
- `project.godot` 里把 `msaa_3d` 设为 0（关掉 MSAA）。
- 在 `campus.gd` 的检查器里关掉 `build_town`（校外民居）或 `build_city`（整座城市）。
- 城市太吃显卡的话，可以在 `city.gd` 里把 `RADIUS`（城市半径）、`TRAFFIC_RADIUS`（3D 车流范围）、
  `LAMP_RADIUS`（路灯范围）调小。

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
- **城市 = 几百个 MultiMesh**：所有楼都是同一个单位立方体 / 圆柱 / 坡屋顶的实例，缩放成各自的尺寸。
  每个实例带 8 个参数（墙色、开间、立面风格、层高、随机种子、玻璃色调、是否有商铺）。
  `building.gdshader` 从实例缩放换算出以米为单位的立面坐标，画出窗洞、阳台、带形窗、玻璃幕墙和招牌。
  几万栋楼按 640 米分块，只有几百个 draw call。
- **会动的车**：车和电车的位置在顶点着色器里按 `TIME` 沿车道平移，CPU 不用每帧更新。
- **远景雾**：用“按深度”的雾，近处校园干净，几公里外的城市和远山慢慢淡进天色。
  体积雾只负责近处的光柱和灯晕。
