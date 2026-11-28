# 桌宠素材 · Clau娘

## 提示词
- 在线页面：https://claude.ai/artifact/FdmhTA5RjqE9NzgQf3DU4o（私有，默认只有你能打开）
- 本地副本：`prompts/pet-prompts.html`（用浏览器打开即可，复制按钮和进度勾选同样可用）

## 目录
| 路径 | 内容 |
| --- | --- |
| `source/original.png` | 初始立绘原图（1024×1536） |
| `base/base_reference_white.png` | 白底参考图：上传给生成工具 |
| `base/base_transparent.png` | 透明底图：桌宠待机帧 |
| `base/base_sticker.png` | 贴纸白边版（可选风格） |
| `fx/fx_notice.png`、`fx/fx_flower.png` | 从原图提取的惊觉短线、小花特效 |
| `tools/` | 生成上述底图的脚本（抠图、去装饰、统一画布） |

## 底图规格
- 画布 1024×1536，人物高度占 85%，脚底距底边 5%，水平居中（相对原图缩放 0.8945）
- 未经 AI 重绘，与原画逐像素一致；发丝间的封闭空隙已抠成透明

## 重新生成底图
在放有 `original.png` 的目录中依次运行（需要 numpy、scipy、Pillow）：

```
python3 tools/process.py   # 抠图、去掉装饰符号、提取特效
python3 tools/compose.py   # 统一画布，输出白底、透明、贴纸三个版本
```

`process.py` 里的 `FACE` 区域用来保护眼白不被当成背景，只适用于这张原图。

## Nano Banana 2.1 生成的素材
- `generated/`：模型原图（白底，网格排列），总览见 `generated/_lineup_preview.png`
- `tools/pipeline/`：生成与处理脚本
  - `nb.py` 调用接口，`jobs.py` 全部提示词，`run.py` 批量生成
  - `cut.py` 白底抠图，`frames.py` 切帧、统一比例、对齐脚底
  - `idle.py` 把眨眼、口型配准后只合成脸部，保证与待机帧逐像素对齐
- 处理结果在 `android/app/src/main/assets/pet/`：640×800 画布，脚底基线 y=780，所有动作帧朝左

## 安卓应用（Clau娘）
项目在仓库根目录的 `android/`，推送后 GitHub Actions（`.github/workflows/android.yml`）自动编译 APK，在 Actions 页面的 Artifacts 里下载。推送 `v` 开头的标签（如 `v1.0`）时，还会把 APK 发布到 Releases，方便在手机上直接下载。

## 聊天（角色卡）
- 双击 Clau娘 或在通知栏点“聊天”，会弹出聊天面板；完整回复显示在面板里，她头顶的气泡只说第一句。
- 主界面“聊天设置”：支持 Anthropic 格式和 OpenAI 兼容格式。默认是 OpenCode 的 Anthropic 接口，模型 `claude-sonnet-5-5`；填入自己的 Key 即可使用。Key 只保存在手机的应用数据里。
- 内置角色卡“Claude大小姐”：内在就是 Claude，说话尽量贴近 Claude 本人的风格。
- 自定义角色卡：可以新建、编辑（内置卡会先复制一份）、删除；也能导入 SillyTavern / TavernAI 角色卡（.json，或内嵌数据的 .png，支持 v1 / v2 / v3）。每张卡的聊天记录分开保存。

