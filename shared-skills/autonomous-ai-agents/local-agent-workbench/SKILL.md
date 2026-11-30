---
name: local-agent-workbench
description: "Use when 装/选/用本机多 agent 工作台（OpenMausBot 等）。"
version: 1.0.0
author: Hermes Agent
platforms: [windows, linux, macos]
metadata:
  hermes:
    tags: [MultiAgent, Deployment, Local]
    related_skills: [agent-team-orchestration, hermes-agent]
---

# 本机多 agent 工作台

用户说「让 bot 记住自己的角色」「养一只 bot 团队」「多 agent 协着干活」、「我要装那个开源 bot 项目」时走这里。管的是**装哪个、怎么装、怎么起、怎么派活**；至于「指令怎么分派」的方法论在 `agent-team-orchestration`。

## 第 0 步：先把名字念全给用户确认

**OpenManus 和 OpenMausBot 只差两个字母，是两个完全不同的东西——装错了整轮白干。**

用户口头说「那个 bot 开源项目」「那个视频里的」时，先把**完整仓库名 + 一句话定位**念回去：“你说的那个是不是 XXX，它是做 YYY 的？”确认再动。**不要凭发音或近似拼写直接开装**，也不要因为“听起来像”就先装一个再说。

## 第 1 步：分清它到底是哪一类

| 形态 | 本质 | 代表 | 用户想要什么时选 |
|---|---|---|---|
| **单脑任务 agent** | 一个 agent 循环，领一个任务、自己调工具、交结果 | OpenManus | 只想让 AI 帮干一次性活 |
| **bot 团队工作台** | 聊天应用外壳 + 本地编排服务，多个 bot 各占一条线程、各自一份人设配置 | **OpenMausBot** | 要「每个 bot 永远记住自己的角色」 |
| **官方 agent harness** | 模型厂商出的插件化运行底座（模型/工具/技能/调度全拆成插件） | DeepSeek Harness | 想把模型能力榨到极限 |
| **商业办公工作台** | 装上去的桌面 app，自带专家/技能/专家组体系 | 腾讯 WorkBuddy | 要开箱即用、有客服、能接飞书 |

**关键判据**：用户抱怨「总是忘记自己的角色」——要的是**bot 团队工作台**，不是单脑 agent。前者把角色写进持久化配置、一条 bot 一条线程互不串味；后者角色只活在当前对话的 prompt 里。

## 第 1.5 步：先定「要不要碰本机」——这决定装 CLI 版还是桌面版

装之前必须问清这件事，装完再改等于重装。

| 你打算让 bot 干的事 | 需要的版本 |
|---|---|
| 只在聊天里干活、读写 bot 自己的工作目录、调模型 | npm CLI 起的服务够用 |
| 操作你正在用的 Windows 程序、截屏读屏、点鼠标按键、读写任意本地文件 | **必须官方桌面 App（Electron 版）** |

**机制**：工作位置里的「这台 PC」（内部 place=`local`，能力字段 `localComputer`）要求 Electron 主进程通过私有 utility-process 端口，把 CUA 驱动连接递给「它亲手启动的那一个子进程」。普通 node 进程里 `process.parentPort` 不存在，于是 `desktopComputer.connection()===null` → 瓦片禁用；就算绕过界面强制选中，服务端 `mountHostComputer` 也会抛 `thisComputerNotReadyError` 拒绝这一轮。

**所以下面这些全都不管用，别花时间试**：改配置、加环境变量、装 agent-browser、单独装 Cua、手写 `cua-connection.json`（`readCuaConnection` 只有定义、没有调用点）。

**两个容易误判的邻居**：
- `GET /api/health` 里的 `"box":"off"` **不是**本机电脑开关。box 是给 bot 套 bwrap 隔离沙箱，只在 Linux 云角色（`OMB_CLOUD_ROLE=home/team`）且真探测到 bwrap 时才 on；Windows 本地必然 off。
- **browser engine 与「这台 PC」是两条独立的路**。补装 agent-browser 只会点亮「浏览器」那一项，永远不点亮「这台 PC」；反过来 `agent-browser.exe` 已装好、Chrome 已认到，本机电脑照样是灰的。

