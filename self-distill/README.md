# 自我蒸馏 Self-Distill

一个纯前端的互动网页：通过大量问答收集你的说话方式，交给你自己选的大模型「蒸馏」，得到一个会用你的语气说话的分身。

- **三档题量**
  - 一档 · 浅尝：50 题，约 15 分钟
  - 二档 · 深潜：300–1000 题，目标可调。内置 550 题（一档 50 + 二档 500），超出部分由模型读你的回答后追问
  - 三档 · 无界：不设上限（也可以自己定目标），题库答完后模型持续追问；另外支持自由书写、导入聊天记录
- **三种题型**：开放问答、模拟消息回复（妈妈 / 好朋友 / 领导 / 暧昧对象 / 陌生人……发来一条消息，你怎么回）、风格转写（把一句书面语改成你的说法）
- **语言指纹**：本地统计句长、标点、语气词、表情、口头禅等，蒸馏时一并交给模型
- **蒸馏**：模型读完全部语料，输出一份「人格说明书」。语料超过单次上限时自动分段分析再汇总（map-reduce）
- **对话**：和分身聊天，可以选择你扮演 TA 的什么人（朋友 / 家人 / 同事 / 恋人 / 陌生人），每轮自动挑选和话题、对象相关的原话做示例
- **盲测**：随机抽一道你答过的题让分身作答，两个回答打乱摆在一起，看你自己能不能认出哪句是你写的
- **导出**：说明书 `.md`、分身提示词（可粘贴到任何聊天机器人的系统提示里）、OpenAI 格式微调数据 `.jsonl`、完整备份 `.json`

## 运行

不需要安装任何依赖。

**方式一：直接双击 `index.html`。** 适用于允许浏览器直连的服务商：OpenAI、Claude、Gemini、DeepSeek、Kimi、通义千问、豆包、硅基流动、OpenRouter、xAI。

**方式二（推荐）：用自带的本地服务器启动。** 需要 Node.js 18 或更高版本：

```bash
node server.js
# 打开 http://localhost:8787
```

然后在「设置」里勾选「通过本地代理转发」。很多服务商不允许网页直接调用（浏览器会报 CORS 错误），代理会帮你转发请求。代理只监听本机 127.0.0.1，只接受来自本页面的请求，不保存、不打印任何内容。

如果需要科学上网才能访问某个服务商，请先让终端能联网再运行 `node server.js`（Node 的请求不走浏览器代理）。

## 没有电脑：用手机

整个项目是静态网页，手机浏览器就能跑，只是需要有人把它放到网上。两种办法：

### A. 在 claude.ai / Claude App 里打开（免 Key）

把这个项目作为 claude.ai 的 artifact 页面发布后，用 Claude App 或手机浏览器登录 claude.ai 打开即可：

- **不用 API Key**：服务商自动变成「Claude（claude.ai 内置）」，消耗的是你自己 Claude 套餐的用量。第一次调用会弹窗请你允许。
- **数据存在你的 claude.ai 账号里**：只有你自己能看到（页面作者也看不到），换手机、换电脑打开同一个链接，进度都在。
- **限制**：claude.ai 里的页面不能连接外部网站，所以这种方式下只能用内置 Claude，不能填 DeepSeek / OpenAI 等的 Key。微调数据 `.jsonl` 会以 `-jsonl.txt` 结尾下载，改回 `.jsonl` 即可使用。
- 蒸馏时一次最多送 5 万字左右给模型，语料多时会自动分更多段。

### B. 用 GitHub Pages 托管（用自己的 API Key）

1. 在 GitHub 打开本仓库 → Settings → Pages。
2. Source 选 “Deploy from a branch”，分支选放着本项目的分支，目录选 `/ (root)`，保存。
3. 等一两分钟，打开 `https://<用户名>.github.io/<仓库名>/self-distill/`。

手机上打开后在「设置」里选服务商、填 Key 即可。注意：

- 能直连的服务商：OpenAI、Claude、Gemini、DeepSeek、Kimi、通义千问、豆包、硅基流动、OpenRouter、xAI。
- **智谱 GLM 不允许网页直连**，本地代理在手机上也用不了，所以手机上请换别家，或通过 OpenRouter 这类中转调用。
- Ollama（本地模型）需要电脑，手机上不可用。
- 数据存在手机浏览器里。iPhone 的 Safari 可能清理长时间不访问的网站数据，清浏览器缓存也会丢，**答完一批就去「语料」页导出备份**。
- 可以用浏览器的“添加到主屏幕”，像 App 一样打开。

