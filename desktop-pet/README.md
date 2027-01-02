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

## 1.5.2
- Claudette 的角色卡（`CardStore.claudette`）成为内置卡：成年人、穿着随便且觉得自己很正常、平和有点呆、认死理、记仇、说话直、惹急了会说“靠”“烦死了”这一级的粗口（不骂人祖宗、不用歧视词）。她的离线台词也换成她的口气（`Lines.blunt`）。
- 形象搭配（`Pairing.kt`）：换形象时带上搭配的角色卡和声音（Clau娘 → Claude大小姐 + 华燕，Claudette → Claudette + Melo）。离开一个形象时记下当时用的卡和声音，换回来时恢复，所以手动改过的会被记住；“形象”页可以关掉搭配。搭配的声音还没下载时先用现在的声音，下好后自动换上。
- 默认声音：华燕在安装包里；Melo 第一次打开 App 时在 Wi-Fi 下自动下载，移动数据下先问一次（`DefaultVoices`）。手动删除或取消后不再自动下载。
- 聊天里发图片（`ChatImages.kt`）：聊天窗口的 🖼 选图，长边缩到 1280 像素存成 JPEG（`files/chat_images`，不进云备份），以 `【图片】` 消息连同图片发送；紧接着的追问会再带上这张图。模型不收图片（4xx 或报错里提到 image / vision 等）时，自动去掉图片重发，并在消息里注明“图片没能发给你”，她会照实说没看到；聊天记录里显示“当前模型不支持识图”。同一个模型这次运行里之后直接不带图。删除对话时一并删除图片。
- 自定义服务商：地址自动整理（全角标点、空格、缺 `https://`、贴了完整的 `/chat/completions`）；返回 404 或网页时自动试着补 `/v1`，成功后改好保存；Key 去掉空格、零宽字符和 `Bearer ` 前缀；自定义接口可以不填 Key（局域网的 Ollama、LM Studio 等），并允许 http；同主机的重定向会跟随；`<think>` 推理内容不显示；新增“查询这个接口有哪些模型”。错误信息改成能看懂的说明（域名、端口、证书、Key、额度、余额……）加原始信息。
- 测试：用本地假服务器测补 /v1、网页回应、图片被拒后重发、两种格式带图、重定向、推理标签、模型列表；搭配的切换与记忆；图片缩放与清理。

## 1.5.3
- 导入自定义语音包（`CustomVoices.kt`）：“语音包”页面可以选压缩包或文件（`ACTION_OPEN_DOCUMENT`，可多选），也可以选文件夹（`ACTION_OPEN_DOCUMENT_TREE`）。格式按文件头判断：tar.bz2 / tar.gz / tar / zip 解开，7z / xz / rar 给出说明；路径不能跳出导入目录，文件数和解开后的大小都有上限，导入前先检查剩余空间。
- 识别模型：直接读 ONNX 文件里的 `metadata_props`，不加载整个模型（`OnnxMeta`）。`model_type` 是 vits / matcha / kokoro / kitten 的照常加载；没有元数据但旁边有 Piper 的 `.onnx.json` 的，按 Piper 声音处理：从 `phoneme_id_map` 生成 `tokens.txt`，在模型末尾追加 sherpa-onnx 需要的元数据（`comment=piper`、`voice`、`has_espeak`、`n_speakers`、`sample_rate` 等），借用内置华燕的 espeak-ng 数据（只有中文和英文；其他语言请用自带 espeak-ng-data 的 sherpa-onnx 压缩包）。同一模型有多个版本时选 Matcha 的 3 步版、全精度版（超过 120 MB 才改用 int8）。Matcha 需要一起选上声码器（vocos / hifigan）。Git LFS 占位文件、训练用的 .pth / .ckpt、需要参考录音的克隆模型、一次选了好几个声音，都会给出具体说明。超过 20 MB 的 `.far` 规则文件不导入（aishell3 的有 173 MB，手机上太占内存），数字和日期由 `.fst` 处理。
- 导入的声音存在 `files/voices/custom-xxxx`，用 `pack.json` 描述（类型、语言、采样率、声线名、词典、规则、是否借用内置 espeak、是否能读英文），可以改名、删除。`VoicePacks.find` 需要 Context，`VoicePacks.all(c)` 是内置目录加导入的声音。新增 Kitten 的加载，Matcha 也可以用 espeak-ng 数据，规则支持 `.far`。
- 试一个导入的声音时用严格模式：加载失败就报告原因，不悄悄换成华燕；“使用”时先试读一句，没出声就换回原来的声音。加载导入的模型前先写一个标记文件，加载完删掉；下次还在说明上次加载时语音进程崩溃了，不再自动加载，手动试听时才重试。
- 声线超过 16 个时用滑条选。
- 安装包加上 v1（JAR）签名（旧密钥；`sign-release.sh` 和 Gradle 的签名配置都打开，签完检查）。Android 本身在 minSdk 26 不需要它，但有些手机的安装器、安全扫描只找 META-INF 里的签名文件，会报“解析失败，安装包没有签名文件”。
- Claudette 角色卡：“有点呆，反应慢半拍，把比喻听成字面意思”改成“慢悠悠的，对不感兴趣的事懒得多想；但问到正事时脑子很清楚，答得靠谱”，免得模型回答正经问题时装傻。
- “标贝”的上游压缩包重新上传过，更新了固定的 SHA-256 和大小（之前的下载会一直校验失败）。
- 测试：ONNX 元数据读写；Piper 转换（tokens 的空格符号、元数据、语速）；Matcha 选步数和声码器；Kokoro zip 自带 espeak；路径穿越；各种拒绝的说明；改名、使用、删除后的回退。另外用 sherpa-onnx 1.13.8 实际加载了导入后的 Piper 华燕、Matcha 标贝、VITS aishell3、Kitten nano：都能出声，Piper 华燕转换后的输出和内置华燕逐采样一致。