**换装代价**：CLI 版数据在 `--data-dir` 指的地方，桌面版数据在 `~/.openmausbot`，**两套不通用**。从 CLI 版换桌面版 = 人格 / 记忆 / 技能重搬一遍，所以这个决定必须在第一次装之前做完。

## 第 2 步：OpenMausBot 部署（实测流程）

前置：Node ≥ 24。**不需要 Docker、不需要云虚拟机、不需要注册账号**。

```bash
# 装（npm 包，落在目标目录的 node_modules 下）
cd /d/Hermes/apps/OpenMausBot && npm i openmausbot

# 起服务（默认只监听 127.0.0.1:8799，webhook 在 8800）
./node_modules/.bin/openmausbot serve --port 8799 --data-dir "D:/Hermes/apps/OpenMausBot/data"

# 另开一个终端拿配对码
./node_modules/.bin/openmausbot pair --label <设备名>
```

`pair` 输出一次性配对码，**有效期约 10 分钟、只能用一次**。把码连同 `127.0.0.1:8799/pair#code=<码>` 一起给用户，提醒尽快用；过期就再 `pair` 一次（不需要重启服务）。

**不要给带 `http://` 前缀的完整链接**（会触发消息里的链接弹窗），写裸地址让对方粘到地址栏。

## 第 3 步：建 bot 与派活

一个 bot = 一条聊天线程 + 一份配置：

```
name / 头像 / 头衔 / 描述
soul              人设与系统提示 ← 角色就靠这个字段锁住，每 bot 一份
modelSelection    哪个引擎、哪个模型，对话中途可换
skills            技能库
computer          本机桌面 / 云电脑 / 本地 VM（可选）
apps              Gmail、GitHub、Notion 等授权（可选）
```

命令行无人值守派活（适合挂脚本）：

```bash
./node_modules/.bin/openmausbot run "<bot名>" "<任务>" --wait turn --timeout 2m
# 退出码：0 完成 / 1 失败 / 3 需要你回答 / 4 超时
```

`run` 的语义是「给一个 bot 或一个房间派一个活，等它**及它叫来的每个队友**全部干完」——这就是多 bot 协作的入口。

**模型分工**：参谋长（Chief of Staff）用强推理模型，干活的 bot 用快模型——一个贵脑子带一群便宜手。反过来拿快模型当调度会乱派活，拿强模型干跑腿是白烧钱。

**把已有 agent 的人格 / 记忆 / 技能搬进一个 bot**：见 `references/migrate-agent-into-bot.md`（soul 24,000 字节上限、MEMORY.md 每回合自动注入、技能索引只列 30 条、目录名必须等于 frontmatter name）。

## 第 4 步：接模型

内置 Chat engine（UI 里叫「OpenAI-compatible」）就能接任何兼容 OpenAI 协议的服务：填 base URL + key。**DeepSeek 已实测可用**，配置持久化在本机 `data/config.json` 里，重启不掉。

本机若还装了 `claude` / `codex` / `grok` CLI，会被自动识别为可选引擎；没装就显示 unavailable，不影响主链路。

**改 bot 的引擎/模型有三个硬门槛**（缺一个就是 409）：先带 `threadId`——**它就在 `GET /api/bots` 返回的 bot 对象里，字段名就是 `threadId`（备用 `mainThreadId`）**；`/api/threads`、`/api/bots/<id>/threads` 这类列表路由根本不存在，别去试（多线程的 bot 不带 threadId 就报 `more than one thread`，这句提示会误导人去升级 App，实际上是缺参数）；bot 正在跑要先 `POST /api/bots/<id>/interrupt {"threadId":...}`；桌面版的写操作还只认 App 自己，外部 curl 一律 403 `forbidden: this change must come from the desktop app or a paired device`——用 `openmausbot login` 拿 admin 会话 token（落在 `%APPDATA%/openmausbot/sessions/local`，约 30 天），之后带 `Authorization: Bearer` 才改得动。