## 说话与语音
- 单击 Clau娘：头顶弹出对话气泡样式的输入框；键盘弹出时她会跳到键盘上沿，输入框保持可见。回复会完整显示在她头顶的气泡里，逐字出现。
- 语音朗读：离线开源 TTS，[sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 1.13.8（Apache-2.0）+ piper 中文女声 `zh_CN-huayan-medium`。模型训练数据的授权在模型卡中标注为 Unknown，仅建议个人使用。
- 引擎和模型在编译时从 sherpa-onnx 的 GitHub Releases 下载，并校验 SHA-256，不提交进仓库；espeak-ng 数据只保留中文和英文词典。安装包只含 arm64-v8a。

## 互动与表情（1.1.0）
- 摸头、戳（连着戳会合并成一次）、拎起来晃、甩出去、从高处扔下、睡觉时叫醒、把爬墙的她戳下来：开启“互动交给模型回应”后，会以 `【互动】…` 的形式写进当前角色卡的聊天记录，由模型按角色性格回应；没配置接口时用内置台词。
- 模型回复开头带表情标签（开心、害羞、生气、委屈、惊讶、思考、平静），App 据此切换动画，标签不会显示或朗读。
- 修复：部分帧的眼白、眼睛高光被误抠成透明（害羞、委屈、起飞、悬挂、坐、挥手）。

## 1.1.1
- 回复里不再写括号、星号形式的动作描写；如果模型仍然写了，气泡里显示为小号灰字，朗读时跳过。
- 内置角色卡按 Claude 本人的性格重写：好奇、温暖、坦诚直接、诚实、有分寸的幽默。
- 补帧：摸头、开心、挥手、喝茶、看书、提裙礼、晕眩、落地、起飞、打哈欠都扩成 4 帧；说话口型加入半张嘴；被戳时有短暂的抖动。

## 1.2.0
- 连点三次：识图。系统弹出截屏确认后截一张屏幕（她和气泡会先隐藏），以 `【识图】` 消息连同图片发给当前模型，她按角色回应；需要支持图片的模型。
- 点击判定：单击打开输入框，双击戳她，三连击识图（输入框打开时，在她身上连点三下也会识图）。
- 修复：落地帧眼白缺失；新增 `tools/pipeline/fixeyes.py`，按肤色找出脸部，补上脸内被误抠的透明小洞。
- 自检：Android Lint 无错误（修复 BOM 字符、帧名格式化与系统语言无关）；新增解析相关单元测试并在 CI 中运行；语音进程在收起桌宠后释放；截屏期间不说话、不开始新动作；跳上键盘途中键盘收起时自然落下。

## 1.3.0
- 多会话：每张角色卡可以有多段对话。聊天窗口顶部点“对话”或标题切换、改名、删除，“新话题”开一段新的；头顶输入框的“＋”也能一键开新话题。桌宠、输入框、识图和互动都接着“正在聊”的那段说；回复总是写回发出时的那段对话。1.2 及以前的聊天记录升级后自动成为第一段对话。
- 更新提醒：每天最多读一次 GitHub 的最新发布（`Updates.kt`，不上传任何信息）。有新版本时主界面顶部提示，她也会在桌面上提一次；可以在“版本”里关闭或手动检查。只接受本仓库发布页的下载链接。发布说明写在 `android/release-notes.md`。
- 签名：发布包改用私钥签名，并用 APK 签名轮换（v3，Android 9+）从旧的公开密钥过渡，所以 1.2.x 可以直接覆盖升级、数据保留；轮换后只有新密钥能发布更新。私钥加密存放在 `android/signing/clauniang-release.enc`，由仓库 Secret `CLAU_SIGNING_KEY` 解锁，签名脚本是 `android/signing/sign-release.sh`。没有这个 Secret 时，普通构建仍用旧密钥并给出警告，带 `[release]` 的构建会直接失败。

## 1.4.0
- 语音包（`VoicePacks.kt`、`VoicePacksActivity.kt`、`VoiceDownloadService.kt`）：内置华燕之外，可下载 piper 小雅 / 超文、Matcha 标贝（+ Vocos 声码器）、MeloTTS 中英、Kokoro v1.1-zh（int8，103 个声线，挑出一部分放进选择器）。都来自 sherpa-onnx 官方发布页，SHA-256 固定在代码里；安装时只解压需要的文件（espeak-ng 只留中英文词典）。
- 下载：前台服务 + 进度通知，可取消，断点续传（Range），校验后解压到 `files/voices/<id>`；可选 GitHub 直连或两个镜像，一条失败自动换下一条。语音模型不进系统备份。
- 选择、声线和语速随每次朗读请求一起发给 `:tts` 进程；所选语音包加载失败时退回华燕，并在诊断里留下原因。
- 只会读中文的声音（小雅、超文、标贝）朗读前会把 Clau / Claude 等名字换成中文读法、把短的大写缩写逐个字母读出来。
- 每个声音都有一句内置样音（`assets/voice-samples`），下载前就能试听。
- 挑选过程：在电脑上用同一段文字合成，测合成速度、音高，并用 Paraformer 语音识别回读计算错字率，确认每个包按 App 的安装规则解压后都能正常加载。

## 1.5.0
- 形象（`Skins.kt`、`SkinsActivity.kt`）：内置「Clau娘」（`assets/pet`）和「Claudette」（`assets/skins/whitedress`），可导入自定义形象到 `files/skins/<id>`。帧统一在 640×800 画布、脚底 780 像素；缺的动作按 `Skins.fallback` 退到待机图，`PetController` 会给替身加一点上下跳、晃动或呼吸，单张图也能“走路”。台词里提到书的几句在没有书的形象上会换掉（`Lines.book`）。
  - 导入一张图：纯色背景会从四周往里漫水去掉，人物裁出后按站立身高缩放、脚踩基线。
  - 导入素材包：zip 里的 `动作名_序号.png/webp`，按第一张的画布等比放进 640×800（底部对齐），每个动作重新从 01 编号，可选 `skin.json` 写名字；限制 400 个文件、解压后 120 MB。
  - 导出内置形象当模板（系统“保存文件”）。
- Claudette 的生成流程见 `tools/pipeline/whitedress/README.md`，原始图在 `generated/whitedress/`。
- 语音输入（`Listen.kt`、`VoiceInputActivity.kt`）：SenseVoice Small int8（2024-07-17 版，带标点和数字规整；2025-09-09 版没有标点，所以没用）作为可下载模型，和语音包共用下载服务。按住说话改成点一下就开始、停顿约 1.4 秒自动结束（也可手动结束、最长 30 秒），识别结果可以先改再发送。录音在一个透明界面里进行，所以从悬浮窗用麦克风也不需要后台录音权限。识别引擎一分钟不用就释放内存。
- 测试：新增 Robolectric（Android 运行时由 Gradle 下载后离线使用），实际跑“导入图片 / 导入素材包 / 内置形象每一帧都能加载”。

## 1.5.1
- 立绘鉴赏（`ArtActivity.kt`）：内置形象带一张完整立绘（`assets/art`），形象卡片上的“立绘”按钮打开，支持双指缩放和拖动。