## 支持的服务商

| 服务商 | 协议 | 默认接口地址 |
|---|---|---|
| OpenAI | OpenAI | `https://api.openai.com/v1` |
| Anthropic Claude | Claude Messages API | `https://api.anthropic.com` |
| Google Gemini | Gemini API | `https://generativelanguage.googleapis.com/v1beta` |
| DeepSeek | OpenAI 兼容 | `https://api.deepseek.com` |
| Kimi（月之暗面） | OpenAI 兼容 | `https://api.moonshot.cn/v1` |
| 智谱 GLM | OpenAI 兼容 | `https://open.bigmodel.cn/api/paas/v4` |
| 通义千问（阿里云百炼） | OpenAI 兼容 | `https://dashscope.aliyuncs.com/compatible-mode/v1` |
| 豆包（火山方舟） | OpenAI 兼容 | `https://ark.cn-beijing.volces.com/api/v3` |
| 硅基流动 | OpenAI 兼容 | `https://api.siliconflow.cn/v1` |
| OpenRouter | OpenAI 兼容 | `https://openrouter.ai/api/v1` |
| xAI Grok | OpenAI 兼容 | `https://api.x.ai/v1` |
| Ollama（本地） | OpenAI 兼容 | `http://localhost:11434/v1` |
| 自定义 | OpenAI 兼容 | 任意中转站、LM Studio、vLLM 等 |

- 模型名只是建议值，模型更新很快，建议点「拉取模型列表」从服务商实时获取。
- 每个服务商的 Key、地址、模型分开保存，切换服务商不用重新填写。
- Claude：使用 `anthropic-version: 2026-10-21`；4.6 及以后的模型会按场景设置思考力度（对话用 `low`，蒸馏用 `high`）；Opus 5 / 5.5、Fable 5.x、Sonnet 5.5 会开启服务端的拒答兜底（`fallbacks: "default"`，被安全策略拒绝时由服务端自动换模型重试）。
- OpenAI 兼容接口如果不接受较大的 `max_tokens` 或 `temperature`，会自动降级重试一次。

## 使用建议

- **像平时打字一样回答。** 语气词、表情、错别字、敷衍的“嗯嗯”、连发几条短消息，都比认真组织的句子更有价值。
- **消息回复题最重要。** 分身最终就是在“回消息”，这类语料越多越像。导入真实聊天记录效果最好。
- 至少答完一档再蒸馏；二档 300 题以上效果会明显好转。
- 说明书生成后可以手动修改，比如补一句“从不用句号”“叫朋友都叫外号”。
- 上下文窗口较小的模型（32K 左右），在「设置 → 高级设置」里把“单次分析最多多少字”调到 15000 左右。

## 隐私

- 所有回答、说明书、对话都存在当前浏览器的 IndexedDB 里，不会上传到任何地方。（在 claude.ai 里打开时例外：同时存一份到你 claude.ai 账号下这个页面的私有空间，只有你自己能读。）
- 只有在你点击「蒸馏 / 对话 / 盲测 / 测试连接」或者题库答完需要模型出题时，才会把需要的内容发给**你自己选的服务商**。
- API Key 默认只在当前标签页有效（sessionStorage），勾选“记住 Key”才会保存在本机。公用电脑不要勾。
- 换设备或清浏览器数据前，记得在「语料」页导出备份。

## 文件结构

```
index.html        页面骨架
css/style.css     样式（支持深色模式和手机）
js/runtime.js     检测是否在 claude.ai 里运行，按需取用内置能力
js/questions.js   题库：一档 50 题 + 二档 500 题 + 自由书写灵感
js/store.js       存储（本机 IndexedDB / localStorage；在 claude.ai 里同时分块存到账号云端）
js/providers.js   各家模型接口适配（含 claude.ai 内置 Claude），统一流式输出
js/distill.js     语言指纹、分段蒸馏、示例挑选、分身提示词、动态出题、聊天记录解析、导出
js/app.js         界面与交互
server.js         零依赖本地服务器 + 跨域代理
```

想加题，直接编辑 `js/questions.js` 里的数组即可。题目 ID 由所在分组和顺序生成，在分组**末尾**追加不会影响已有回答；在中间插入或删除会让后面题目的 ID 错位。
