---
name: model-provider-onboarding
description: "Use when 接新模型供应商进本机并实测选型时。配置→连通→同题对比。"
version: 0.1.0
author: 小南
license: MIT
platforms: [windows, macos, linux]
metadata:
  hermes:
    tags: [llm, provider, model-selection, minimax, deepseek, benchmark, cost]
    related_skills: [hermes-agent, llm-gateway-governance]
---

# 模型供应商接入与实测选型

## When to Use

用户说「把 X 模型接进来」「我体验体验」「这个模型跟现在用的比怎么样」，或者要判断某类活该派给哪个模型时。

**不适用**：组织级多账号收口（那是 `llm-gateway-governance`）。本技能只解决「一台机器上接一家新供应商，并用真实活测出它适不适合」。

## 铁律

1. **密钥只能用户本人提供，不走聊天传递。** 聊天里出现的 key 一律提示事后去后台重置 —— 记录会留存。
2. **先直连测通，再改 Hermes 配置。** 顺序反了会分不清是供应商的问题还是配置的问题。
3. **选型必须用用户真实活测，不看官方基准。** 官方基准脚手架各不相同，分数不可横比；同题实测才有结论。
4. **成本必须实测算，不按官网单价拍脑袋。** 同题跑完读 `usage` 字段算实际花费。

## 五步流程

### 第 1 步：拿密钥（用户本人）

给三行：注册地址 → 后台哪个位置生成 → 充多少够试。国内供应商走国内站（人民币计费），不要给国际站链接。

### 第 2 步：写 .env

用脚本逐行改，**不要用正则匹配 `KEY=` 形式**（内容过滤会把这类模式改写，导致脚本语法坏掉）。做法：`splitlines()` → 逐行判断 `startswith(键名 + "=")` → 替换或追加 → 写回 → 回读校验。

改前必做 `shutil.copy2` 备份带时间戳。

### 第 3 步：确认传输格式与端点（最大的坑）

**同一家供应商，自己直连和 Hermes 内置 provider 可能走两个不同端点。** 必须先在源码里查清 Hermes 用哪个：

```bash
grep -rn "<供应商名>" --include="*.py" hermes_cli/ agent/ | grep -i "base_url\|transport\|api\."
```

查到 `transport: anthropic_messages` 就说明它走 Anthropic 格式，端点通常带 `/anthropic` 后缀，和 OpenAI 兼容的 `/v1/chat/completions` 不是同一个。

| 场景 | 端点形态 |
|---|---|
| 自己用 requests 测 | OpenAI 兼容：`https://<域名>/v1/chat/completions` |
| Hermes 内置 provider | 查 `transport` 字段决定，`anthropic_messages` 一般要 `https://<域名>/anthropic` |

.env 里的 `*_BASE_URL` 只影响 Hermes 内置通道，不影响你直连测。**两边都要通才算接好。**

### 第 4 步：连通性实测

两个端点各打一次极短请求（「只回两个字：收到」），打印 HTTP 状态、耗时、回复正文、`usage`。

成功率判定：能拿到正文即通。**拿到 200 但正文为空不算通** —— 见下面的思考额度坑。

再跑一次 Hermes 自己的通道确认端到端：

```bash
hermes chat -q "用一句话说说你是什么模型" -m <模型名> --provider <供应商>
```

### 第 5 步：同题对比（这一步才产生结论）

**任务要够长、够真实。** 一段 50 字的问答看不出差别，几百字的实际活才暴露脾气。

选用户正在干的活（写剧本、写文案、改代码、读文档），同一个 prompt 给两个模型，记录四项：

```
耗时 / 输出字数 / prompt_tokens / completion_tokens（含 reasoning_tokens）
```

然后按用户的实际验收标准逐项比，不是比「谁写得长」。创作类活的验收维度：开头钩子、台词是否留白、动机是否靠细节推出、结尾是否刻意点题。

## 参数坑（实测得出，按供应商记）

### MiniMax 国内通道（minimaxi.com）