## 1.6.0
- 长期记忆（`Memory.kt`）：每个角色一份，存在 `memory` 偏好里（`card:<id>`，最多 40 条、每条最多 100 字）。系统提示末尾加上“【记忆】”一节，并说明可以在回复最后另起一行写 `【记住】…` 或 `【忘掉】…`（每次最多一条，不记琐事）；这一行从回复里拿掉，不显示也不朗读，结果在回复下面以小字注明“她记下了：…”。去重按去掉空白和标点后的包含关系，“忘掉”也按包含关系匹配。聊天窗口新增“记忆”：开关、列表（新的在前）、单条删除、全部忘掉、手动添加（“我……”存成 `{{user}}……`）。删除角色卡时一并删除它的记忆。
- 备份与恢复（`Backup.kt`）：一个 zip，`backup.json` 里是 pet / chat / history / cards / memory / reminders 六个偏好文件（带类型），另外是 `files/chat_images` 和 `files/skins`。Key 只在勾选时放入；恢复时备份里没有 Key 就保留本机的；下载重试时间这类只属于本机的状态既不备份也不覆盖；`updates` 不备份。恢复先解到 `files/.restore` 并检查（文件名不能跳出目录、只收这两个文件夹、文件数和大小有上限、应用名和格式版本），确认后才替换偏好、并入图片和形象；替换前先停掉桌宠，恢复后再启动。
- 对话导出为文字（`ChatStore.transcript`）：去掉表情标记，图片写成 `[图片]`，附注照抄；10 万字以内可以直接分享，更长的存成 .txt（`ACTION_CREATE_DOCUMENT`）。
- 模型列表：所有服务商都能查（预设服务商用固定地址，不补 /v1）；去掉 Gemini 的 `models/` 前缀；过滤掉不能聊天的模型（embedding、tts、whisper、图像、审核、realtime 等；全被过滤时按原样显示）；Anthropic 官方接口只发 `x-api-key`，和聊天请求一致。模型下线、改名或不存在时（Anthropic 的 `model: …`、OpenAI 的 does not exist、Gemini 的 not found、DeepSeek 的 Model Not Exist、Groq 的 decommissioned、Ollama 的 not found、One API 类中转的“无可用渠道”等），提示去查询可用的模型。
- 语音包下载：GitHub 直连报告的大小和固定值不同（`Changed`），或下载完整但 SHA-256 不符时，只从 GitHub 直连（不经镜像）按新大小重新下载（上限为原大小的两倍加 100 MB，可以续传），再检查解开后 `keep` 列表里的文件都在、`.onnx` 都是完整的 ONNX，通过才安装（`.installed` 记为 changed）。只有镜像报告大小不同、直连又连不上时，说明需要直连 GitHub；GitHub 返回 404 时说明文件已经不在。这些情况都会提示可以手动下载后用“导入的声音”导入。
- “关于”：隐私说明和开源许可（`assets/licenses.txt`：sherpa-onnx、ONNX Runtime、espeak-ng 数据、华燕、Apache Commons、Kotlin 标准库，附 NOTICE 和 Apache-2.0 / MIT / GPL-3.0 全文）。华燕的数据集许可如实写“未注明”，SenseVoice 注明 FunASR 模型开源协议。`OnnxMeta` 认得 ONNX 1.18 新增的顶层字段 26。
- 时间（`TimeWords.kt`）：系统提示里写上当地的日期、星期和时间；新消息带时间戳（`Msg.at`，旧消息为 0）；离上一条消息超过 3 小时会告诉她隔了多久。聊天窗口相隔 30 分钟以上的消息之间显示时间（今天 / 昨天 / 前天 / 日期），导出的文字也带时间。记忆在提示里附上记下的日期，并要求把“明天”“下周三”这类说法换成具体日期再记；记忆可以点开修改（保留记下的日期，和别的记忆重复时合并）。
- 提醒（`Reminders.kt`）：她在回复最后写 `【提醒】yyyy-MM-dd HH:mm 事情` 或 `【取消提醒】事情`，这些行从回复里拿掉；时间读不懂的提醒行也拿掉，并注明没定上。提醒存在 `reminders` 偏好里，用 `AlarmManager` 定时：能用准点闹钟时用 `setExactAndAllowWhileIdle`（Android 13 起声明 `USE_EXACT_ALARM`，12 用 `SCHEDULE_EXACT_ALARM`），否则 `setAndAllowWhileIdle`。到点时发通知（“提醒”渠道，高优先级，带“10 分钟后再提醒”按钮），桌宠在屏幕上时用当前角色的口气说出来。开机、更新后、准点闹钟权限变化时，以及打开 App 或桌宠时重新定时；错过一天以内的补发并注明原定时间，更早的不再打扰。一次性的，最多 50 个，最远 400 天。提醒随备份走（恢复前先撤掉旧的闹钟）。提示里列出已定好的提醒，示例时间总是明天 8 点。
- 聊天：“重试”和“重新回答”（`ChatClient.again`）：前者重发最后一条没收到回复的消息（截屏和“互动”不重发），后者在新回答到了以后才替换旧回答，失败时旧的还在。回复上限 Anthropic 1024、OpenAI 兼容 1200、OpenAI 官方 `max_completion_tokens` 4000；因为长度停下的回复末尾标“没说完”。读超时从 90 秒放宽到 180 秒。
- 省电：桌宠站着、坐着、做小动作、挂着时每约 1/30 秒更新一次，睡觉时约 1/20 秒；被拖动、下落、走路、爬墙、手指按着时每帧更新。
- 角色卡导出（`CardImport.export`）：chara_card_v2 JSON，人设放在 `description`，开场白在 `first_mes`，另在 `extensions.clauniang.persona` 存一份原样，导回来不加前缀、不变样。
- 其他：全局主题 `AppTheme`（橙色强调色）；角色卡页设置浅色状态栏；凌晨 0–4 点的“休息提醒”换成劝睡的台词；诊断信息加上通知、准点提醒和待提醒数量。
- 测试：记忆的提取、去重、修改、遗忘和一次完整的问答往返（本地假服务器）；提醒的解析、定时（准点与否）、触发一次、稍后再提醒、取消、重启后补发与放弃、随备份恢复、从回复到下一次提示的完整往返；时间的说法；重试和重新回答（失败时保留旧回答）；没说完的标注；角色卡导出再导入；备份往返（值的类型、Key 保留与否、本机状态、形象合并）、拒绝非备份文件和更新的格式、路径穿越；导出文字；模型列表的过滤和请求头、下线模型的识别；语音包换了文件（大小不同、内容不全、模型损坏、续传、404）；所有页面在全新安装和有记录时都能打开（Robolectric）。