**用户说「调成 XX 引擎」时，先把引擎名念回去确认再动手。** 「切回能用的那个」和「调通用户点名要的那个」是两个方向相反的动作，做反了要重来一遍。

## 第 5 步：配声音（TTS）

用户说「让它能说话」时先分三条路，别一上来就装本地模型：

| 路 | 代价 | 什么时候选 |
|---|---|---|
| `system`（系统自带语音） | 零成本、零显存、免安装 | 只想马上听到声音，接受播报感 |
| `deepseek`（厂商 TTS 接口） | 按字符计费（汉字算 2 个字符），固定几个音色 | 已有该厂商 key，要中文自然声 |
| `chatterbox`（自建本地服务） | 占 2–3.5 GB 显存，要装独立环境 | 要克隆音色、要完全免费 |

**默认推厂商接口那条**：不用装任何东西、填 key 就通、中文质量够用。**并且要主动告诉用户它的计费行为**——自动语音和「点播放才合成」是两种配置，后者平时一分钱不花。全套接口字段、Chatterbox 的端口/显存/模型差异、流式 WAV 的读时长坑，见 `references/voice-and-engines.md`。

**验收必须拿到真音频文件**（大小 > 10KB、头两字节 `RIFF`、能读出秒数），只回读配置字段不算配好。

## 第 6 步：引擎选择与省钱

界面里的引擎分两类：**API 密钥类**（openai-compat / 各家官方接口，直接调厂商）和**本机 CLI 类**（hermes / claude / codex，去驱动你本机装的那个命令行）。

- **本机 CLI 类不等于免费**：它背后仍是你自己的 key 和模型，账是同一张，只是多绕一层进程，更容易卡、更容易慢。用户以为「换成本机引擎就省钱」时要当场纠正，别顺着办。
- **省钱先看对话历史，不是人格文件。** 实测系统提示（人格 + 记忆 + 技能索引）只占一轮输入的约两成，剩下全是累积的对话历史；长线程能把单轮输入推到百万 token 级。**处理办法是长话题换新线程、清旧线程，而不是砍 SOUL。**
- **模型名要按实际路由判断，不能按名字猜。** 同一厂商的不同模型名可能都路由到同一个底层模型，但「是否先思考」可能不同，而思考的 token 照样计费。发一次真实请求，看返回的 `model` 和 `usage`（含 reasoning token 数），别凭文档标题下结论。
- **本机 CLI 引擎接不上，先量两边的超时**：客户端的初始化窗口往往是硬编码的二十秒级，而对端冷启动要一两分钟，时间一错就每轮都报 `session/new timed out`，重试再多次也一样。线程栈会比报错先告诉你它卡在哪，根因链和那几个常量的位置见 `references/voice-and-engines.md` 第六节。
- **但改大窗口仍然不返回 = 不是时间问题，别再调常量。** 把初始化窗口和总限时都改大之后，如果 `session/new` 撑到几分钟仍然零输出，那对端卡在别处（常见是原生扩展导入死锁），该去读对端源码里的入口注释和线程栈，而不是继续加秒数。**判据是两头的耗时差一个数量级**：`spawn to initialize` 只要一两秒（进程起得来）而 `session new` 是几百秒，说明根本不是同一个等待。改打包文件的值还会被升级覆盖，属于一次性的临时确认手段，不是解法。

## 集成卡住时的诊断顺序（别自己造复现工具）

第三方集成（引擎接不上、会话建不起来）卡住时按这个顺序，**不要一上来就写客户端复现**：