```
MINIMAX_CN_API_KEY     密钥
MINIMAX_CN_BASE_URL    Hermes 内置通道必须带 /anthropic，否则 404
```

推理参数：

| 参数 | 事实 |
|---|---|
| `reasoning_effort` | 默认 `max`。五档 low/medium/high/xhigh/max |
| `max_tokens` | 已弃用，改用 `max_completion_tokens` |
| `max_completion_tokens` | 上限 512K，官方推荐 128K |
| 思考 token | 计入 completion，**思考关不掉** |

**最致命的组合**：`max_tokens` 设小 + 默认 max 档 → 全部额度烧在思考上，正文 0 字，`finish_reason=length`。症状是「HTTP 200、耗时 80 秒、一个字没吐」。

修法：`reasoning_effort: "medium"` + `max_completion_tokens: 32000`。改完同一任务正文 2075 字、37 秒。

参数正确后它思考量仍然很大（写 2000 字剧本时思考 7379 字符 / 2170 tokens），所以**长活给足额度，别按正文长度估**。

### DeepSeek

`deepseek-flash` 与 `deepseek-v4-pro` 都有 thinking，思考 token 单独计在 `completion_tokens_details.reasoning_tokens`。高峰翻倍计费、空闲半价。

## 视频理解实测（MiniMax-M3，国内通道 api.minimaxi.com）

**M3 真能看视频**（2026-12 实测：41 秒 1080p 屏录，界面大标题/底部字幕/金额全部读对）。三步走：

1. 上传：`POST https://api.minimaxi.com/v1/files/upload`，multipart 字段 `purpose=video_understanding` + `file`，返回 `file.file_id`（保留 7 天）。
2. 分析：`POST /v1/chat/completions`，content 里放 `{"type":"video_url","video_url":{"url":"mm_file://<file_id>","detail":"default","fps":2}}`。
3. 读 `choices[0].message.content`；正文进了 `content`，思考在 `completion_tokens_details.reasoning_tokens`。

参数与限额：

| 项 | 事实 |
|---|---|
| 直传 body | 视频 ≤50MB，整个 JSON body ≤64MB |
| Files 上传 | ≤512MB（mp4/avi/mov/mkv），7 天过期 |
| `fps` | 默认 1，可 0.2–5；41 秒@fps=2 ≈ 14.5K prompt tokens |
| 音频 | **不支持**。台词/口播不会被转写，画面里没写成字的说话内容它听不到 |
| 思考 | 必须显式关：body 加 `"thinking": {"type":"disabled"}` |

**坑**：开着思考（默认）+ `max_completion_tokens=4000` → 4000 全烧成 reasoning，`content` 一个字没有，只看到思考片段。关掉思考后同题 2491 completion tokens / 约 55 秒出完整正文。

**验收方法**：别信它的自述。自己 `ffmpeg -ss` 抽几帧用眼睛比对（大标题、字幕、金额、界面状态），小字错读是常态（实测同一屏 9 张卡片的卡片名错了 4 个）。

**它到底是不是"真看视频"（2026-12 实验）**：是抽帧，不是连续编码。12 秒测试片里第 5.21–5.58 秒闪一张红卡，同一段片换 fps 问它：fps=0.5（5 帧）答"没有红屏"；fps=1（12 帧）和 fps=5（59 帧）都读出了卡上的字。三个档位它自报"我看到了 5 / 12 / 59 帧"，与 fps×时长相符；prompt_tokens 也随帧数线性长（1284 / 2322 / 10626，约 180–260 token 一帧）。即：视频被拆成有序图片帧送进去，**帧与帧之间的事全靠帧差推，采样点之间的一切都会丢**。所以快动作、闪屏、短于 1/fps 秒的信息，默认 fps=1 靠运气。要稳定抓住就把 fps 提到 3–5。

## 图片理解与它的硬边界（MiniMax-M3，实测）

单张本地图片不用上传，直接以 `data:image/jpeg;base64,...` 放进 OpenAI 兼容的 `/v1/chat/completions` 的 `image_url` 里就能问，不用走文件上传接口。