## 1.6.1
- 桌宠窗口贴身：以前窗口是整块 152×190 dp（按大小缩放）的长方形，透明的边也挡点按。现在 `PetController.fitWindow()` 每帧用当前动作帧的不透明范围（`Sprites.opaqueBounds`，按缩放后的帧算一次并缓存），经过 `PetView` 的同一套变换（翻转、呼吸缩放、旋转、上下偏移，`PetView.visibleRect`）再并上头顶特效，四周留 4 dp，得到窗口该盖住的范围；窗口立刻长大，缩小要差出 20 dp 才缩，免得呼吸时每帧改窗口大小。`PetView` 以 `boxW/boxH` 作整个画框，按窗口的起点 `winLeft/winTop` 平移后照原样绘制。物理和位置仍按整个画框算，只是 `pushLayout` 把窗口放到画框里的那一块。
- 穿透模式（`Prefs.passThrough`）：桌宠窗口和气泡窗口加 `FLAG_NOT_TOUCHABLE`，透明度取 `min(0.8, InputManager.maximumObscuringOpacityForTouch)`（安卓 12 起系统拦下穿过更不透明的其他应用窗口的点按）。常驻通知多了“穿透 / 取消穿透”按钮（`PetService.ACTION_PASS_THROUGH`，带 `EXTRA_ON`），主界面“桌面行为”里也有开关。打开时收起头顶输入框，正被拎着的话让她掉下去。
- 测试：`visibleRect` 和平台 `Matrix` 按 `onDraw` 同样顺序变换的结果一致（翻转、呼吸、旋转、偏移的组合）；不透明范围忽略几乎透明的像素；窗口范围包含身体和特效、比整个画框窄得多。