1. **先搜社区**：GitHub issue 搜症状关键词（`ACP hangs` / `session/new timeout` / Windows）。已知问题照官方 PR 或解法做，比自研绕法快且不背债。
2. **先核对本机版本是否已含修复**：issue 关了不代表你这份是新的；用 search_files 找修好的那个函数名或新文件在不在，一眼就知道。
3. **卡住时抓线程栈**：`faulthandler` 或手动 dump，**每一帧都是一条证据**。从最内层往外读，能直接看出它在等 socket、等锁、还是等另一个线程。有栈就别猜。
4. **每个假设都要能验伪**：说「网络被封」之前先 `curl` 那个域名看真实状态码和耗时；说「超时没生效」之前先读那层代码有没有真把 timeout 传下去。
5. **区分「卡死」和「冷启动慢」**：同样的操作跑第二次并计时。第二次明显快 = 冷启动/缓存没预热，不是 bug；两次一样慢才是真问题，再把耗时按环节拆开。
6. **自己跑这一步，别外包给子代理；非外包不可就盯 live transcript。** 这类诊断只有两三个命令的量，派出去反而更慢：子代理容易自己写一套探测/客户端脚本（`pipe_probe2.py`、`pipe_probe3.py` 这样一路加版本）空转半小时，报告里还说“在查”。派活时必须写死「不许自己写探测或客户端脚本，先查社区 issue 和官方文档」，并且**看它偏离就 stop**，别指望它自己回头。
7. **时间对不上比“卡死”更常见**：客户端肯等的窗口，可能远小于对端冷启动要的时间（硬编码的初始化窗口尤其阴）。从代码里把两边的时间常数都揪出来对比，比看报错猜快得多。本机 CLI 引擎的这条链子和常量位置见 `references/voice-and-engines.md` 第六节。

## 其他候选的装法

**OpenManus**（Python，单脑 agent）：
- Python 3.12（`uv venv --python 3.12` 建独立环境，别污染主环境）
- 单 agent 入口 `main.py`，多 agent 走 `run_flow.py`
- 内置只有两个能编进流程：主力 `Manus` + 可选 `DataAnalysis`（`[runflow] use_data_analysis_agent`）；**多 agent 最少 2 个**，不需要额外 planner（规划器是 Flow 自带的）
- **默认所有 agent 共用一份 `[llm]`**；要每个 agent 不同模型得手配 `[llm.<名字>]` 并在构造时注入，没有现成开关
- agent key 必须**纯小写字母 + 下划线**——路由正则只认 `[A-Z_]+`，写成 `writer-pro` 会静默回退给主力 agent
- agent 之间**不传正文**，只共享计划文本；要串上下文得让下游 agent 去读 workspace 文件

**DeepSeek Harness**（Node，官方 harness）：`npx @deepseek-ai/dsh web`，默认 3080。开发者预览版，官方明说会有破坏性变更。

**WorkBuddy**（腾讯商业产品）：桌面 app，装完要登录账号——**登录步骤交给用户本人**。

## 坑