**它能做的**：把一张图拆成非常具体的结构化描述（形状、比例、材质、光线方向、构图位置），细节粒度**比人肉眼归纳更细**，适合“从参考图提炼出可文字复用的风格/构图/氛围要素”。

**它做不到的（必须写清，否则白耗一轮）**：

> **拿模型自己写出的描述去重新生成，不能复现那张脸/那个主体。**

实测：让它拆完一个人物面孔再把那段描述丢回生图模型，**相似度只有 20%~40%**，而它会明确指出差在哪儿——「笑起来时苹果肌的饱满度和下巴尖的形态完全找不到」。

原因：文字能描述“大概长什么样”，**描述不了“这张脸的具体坐标”**。所以：

| 目标 | 做法 |
|---|---|
| 提炼风格 / 构图 / 光线 / 氛围 | ✅ 让多模态模型拆成文字，再拿去写提示词 |
| **复现同一个人 / 同一个主体** | ❌ 纯文字不行。走图生图（参考图垫图）、脸部锁定、局部重绘 |
| 验证生成结果像不像 | ✅ 把原图与生成图拼一张，让模型逐项对比并打分（包括差在哪一部位） |

**别把“拆得准”当成“能复现”**——这两件事一个是理解、一个是生成，能力不通用。

**参数坑**：开思考时 `max_tokens=4000` 会全烧在 reasoning 上，`content` 一个字不出（`finish_reason` 常仍是正常值）。看图分析的活给到 `max_tokens: 12000`；或者第一步把提问压短（只要结论、不要解释），减少它自说自话的篇幅。拿到 `content` 后仍需 `re.sub(r"<think[\s\S]*?</think", "", c)` 剔一遍思考块，否则会把思考过程当答案念给用户。

## 模型适配判定

**结论来自同题实测，不是官方基准。**

| 活的类型 | 派给谁 | 依据 |
|---|---|---|
| 写剧本、写台词、写人物 | 留白能力强的（DeepSeek 系） | 台词短句有停顿、动机靠细节推、结尾不点题 |
| 分析长文档、看视频素材、跑工具链 | 上下文大且支持视频输入的（MiniMax M3.1 系） | 1M 上下文、原生多模态，但台词写完整句、爱说教 |
| 日常对话与轻活 | 便宜的 flash 档 | 单价差 2.5–5 倍，日常不值上贵的 |

**创作类的通用判据**：模型越想「把每件事都解释清楚」，越不适合写剧本。把主题直接念出来的台词（「你不用什么都自己扛」「轮到我守你了」）是 AI 味的第一特征。

**遇到编造的事实要当场否掉**：模型为了戏剧性会写出办不到的动作（外人改别人手机通讯录、非家属办医院陪护变更）。这类是硬伤，不是风格问题。

## 确认「我现在到底在跑哪个模型」

Hermes 配置里的 `model.default` 往往是**别名**（`deepseek-flash`、`gpt-5.6-sol` 这类），别名不等于真名，也无法从名字推出是哪一代。别猜，直接读供应商的模型清单：

```bash
# key 从 .env 读，不要写进命令历史；GET {base}/models
python -c "import requests,os;k=[l.split('=',1)[1].strip() for l in open(r'D:/Hermes/.env',encoding='utf-8') if l.startswith('DEEPSEEK_API_KEY=')][0];print(requests.get('https://api.deepseek.com/v1/models',headers={'Authorization':'Bearer '+k},timeout=30).json())"
```

返回的每条带 `id`（要填给接口的字符串）和 **`name`（人类可读的真名）**，还能一次拿到 `context_window` / `max_output_tokens` / `input_modalities`：

```json
{"id":"deepseek-flash","name":"DeepSeek-V4.1-Flash",
 "context_window":1048576,"max_output_tokens":393216,
 "input_modalities":["text","image"]}
```

- **`id` 和 `name` 经常不同代**：本机看到的 `deepseek-flash` 实际是 **V4.1**-Flash，不是 V4-Flash。只念 id 会一路错报给用户。
- 单模型详情：`GET {base}/models/<id>`，同样能看到 `name` 和输入模态。
- **`input_modalities` 里有 `image` 才说明它真能看图**，别靠名字猜。
- 发一个最小请求看返回体的 `model` 字段 + `system_fingerprint`，能进一步确认路由没被中转站偷换。

