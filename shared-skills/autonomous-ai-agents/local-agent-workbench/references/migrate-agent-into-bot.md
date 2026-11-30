# 把已有 agent 搬进一个 bot

适用：用户说「把你的记忆交给它」「让这个 bot 变成你」「新开一个和你一样的 bot」。
三样东西各有各的去处，搬法完全不同，**别当成复制文件**。

## 一、人设（soul）

| 项 | 事实 |
|---|---|
| 真源 | `data/bots.json` 里该 bot 的 `soul` 字段（手改会与下一次保存打架） |
| 镜像 | `data/bots/<botId>/SOUL.md`；手改此文件会被检测为 drift，界面弹「Use the file / Keep the saved version」 |
| 上限 | **24,000 字节**（UTF-8 字节，不是字符）；超了 PATCH 返回 400 |
| 写入口 | 界面 Bot 设置 → Soul（右下有字节计数）；或 `PATCH /api/bots/<id>` body `{"soul": "..."}` |

**不要**让 bot 用 app 内部设置工具自己改 soul——那条路只允许 4,000 字符，会把长文档截掉。

soul 不是独立的系统提示。最终 system prompt 按顺序拼：persona（自动加）→ 全局规则 → soul（外面再包一层 `--- BEGIN STANDING INSTRUCTIONS (SOUL.md, N bytes) ---`）→ 工具桥 → 回复风格 → parts（memory、用户画像、roster、技能索引）→ 回复规则。包装层替用户声明了优先级：**soul 高于 memory 和导入的技能，低于用户当前请求和安全边界**。

## 二、记忆（MEMORY.md）

它有一套跟手写记忆文件几乎同构的机制，搬过去不丢：

| 层 | 位置 | 何时进提示 |
|---|---|---|
| 索引 | `data/workspaces/<botId>/MEMORY.md` | 每回合自动，只加载前 **200 行 / 24,000 字节**，超了截断并注明 |
| 主题 | `memory/<topic>.md` | 只在提示里列名字，需要时自己读 |
| 流水 | `memory/log/<YYYY-MM-DD>.md` | 不自动进提示 |

- 超出 200 行的最旧条目自动搬到 `memory/archive.md`，`session_search` 仍能搜到——**不会像手写记忆那样塞满就再也进不去**。
- 注入整份：`PUT /api/bots/<id>/memory` body `{"text": "..."}`（整份覆盖）。
- 注入主题：`PUT /api/bots/<id>/memory/file` body `{"path": "memory/x.md", "text": "..."}`。
- 上下文到模型窗口约 80% 自动压成一条摘要留在同一 thread，最近的轮次和 MEMORY.md 不受影响。

**用户画像不是 per-bot**：全局配置里的 `profile.aboutMe`，上限 **4,000 字符**，所有 bot 共享，prompt 里以 `About the user` 注入。

**写入入口（实测）：`PATCH /api/config` body `{"profile": {"aboutMe": "..."}}`。** 文档上写的 `PATCH /api/me` 在自托管（npm CLI 起的服务）下返回 **404**——按文档走会以为是权限问题白查半天。改完回读 `config.json` 的 `profile.aboutMe` 逐字比对确认。

## 三、技能

- 每 bot 私有：`data/workspaces/<botId>/skills/<name>/{SKILL.md, references/, scripts/}`；启用状态在 `data/skill-state/<botId>/skills.json`——**手拷目录不进 manifest 不生效**。
- 格式就是 Anthropic Agent Skills：YAML frontmatter 必须有 `name` 和 `description`（单行、≤1024 字符）；`SKILL.md` ≤256KB。
- **`name` 必须等于目录名**，否则导入直接失败。
- **提示里只列索引**，上限 **30 条 / 4,000 字节**，超出的静默省略（只留一行提示）。技能多就必须挑，一般 15 个够用。

四条导入路，各自丢什么：

