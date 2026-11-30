# 语音播报与引擎选择的接口细节

配声音、换引擎、判断模型实际路由时看这份。结论都是照源码和真实调用核过的。

## 一、OpenMausBot 的 TTS 配置形状

`config.tts` 是这么一组字段：

```
provider    elevenlabs | fish | system | chatterbox | xai | gemini | openai | deepseek
voice       音色 id，各 provider 白名单不同
baseUrl     只有 chatterbox 用，必须是 http(s) 开头
model       只有 chatterbox 用，默认 chatterbox-turbo
key         部分 provider 的独立 key
fishKey / geminiKey
everyReply  true = 每条回复都自动附语音；false = 点播放才合成
```

**各家「算配好」的判据不一样**，光填了 provider 不算：

| provider | 要满足才算 ready |
|---|---|
| `system` | 系统里有可用语音即可 |
| `chatterbox` | `tts.baseUrl` 非空 **且** `tts.voice` 有值 |
| `deepseek` | `config.deepseek.key` 存在 **且** `tts.voice` 在白名单内 |
| `openai` / `xai` / `gemini` / `fish` | 各自 key 存在且 voice 有值 |
| `elevenlabs` | 有 key 即默认路径 |

注意：**deepseek 语音用的是 `config.deepseek.key`，不是 `tts.key`**——把 key 填到 `tts.key` 里会一直显示未配置。

## 二、deepseek 语音接口

```
POST https://api.deepseek.com/v1/tools/tts
Authorization: Bearer <key>
{ "text": "...", "voice_id": "stella", "format": "wav" }
```

- 音色只有两个：`stella`（女声，默认）、`tide`（男声）
- `format`：`wav`（默认）或 `pcm`（24 kHz / 16 bit / 单声道）
- 语种自动识别，没有语种参数（中粤英日韩等十余种）
- **不能调语速**，觉得快只能换方案
- 计费按「计费字符」：汉字算 2 个字符，其他算 1 个；单次上限 10,000 计费字符
- 还有配套的 `POST /v1/tools/asr`（录音转文字，multipart `file`，最长 120 秒、8 MiB）
- 服务地址可用环境变量 `OMB_DEEPSEEK_SPEECH_API` 覆盖，默认 `https://api.deepseek.com/v1`

### 读时长会踩的坑

**官方返回的是流式 WAV，头里的 data 块长度写的是 `0xFFFFFFFF`（流式占位）。** 用 Python 的 `wave` 模块读，会算出几万秒这种荒谬值。要拿真实时长，从 data 块实际字节数反算，或者直接交给 `ffprobe`。

### 计费行为要先跟用户说清

`everyReply` 关着时，**聊天完全不合成、不花钱**；只有点那条回复的播放键才合成一次。开着就是每条都合成。报价时按「1000 汉字 ≈ 多少元」讲，用户才听得懂。

## 三、自建 Chatterbox 服务

两条路，选错就得反复改端口：

| 项目 | 能力 | 默认端口 |
|---|---|---|
| `devnen/Chatterbox-TTS-Server` | Web UI、Original + Multilingual（23 语言）+ Turbo（350M）三款模型、声音克隆、长文分块、`/api/unload` 不重启就吐显存 | **8004** |
| `travisvn/chatterbox-tts-api` | 轻量，只有 Original，够用但功能少 | **4123** |

**MausBot 要的接口就是 OpenAI 兼容那两个**：`GET /v1/audio/voices`（列声音）、`POST /v1/audio/speech`（合成，字段 `input` / `voice` / `response_format` / `speed` / `seed`）。两家都提供，接得上。

`baseUrl` 结尾带不带 `/v1` 都行——代码会自动补，已经以 `/v1` 结尾就不重复拼。

**显存**：Turbo 约 2.3 GB，Multilingual 约 3.5 GB，完整管线 8.5 GB+。要和 ComfyUI 之类吃显存的活共存，跑片前先调 `/api/unload`，别硬挤。

**要中文就必须选 Multilingual**，Turbo 和 Original 是英文为主。

**最常见的接不上就是端口错**：设置里填 4123、服务却起在 8004（或反过来）。先 `curl` 一下 `<baseUrl>/v1/audio/voices`，返回声音列表再接。

## 四、验收靠真音频，不靠配置回读

配完至少验三层：