## 清理废弃条目

**动任何一条 `base_url` 前，先全盘搜这个域名出现在哪几处。** 同一个中转域名常态下同时承载两三件不相干的事：

```bash
grep -n "<域名>" config.yaml        # 可能同时出现在 custom_providers 和 image_gen
grep -n "<KEY名>" config.yaml      # 哪些条目共用同一个 key_env
```

本次实证：一个已经超时失效的文本中转站，和**还在正常出图的**生图通道**用了同一个域名**——只看“这个站挂了”就整条清掉，会把生图一起废掉。判定一个域名死没死，要**逐功能分别测**（文本 `/chat/completions` 挂 ≠ 生图也挂）。

删之前先 `cp` 一份 `config.yaml` 和 `.env` 到带时间戳的备份目录，删完 `yaml.safe_load` 验证语法 + 回读关键字段。

`config.yaml` 的 `custom_providers` 是列表，删某项用**点号索引**：

```bash
hermes config unset custom_providers.1    # 可用
hermes config unset "custom_providers[1]" # 不可用，报 key not set
```

删完回读确认列表剩下什么，别只信命令回执。

**用户看到模型选择器里有不认识的模型**（比如本地 ollama 的条目），先查三处再回答：端口是否响应、进程是否存在、`custom_providers` 里是否有残条目。三者都空就是**配置残留，界面上的绿字只是样式，不代表连通**。

## 「永久免费」的 API 要不要接（广告换算力型）

用户甩来「据说永久免费」的接口时，**先把官方文档里这四件事查出来再回答**，不要直接答应或直接否掉：

1. **钱从哪来** —— 免费额度几乎都是赞助商广告换的：请求发出后平台会把「相关赞助商报价」插进模型能看到的上下文，再由模型自己判断留不留。**广告是进上下文的，不是页面上弹窗**，它会被当素材用，混进剧本、方案、回答里。
2. **额度口径** —— 分清「软上限」（超了降级到弱一档模型）和「硬上限」（超了直接 429 到次日），别只读宣传语里的日额度。按次数还是按 token 算也要看清。
3. **数据流向** —— 这类平台通常有运营遥测与 QA 日志保留。**涉密材料（会议录音、公司战略、客户资料）一律不走**，这是用户的硬铁律，不是可权衡的偏好。
4. **商用授权** —— 文档明写「允许商用」才可用于交付物；没写就当不允许。

**判定口径：能当备胎，不能当主力。** 主通道（官方付费）保持不动，免费通道只接不敏感的活。结论报给用户由他决定，不要自己切过去。

## 本机推理引擎（Magnitude 这类「权重放本机、GPU+内存+SSD 分层」的引擎）

云端供应商之外的另一类模型来源：**把权重放本机，不花钱、不出网**。代价是慢、占硬盘、和别的东西抢显存。**它只能跑文字模型，生图生视频一概替代不了。**

### 装（Windows，实测跑通）

```bash
# 桌面版（含 CLI，推荐；带界面能看硬件测评与模型推荐）
powershell -NoProfile -ExecutionPolicy Bypass -Command '& ([scriptblock]::Create((irm <官网>/install.ps1))) -Desktop'
# 只要 CLI（服务器/无头）
irm <官网>/install.ps1 | iex
```

- 脚本自带签名校验与 checksum，跑完打印 `Installed app and CLI`
- **CLI 真身在一带空格的目录里**：`C:\Users\<user>\AppData\Local\Programs\Magnitude CLI\magnitude.exe`。
  `Programs\Magnitude\magnitude`（无 .exe）是 GUI 壳，**直接执行什么都不打印**——别据此判断「没装好」。
- 首次安装后服务自己起来，`status` 显示 `Runtime Ready`、`Address 127.0.0.1:<port>`

### 上手顺序（别跳步）