- **`serve` 报「something already answers on 127.0.0.1:8799」= 服务已经在跑**，不要重启，直接 `pair` 对着这个实例拿码。
- **`pair` 输出末尾的 libuv `Assertion failed` 不影响已打印的配对码**，别当成失败去重试。
- **浏览器引擎默认没装**（`browser engine: unavailable`），bot 要上网时才跑 `openmausbot browser install` 补，几百 MB，别在首次部署就顺手装。
- **默认只监听 loopback**：本机浏览器访问是 owner trust 免登录；要让手机或其他电脑接入，得选一种入口（`--lan` 未加密只能内网、`--tailscale`、`--public-url` 走已有 HTTPS 反代、`--tunnel` 需要先登录账号）。
- **别把三个工作台都装上**：它们抢同一个位置（谁来当 agent 底座），三套技能体系互不通用。先跑通一个再考虑换。
- **数据目录用 `--data-dir` 显式指定**，别依赖默认的 `~/.openmausbot`——默认路径散在用户家目录里，备份和迁移都麻烦。
- **服务必须由主会话自己后台起（`persist_on_release`），不能让子代理起。** 子代理退出时它拉起的后台进程会被一并终止，端口上只剩 `TIME_WAIT`、`netstat` 看不到 LISTENING，用户端表现是「一直连不上」而所有配置看起来都对。判活只看 `GET /api/health` 是否返回 JSON。
- **配对码只给最新那一个，并明说「先清空框里的旧码」。** 用户手上常留着上一个码，两次的码首尾相接成一长串，怎么连都失败；旧码本身也已作废。
- **`pair` 与 `serve` 都要用 `--data-dir` 指向同一个目录**，否则新起的服务读不到已配好的模型和 bot。
- **想立刻验证记忆有没有真进去，别问「你记得吗」**——问「我是谁、我最讨厌什么、你记得哪些项目」，看回答里有没有只有记忆文件里才有的细节。
- **删不掉目录 = 有进程攥着里面的文件**。先 `netstat` 找 8799 / 8800 的 LISTENING、杀命令行含 `OpenMausBot` 或 `dist-server` 的 node（**别的 node 进程一律不碰**），再用 handle 级扫描定位占用者（有时占着的是自己这边的 shell 或代码执行内核的工作目录）。删前先把 `data/` 整份备份出去。
- **桌面版安装包可以静默装**：NSIS 的 `/S` 参数，装到 `%LOCALAPPDATA%\Programs\OpenMausBot`，不需要管理员。`curl` 下载不会触发 SmartScreen（只有双击运行时才弹）；静默安装通常也不弹。
- **GitHub 直连不通时走 `ghfast.top` 的 archive 通道**：`https://ghfast.top/https://github.com/<owner>/<repo>/archive/refs/heads/main.tar.gz`，解包即得整个仓库；同一代理下 raw 和 api 通道仍然不通。下二进制资产用 `releases/latest/download/<文件名>` 前面同样拼这个前缀，下完校验大小 + 头两字节是否为 `MZ`（否则拿到的是错误页，不是安装包）。
- **bot 会替自己的环境编理由**：它读不到某个盘，就说「那个库在另一台机器上」。这类「解释性的事实」不要采信——正确表现是「我看不到」，不是给你一个故事。
- **bot 自己给的技术建议要复核再用。** 它记得用户的偏好、也能聊得像模像样，但它看不到上游账单、看不到自己引擎背后的实现，所以「换成 X 更省钱」这类判断经常是错的，而且说得斩钉截铁。把它的话当线索，不当结论。
- **它在后台跑命令会在 Windows 上弹控制台窗口**，攒多了会挡住用户打字。排查时先看任务数和控制台窗口数（`conhost` 个数），确认是不是卡在重试循环里。
- **`custom_providers` 里不可达的端点会拖慢每次启动和建会话**：ACP 建会话时要挨个探测每个 provider 的 `/models`，连不上的会一路等超时（实测一个境外中转站卡 8 秒，全局模型目录探测再耗 15 秒）。给这些 provider 加 `discover_models: false`（官方配置项，字符串 `"false"/"no"/"0"` 也认），声明的 `models:` 列表照用，探测整段跳过。改完先回读确认 YAML 能解析、主模型的 provider 没被带坏，再验一次会话速度。

## 验收

部署完**必须真跑一轮对话**并把模型的原话贴回来，不能只确认端口通了、进程活着。判据：`openmausbot run` 退出码 `0`，且输出里出现 bot 的实际回答（不是 `started` / `running` 这类事件行）。

**走 HTTP API 验证时，消息条数变多不等于拿到回复。** bot 那条新消息可能是空的，也可能是回合摘要（`[digest] · turn failed: … `）。必须读出正文、确认 role 是 bot/assistant、文本非空且不是 `[digest]` 开头，才算真回复——否则会把一条错误通知当成“通了”报给用户。