1. **直调厂商接口**出一段音频：文件 > 10 KB、头两字节 `RIFF`、能读出正当秒数。
2. **App 自己那条合成链路**：`POST /api/tts/speak`，同样验 RIFF 和大小。
3. **端到端**：给 bot 发一句话，看它回的附件里有没有 `kind: "audio"` 的文件，落在 `<数据目录>/attachments/*.wav`。

`everyReply` 为 false 时端到端不会自动出音频——这是正常行为，不是没配好；要验自动留言才临时开 true，验完关回去。

## 五、判断模型实际跑的是谁

同一个厂商的多个模型名经常路由到同一个底层模型，但「要不要先思考」可能不一样，而思考的 token 照样计费。别按名字猜，发一次真实请求读返回：

```bash
curl -s https://<厂商>/v1/chat/completions \
  -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"model":"<模型名>","messages":[{"role":"user","content":"说一个字"}],"max_tokens":8}'
```

看两个字段：

- `model` —— 实际提供服务的底层模型是谁
- `usage.completion_tokens_details.reasoning_tokens` —— 这一轮「思考」烧了多少 token（没有这个字段就是没思考）

同一句话分别用候选的几个模型名各打一次，对比 `prompt_tokens` 和 `reasoning_tokens`，差多少一目了然。这比翻文档标题可靠。

## 六、本机 CLI 引擎（ACP）在 Windows 上的失败链

把引擎切到本机 CLI 类（hermes / claude / codex）后，表现是每轮都报
`session/new timed out · no tool activity observed in this turn`，或者界面一直挂着
「hasn't heard back from …」，怎么重试都一样。

### 报错是谁生成的

那句 `[digest] · turn failed: … · no tool activity observed` 是 MausBot 自己的回合摘要（`renderDigest`）：
`turn failed` 后面那截才是真错误，`no tool activity` 只表示这一轮没看到任何工具调用。
**别把这两截混成一个原因**，真正要查的是前半句。

### 根因链（按线程栈读出来的）

```
ACP 建会话
  └ gateway_session_meta.py  model_state        ← 要生成「有哪些模型」的清单
      └ acp_adapter/model_catalog.py          ← 逐供应商取目录
          └ hermes_cli/models.py  probe_api_models  ← 真发 HTTP 请求
              └ 卡在建连接 / TLS 握手（国内网络下慢）
```

**致命的是时间对不上，不是网络断：**

```
MausBot 的初始化窗口  INITIALIZE_WINDOW_MS = 2e4  = 20 秒（硬编码）
MausBot 的总限时      INITIALIZE_CAP_MS    = 6e4  = 60 秒（硬编码）
本机 CLI 冷启动准备   ≈ 100 秒（拉模型目录 + 加载技能 + 建缓存）
```

于是每次都卡在二十来秒被判死，重试多少次都过不去。
`NEW_SESSION_TIMEOUT` 是 300 秒，别被它误导——真正生效的是更早那道初始化窗口。

### 改法（改第三方打包文件，升级会覆盖）

常量在安装目录的这三个文件里，各一处：

```
<安装目录>/resources/server/index.js          ← 真正跑的主服务
<安装目录>/resources/server/openmausbot.js
<安装目录>/resources/server/pair-cli.js
```

把 `INITIALIZE_WINDOW_MS=2e4` 和 `INITIALIZE_CAP_MS=6e4` 一起调大（只调窗口会被总限时卡住），
改前把原文件备份到独立目录，改完**必须重启 App 才生效**（运行中的进程已经加载过了）。

**边界要如实交代**：这条是根因定位 + 改动位置，"调大之后引擎是否真能通"还没实测过；
跟用户讲时不要包装成已验证的解法。另外这类修补在 App 升级后会被覆盖，要留一份原值记录。

### 先排除的邻居

社区里 `[Bug]: Windows ACP adapter hangs when executing terminal tool` 说的是另一件事：
Git-Bash 启动探测在超时后做无界 `communicate()`，管道排不干净导致挂死，官方已修（改成
`stdin=DEVNULL` + 有界 drain + 进程树 kill）。**先在本地核对那个修好的写法在不在**
（例如 `_bash_starts` 是否已用 `DEVNULL` + 短超时 + `CREATE_NO_WINDOW`），在的话就不是它，
别照着那个 issue 改。