```bash
M="C:/Users/<user>/AppData/Local/Programs/Magnitude CLI/magnitude.exe"
"$M" hardware          # 型号 / CPU 核数 / 内存 / 每块 GPU 的 VRAM 与加速后端 / 当前占用
"$M" status            # 服务状态、地址、当前加载的模型
"$M" models recommend  # 按本机实测推荐模型（含每档量化的体积、速度、上下文、放置方式）
"$M" models pull <model-id>
"$M" models load <model-id>
"$M" connections       # 把模型接到 agent 侧（官方列出支持的 harness）
```

**PITFALL：`models recommend` 第一次跑只说「还在测量本机」然后就没结果**（`Measuring N more quants`）。
不是报错，等 90 秒再跑一次，才会吐完整表格。这一轮别当成失败去查日志。

**读推荐表的三个关键列：**

| 列 | 含义 |
|---|---|
| `PLACEMENT` | `Fits in GPU`（全进显存，稳）/ `Streams from RAM`（一部分靠内存/硬盘流式，慢）/ `Doesn't fit`（跑不了） |
| `SPEED` | 估的 tok/s。**稀疏 MoE 的快是「每字只叫醒几个专家」换来的**，全套专家仍要占地方 |
| `Intelligence` | 同体积档的强弱参考；量化越低越省地方但越笨，Q2 与 Q4 差别肉眼可见 |

**测出来的数字跟测量那一刻的可用内存绑定**：机器上开着浏览器、聊天软件时可用内存被吃掉一半，推荐会明显缩水。
先关大占用来重测一次，再按那份结果选模型。

### 下载卡在 HuggingFace

模型权重全从 HF 拉，国内直连 `huggingface.co` 会超时（`hf-mirror.com` 能通）。**先测连通性再开始拉**，否则下到一半卡死。

**两条必须一起做的动作，少一条就失败：**

1. **桌面版的 service 不读你 shell 里的环境变量。** 代理只在你自己那个终端生效，而实际发请求的是 app 起的独立进程。症状是 `Hugging Face search failed`。修法：杀掉桌面 app 全部进程，改用带代理环境变量的 `magnitude serve` 顶替（`status` 里 Owner 会从 `Desktop` 变成 `Headless`）。文档明写「the desktop app always wins」，所以杀进程不是可选步骤。
2. **`NO_PROXY` 必须排除 `127.0.0.1,localhost`。** 忘了就会把访问本地服务的请求也塞进代理，返回 `Health returned HTTP 502`——看到 502 先查 `NO_PROXY`，不是服务坏了。

代理端口别猜，读系统设置：`reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings" | grep -i ProxyServer`。用户说「我开代理了」指的是系统代理，Rust/Python 程序默认都不读它。

### 下载、加载、接入的四个反直觉点

- **`models pull` 立刻返回**，只打印 `Downloading …`。它只是把任务交给服务。失败原因在 `models show <id>` 的 `Installation` / `Reason` 字段里——本次两次失败（磁盘不足、网络）都只有这样才看得到。
- **默认下到 C 盘**（`~\.magnitude\models`），70 GB 直接吃穿。`models folders` 只管扫描目录、不是下载目标。可用的解是 `mklink /J` 把默认目录联接到别的盘，不需要管理员权限，程序无感。
- **下完是编译不是可用**：`Compiling → Optimizing → Installed`，现场编显卡内核要十几分钟。`models load` 也是异步的（0.4 秒返回），要等 `status` 里 `Active model` 出现才算加载完。
- **别自己猜推理端点**。`127.0.0.1:10100` 是 Web UI，`/v1/*` 全返回 HTML；真正的引擎在另一个端口且要 key（直接打 401）。正确做法是 `connections connect <harness>` 让它自己往 config.yaml 写 provider（endpoint 带 `/proxies/<harness>` 这一层）。

### 实测速度跟推荐数字差一个数量级

`models recommend` 的 tok/s 是按「测量那一刻的空闲内存」算的，不代表你边开浏览器边跑的真实速度。实测：引擎预测 72 tok/s，实际 10~11 tok/s（内存 95.7%，28.8 GB 权重每次从 SSD 读）。

