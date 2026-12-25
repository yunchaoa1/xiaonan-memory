---
name: wecom-cli
description: 企业微信+个人微信通道：企微授权发消息待办，微信找不到窗口/扫码重配。说企微、微信时用。
version: 1.0.0
author: 小南
license: internal
metadata:
  hermes:
    tags: [企业微信, wecom, cli, 消息, 待办, 日程, 信息同步, 微信, weixin, iLink]
    related_skills: [windows-system-maintenance]
---

# 企业微信 wecom-cli（官方开放平台 CLI）

## When to Use（何时加载）

凡哥说「企业微信 / 企微 / wecom / 信息同步 / 用企业微信通知我」；要读或写他的企业微信（待办、日程、文档、会议、邮件、消息）时。

## ⚠️ 先分清：个人微信 ≠ 企业微信

凡哥纠正过：「**我说的不是企业微信，我说的是我的个人微信**」。

| 凡哥说的 | 指的是 | 走哪 |
|---|---|---|
| 「微信」「我的微信」「微信里找不到你了」「给我微信发句话」 | **个人微信** — Hermes 自带 `weixin` 平台插件（腾讯 iLink Bot，账号形如 `<hash>@im.bot`，**每次重扫会换**） | **不是本技能** → `references/personal-weixin-channel.md`（含扫码重配流程 + 脚本 `scripts/weixin_qr_relogin.py`、`scripts/weixin_restart_and_send.py`） |
| 「企业微信 / 企微 / wecom / 用企业微信通知我 / 信息同步」 | 企业微信 — 机器人「谢泽凡的机器人」 | 本技能（wecom-cli） |

判据：**他说「微信」而没带「企业」二字 → 默认个人微信**。不确定先问一句「个人微信还是企业微信？」，别直接拿 wecom-cli 发 —— 发错平台他会当场纠正。

## 现状一句话

已装好并扫码授权，机器人「谢泽凡的机器人」。**小南 → 凡哥能发**（aibot send，success 已验证）；**凡哥 → 小南还没通**（CLI 没有收消息接口）。

## 安装（D 盘本地装，别用 npm -g）

```bash
mkdir -p /d/Hermes/node-tools/wecom && cd /d/Hermes/node-tools/wecom
npm install @wecom/cli
./node_modules/.bin/wecom-cli --help
```

- ❌ 别 `npm install -g`：本机 npm prefix 在 C 盘（OpenClaw portable node），全局装会落 C 盘。本地装到 `D:\Hermes\node-tools\wecom` 最干净。
- Node >= 18（本机 v24）。npm cache 已在 D 盘。
- cli 不在 PATH → 永远用全路径 `D:/Hermes/node-tools/wecom/node_modules/.bin/wecom-cli`。

## 授权（扫码，一次）

1. `wecom-cli auth show` → `Status: unauthorized`
2. 用 `terminal(background=true)` 跑：
   `wecom-cli auth init --noninteractive --output-qrcode D:/Hermes/node-tools/wecom/wecom_qr.png`
   → 输出「二维码已保存到…」「等待扫码中…」；把 png 用 MEDIA 发给凡哥（他手机企业微信扫一扫）。
3. ⚠️ `--output-qrcode` 的路径**只能放它允许的范围**：它自己的目录（`D:\Hermes\node-tools\wecom`）或 `C:\Users\bobby\AppData\Local\Temp`。放别处 → `PermissionError 893006 目标路径超出可访问范围`。
4. 扫完进程打印「✔ 扫码成功！Bot ID 和 Secret 已自动获取。— 初始化完成 ✅」并退出；再 `auth show` 应显示 `authorized` + Bot ID。

## 能力与限制（实测）

✅ 能用（授权后默认就通）：
- `todo list`（只返回「机器人为创建人、对话人为参与人」的待办 → 没人给机器人派过活就是 0 条，正常）
- `calendar schedules list --begin-time "..." --end-time "..."`（日程）
- `message aibot send`（**已验证 success:true**，机器人身份发）
- `message aibot sessions list`（机器人最近会话，最多 20；发消息不产生会话条目，仍可能是 0）

⚠️ 其余域要**逐项授权**（实测 851008，和 850002 同一类）：
- `doc search` / `meeting list` / `mail search` / `disk files list` → `errcode 851008 partial no authorization`（「当前机器人未被授权「搜索与获取文档内容」能力」等）
- 要凡哥本人去 **企业微信 → 工作台 → 智能机器人 → 谢泽凡的机器人 → 授权**，把 通讯录、文档、会议、邮件、微盘 都勾上（help_message 的授权链接按类分 type：1 文档 / 3 会议 / 4 通讯录 / 7 邮件 / 8 微盘）
- 授权完照这串重测：`doc search --keywords 周报`、`meeting list --begin-time ... --end-time ...`、`mail search --limit 5`、`disk files list`；通一个是一个
- `wecom-cli <域> --schema` 是本地 schema，不用权限也能看 → 别把「能看到菜单」当「能用」，要真跑一条才算

❌ 被企业微信限制（不是没设置，别来回折腾）：
- `chat groups list` / `chat messages list` / `message send` → `errcode 853006 this tool is not available for your corporation`
  → 官方「会话消息 / 聊天历史」只对 **≤10 人的小企业**开放，大企业一律被拒（官方仓库 issue 里多人复现）。**读不到凡哥的聊天记录。**
- `contact users search` → `errcode 850002 no authorization`
  → 机器人未被授权「通讯录」：要凡哥本人到 **企业微信 → 工作台 → 智能机器人 → 找这个机器人 → 授权「通讯录」**（输出里的 help_message 带授权链接）。

⚠️ CLI **没有「收消息」接口**（没有 listen / 长连接）：别人发给机器人的消息，CLI 读不到。
要「凡哥 → 小南」得走 API 模式的 WebSocket 长连接（aibot_msg_callback），不是这个 CLI 的功能。

## 常用命令

```bash
W="D:/Hermes/node-tools/wecom/node_modules/.bin/wecom-cli"
"$W" auth show
"$W" todo list
"$W" calendar schedules list --begin-time "2026-12-15 00:00:00" --end-time "2026-12-22 00:00:00"
"$W" message aibot send --chat-id "<对方 userid>" --msg-type markdown --markdown '{"content":"...markdown 正文..."}'
"$W" message aibot sessions list
"$W" <域> --schema         # 看这个域有哪些方法
"$W" <域> <方法> --doc     # 看字段定义
"$W" <域> <方法> --help    # 看参数
```

- 单聊 chat-id = 对方 userid（授权人的 userid 在 CLI 返回的 `extra_identity_context`「授权真人用户身份 ID」里）
- 群聊 chat-id = 群会话 ID（拿不到：chat groups list 被 853006 挡着）
- aibot send 的 msg_type 支持 markdown / image / file / voice / video（markdown 正文 ≤20480 字节）
- 给凡哥发消息仍走「发消息铁律」：先给他核稿。

## 坑

- 输出里带一大段 `extra_identity_context`（机器人身份 + 授权人身份）→ **别原样转给凡哥**。
- 读消息必带 `--begin-time/--end-time`（只支持最近 7 天），格式 `YYYY-MM-DD HH:MM:SS`。
- 报错误码时照实说清是「官方限制」还是「差授权」，给凡哥的动作要具体（例：去 工作台→智能机器人→授权通讯录）。
- 官方 CLI 包：npm `@wecom/cli`（WeComTeam），主页 open.work.weixin.qq.com。