| 路 | 带什么 | 丢什么 |
|---|---|---|
| 界面粘 GitHub / skills.sh 链接 | SKILL.md + references + scripts，单次 ≤30 个 | —（最全） |
| 模板文件夹 / package 文件 | soul + seed memory + 技能全套 | 需要新建 bot |
| `team apply team.yaml`（CLI） | 只有 SKILL.md 单文件 | references / scripts / 记忆 |
| bot 自己建技能 | SKILL.md + ≤8 个 references/*.md | scripts |

导入的技能和定时任务**默认是关的**，要逐个打开——不是丢了。

### 不联网装技能的完整路径（实测可用）

把本地技能库灌进去，不需要 GitHub、不需要 bot 有浏览器或磁盘权限：

```
POST /api/bots/<id>/skill-template
body {name, description, source: "local:<任意标识>", text: <SKILL.md 原文>, enabled: false}  → 201
```

服务端自己写 `data/workspaces/<botId>/skills/<name>/SKILL.md` 并登记到 manifest（sha256 = SKILL.md 的哈希）。这条只收单文件，所以紧接着两步：

1. 把源目录的 `references/` 和 `scripts/` 直接拷进已建好的技能目录——manifest 没有 references/scripts 的哈希字段，`skillContentMatches` 只校验 SKILL.md，**加文件不会破坏启用状态**；
2. `PATCH /api/bots/<id>/skills/<name>` body `{"enabled": true}` 开开关——服务端此时才在 `workspaces/<botId>/.claude/skills/` 下建链接，模型侧到这一步才真正看得见。

对比：`POST /api/bots/<id>/skills` 只收 GitHub / skills.sh 源（要联网）；`POST /api/skills-library` 属于未启用的 library 功能（GET 返回 404）；**没有接受多文件目录上传的接口**。所以批量装只能走这条路，或走界面 / 模板包。

**装技能这活不能交给 bot 自己做。** bot 默认没有浏览器引擎（`browser engine: unavailable`）、也没有宿主机磁盘（`D:\`）的读权限，它会如实回你「我上不了网、读不到那个目录，你把具体页面地址给我」。这不是故障，是派错了人：安装动作要么在**界面**里做（是服务器去拉，不经过 bot），要么由**宿主侧**用 `/api/bots/<id>/skills` 接口灌进去。让 bot 自己装，它永远够不着——它连自己所在的机器都看不全。

## 四、搬之前必须修的三类格式问题

先跑一遍体检，这几类会让导入**静默失败或半残**：

1. **目录名 ≠ frontmatter `name`** —— 导入直接失败。分类子目录（`creative/xxx`）要拍平成 `xxx/`。
2. **块状 description**（`description: |` 后跟多行）—— 单行解析器会把 `|` 当字面量，索引里这条等于没描述。
3. **四层以上深层目录**、`.archive` / `evals` / `fixtures` —— 不会被扫描，搬不过去。

另外：技能正文里引用的宿主 agent 专属工具名和绝对路径到那边都不通用，脚本路径要单独改。

## 五、搬不过去的

- **对话历史**：包格式没有 history 字段，旧聊天不会进它的 `session_search`。
- **每日日志** `memory/log/`：永远不随包走。
- **per-bot 用户画像**：不存在，只有全局一份。

所以验收标准不是「文件到位了」，而是让它自己答：**问「我是谁、我最讨厌什么、你记得哪些项目」，看回答里有没有只有记忆文件里才有的细节。**

## 六、顺序

先搬 soul + 记忆 + 用户画像（十几分钟，立刻生效，靠三次 API 调用），技能慢慢筛。
反过来先折腾技能会拖很久，而且那三样不到位时 bot 说话完全不像。

## 七、中文文件写入的坑

三份文件基本都是中文。**不要用 shell 双引号直接把中文塞进 curl**，Windows 下会乱码。
用 Python 读文件、`json.dump(..., ensure_ascii=False)` 写临时 JSON，再 `curl --data-binary @文件`；或直接用 Python 的 urllib 发请求。