**判断速度要跑三问以上取稳定值**——冷启动首问 2.7 tok/s，第二问 8.2，第三问 11.3，缓存逐步填充。用第一问下结论会错得很难看。

**质量倒不是短板**：2-bit 量化下定义、创作、推理三类活都能用，创作类还有环境声、动作带动机。该担心的是速度不是智商。

### 接进 Hermes 之后：两个默认设置会让它「看起来卡死」

`connections connect hermes` 会自动往 `config.yaml` 写 `providers.magnitude`（端点带 `/proxies/hermes` 一层、`api_key: magnitude-local`），**同时写一条 `agent.reasoning_overrides` 把思考档设成 `xhigh`**——对本来就慢的本地模型雪上加霜，一个「什么是分镜」的问题光思考就十几秒。

再叠上 `display.show_reasoning: false`，屏幕上一点进度都看不到，用户只会报「卡住了」。实测同一简单问题三档耗时：`low` 13.0s / `high` 16.0s / `max` 6.9s（第三轮已在缓存里，别拿单轮定论）。

修法两条，都必须走 `hermes config set`：

```bash
H="D:/Hermes/hermes-agent/venv/Scripts/python.exe"   # 工具目录那个 3.14 python 找不到 hermes_cli 模块
"$H" -m hermes_cli.main config set "agent.reasoning_overrides.<完整模型id>" low
"$H" -m hermes_cli.main config set "display.show_reasoning" true   # 只用于诊断，看完关回 false
```

⚠️ **`patch` / `write_file` 改 `D:/Hermes/config.yaml` 会被硬拒**（`Refusing to write to Hermes config file`）——这是安全闸不是权限问题。改 Hermes 自身配置只有 `hermes config set/unset` 一条路，别绕着用 shell 改文件。

### 这台机器能不能跑：先量「物理内存 ÷ 模型体积」

| 比值 | 实测 |
|---|---|
| **< 0.5**（31 GB 内存 / 67 GB 模型） | 稳定 10~11 tok/s，比标称慢 7 倍；简单问答 7~13 秒，复杂活顶到 Hermes 180 秒超时线；上下文还会被内存压掉一截 |
| ≥ 1（模型整份能常驻内存） | 才有可能接近标称速度 |

**比值不到 0.5 时别硬推**：速度掉一个数量级、上下文缩水、量化降智三样一起亏。直接给用户两个真选项——换 12 GB 级模型全进显存（快 6 倍），或者加内存条；不要用「再调调参数」拖着他。

**用户会问「C 盘不是拿 100 GB 当内存了吗？」—— pagefile 是硬盘不是内存。** 实测这台机 100 GB 页面文件当时只用了 4.3 GB（峰值 4.65 GB）；NVMe 读写约 5 GB/s，比内存（约 80 GB/s）慢一个数量级，而且 C/D 还是同一块盘，读权重和换页互相抢带宽。**瓶颈永远是物理内存**，别把 pagefile 当解法报给他。

### 下线本地引擎（用户决定不用了）

按这个顺序收尾，别只删模型留一堆常驻：