## 1.7.0
- 三个内置形象：Claude、Claudette（各有新旧两套画风，`Skin.classicDir` + `Skins.setClassic`）和 Claurie；流程见 `tools/pipeline/claude|whitedress|claurie/`。
- Claurie 的声音：`VoiceKind.ZIPVOICE`，照着语音包里的几秒参考音频现场合成；语音包由发布流程从公开模型做出来（`tools/pipeline/claurie/voice/build.sh`），固定挂在 1.7.0 的发布页，**不要删**。

## 1.7.0.1
- 旧版 Claudette 从原图重新抠了一遍（`tools/pipeline/whitedress/paper.py`）：以前只看白块外圈 4 像素够不够深，发丝边的过渡色把比例拉低，头发圈里的纸就漏掉了；现在看外圈是不是棕线或橙发（裙子和皮肤外圈是粉的）。
- `wave4` 原图上排的脚被格子边切断，抠出来是空的；`frames2.py` 里的 `mend_feet` 用下排的脚补上。
- 旧版 Claude 头发缝里 23 处小白点用 `tools/pipeline/pockets.py` 直接在成品上清掉。

## 1.7.0.2
- 新版画风三个人发色分开：作者给了 Claudette、Claurie 的新底图（`generated/*/base-1.7.0.2.png`），`tools/pipeline/haircolor.py` 从新旧两张底图学出每种深浅的发色怎么变，再套到全部 72 张上；发饰花、眼睛、皮肤、衣服不动。原来的分格原图（`generated/*/…jpg`）还是旧发色，重新抠图后要再跑一遍。
- Claurie 去掉泪痣：大部分由 `haircolor.py --moles` 找到，剩下的和另一只眼角那颗小的写在 `claurie/last_dots.py`；`claurie/fly_eye.py` 修好举手时发白的右眼。顺序：`fly_eye.py` → `haircolor.py --moles --stripes` → `last_dots.py`。
- `tools/pipeline/lineart.py`：从底图提取纯线稿，成品在 `generated/lineart/`。

## 1.7.0.3
- 拖拽卡顿：1.6.1 起 `fitWindow()` 每帧按画面贴身改窗口大小，而拎着她时她一直在左右歪，模拟拖 3 秒（180 帧）要改 25 次大小，落地再改 7 次。现在 `DRAG`、`FALL`、`LAND` 三个状态窗口固定成整个方框，平时要连着松了 0.4 秒才收小；同样的模拟各只改 1 次（`DragTest`）。
- 手指移动时不再单独更新窗口，交给同一帧的 `update()`。
- `Sprites.keepReady()`：拎起、下落、落地的图和汗滴贴纸在后台线程先解好，不会被缓存挤掉。
- 气泡只在文字变化时重新测量，跟着走时只挪位置。