1. 停服务：`process_manage` 杀掉 `magnitude serve`（或任务管理器结束 `magnitude-*.exe`）
2. 删启动项：`%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\` 下的自启 vbs/bat
3. 模型文件先留着（重下要一小时，不占资源只占硬盘），**用户明确说删再删**
4. Hermes 里的 `providers.magnitude` 可以留着（不切就不消耗），或 `hermes config unset providers.magnitude`

**用户说「清掉今天本地部署所有相关文件和应用」→ 按这张清单整拆（实测一遍过）：**

- 先跑它自己的卸载器：`"C:\Users\<user>\AppData\Local\Programs\Magnitude\Uninstall Magnitude.exe" /S`（Electron NSIS 静默卸载）。**跑完桌面版目录、`Magnitude CLI` 目录、开始菜单快捷方式、注册表卸载项会一起消失**——别再去手删这两个目录
- 手删：`%USERPROFILE%\.magnitude`（约 470 MB）、模型目录（`D:\Magnitude`，约 66 GB；当年用 junction 挪过去的就删 D 盘那个真实目录）、`Startup\magnitude-serve.vbs`
- Hermes 侧两条一起拆：`hermes config unset "agent.reasoning_overrides.<完整模型id>"` + `hermes config unset providers.magnitude`（`connections connect` 写进去的两条都要清）
- 收尾核验五样（全过才算干净）：`grep -c magnitude config.yaml` = 0｜`yaml.safe_load` 通过且 `model.default` 仍是 `deepseek-flash`｜全盘 `find -iname '*magnitude*'` 无残留｜注册表 Uninstall 查无｜`psutil` 无 `magnitude*` 进程

完整的装配、代理、目录联接、端点配置与质量抽样见 `references/magnitude-windows.md`。

## Pitfalls

- ❌ 改 `.env` 用正则匹配 `KEY=` → 内容过滤会改写这段模式，脚本变语法错。逐行 `startswith` 判断。
- ❌ 只测 OpenAI 兼容端点就宣布接好 → Hermes 内置通道可能走 Anthropic 格式，要分开测。
- ❌ 声称「接好了」但没跑 `hermes chat --provider` 端到端 → 直连通不等于 Hermes 通。
- ❌ 用 max_tokens 控制思考型模型的输出 → 用 max_completion_tokens，否则额度被思考吃光。
- ❌ 视频理解只关思考额度不关思考开关 → 加 `"thinking": {"type":"disabled"}`，否则额度还是被推理吃光、正文为空。
- ❌ 指望 M3 转写视频里的说话声 → 它只支持文本/图片/视频画面，音频要另走转写流程。
- ❌ 拿官方基准分排序模型 → 各家脚手架不同，分数不可横比；只信同题实测。
- ❌ 用一段短文对比写作能力 → 短文拉不开差距，要几百字的真实活。
- ❌ 忘记算思考 token 的花费 → `usage` 里看 `reasoning_tokens`，它按输出价计。
- ❌ 用户把 key 发在聊天里就直接收下不提 → 用完必须提醒去后台重置。
- ❌ 拿配置里的别名当模型真名 → `deepseek-flash` 之类的 id 跟实际代次常常不一致，必须打 `/models` 读 `name` 字段。
- ❌ 看到一个 `base_url` 失效就整条删 → 同一个域名可能同时供着生图等还在用的功能，先 grep 全部引用、逐功能分别测。
- ❌ 拿本地推理引擎当「省钱方案」推销 → 先算账：云端 flash 档一天认真干活也就几块钱，为它下载几十 GB、忍受降速、还跟生图工具抢显存，多数时候不划算。**它真正的价值是「涉密材料不出这台机器」**，卖点写这个。
- ❌ 接入后只测 API 直连就交付 → `connections connect` 会顺手写 `reasoning_overrides: xhigh` 和 `show_reasoning: false`，两样叠加就是「界面卡死」；接入必查这两条并调成 low + 打开思考显示。
- ❌ 用 `patch`/`write_file` 改 `D:/Hermes/config.yaml` → 被安全闸硬拒；改 Hermes 自身配置只走 `hermes config set/unset`。
- ❌ 本地模型慢就一味调参数 → 先量「物理内存 ÷ 模型体积」，比值 < 0.5 是硬件不匹配，调参救不回来，直接给换模型或加内存的建议。

## Verification Checklist

- [ ] `.env` 已备份，两个变量写入并回读打码确认
- [ ] 直连端点返回正文（非空）
- [ ] `.env` 里 BASE_URL 与 Hermes 的 transport 格式匹配
- [ ] `hermes chat --provider ... -m ...` 端到端返回正文
- [ ] 推理参数已按供应商坑位设对（思考额度、弃用参数）
- [ ] 同题实测至少跑过一项用户的真实活，四项数据齐全
- [ ] 适配结论写清「哪类活派给谁」而不是「谁更强」
- [ ] 已提醒用户重置聊天里暴露过的密钥
