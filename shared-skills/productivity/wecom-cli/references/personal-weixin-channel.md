# 个人微信渠道（Hermes `weixin` 平台插件 / iLink Bot）

凡哥说「微信」「我的微信」「给我微信发句话」指的是这个，**不是企业微信**（企业微信用 wecom-cli）。

## 事实底账

- 平台名 `weixin`，Hermes 官方插件 `D:\Hermes\plugins\weixin`（腾讯 iLink Bot API，域名 `ilinkai.weixin.qq.com`）。
- 配置：`D:\Hermes\config.yaml` → `platforms.weixin.enabled: true`，`plugins.enabled` 里有 `weixin`；`D:\Hermes\.env` 有 `WEIXIN_ACCOUNT_ID`（形如 `<hash>@im.bot`，**每次扫码重配都会换一个新的**）、`WEIXIN_TOKEN`、`WEIXIN_DM_POLICY=allowlist`、`WEIXIN_ALLOWED_USERS=<chat_id>@im.wechat`。
- 账号/状态文件：`D:\Hermes\weixin\accounts\<account>@im.bot.json`、`.context-tokens.json`、`.sync.json`。
- 渠道清单：`D:\Hermes\channel_directory.json` → `platforms.weixin[]`（dm，`id` 形如 `o9cq...@im.wechat`）。
- 会话历史：`D:\Hermes\state.db` 的 `sessions`（`source='weixin'`，字段 `chat_id` / `session_key`=`agent:main:weixin:dm:<chat_id>` / `message_count` / `last_activity_at`）与 `messages`。`D:\Hermes\sessions\sessions.json` 只是 legacy mirror。
- 日志：`D:\Hermes\logs\gateway.log`（`inbound message: platform=weixin`、`response ready: platform=weixin`、`[Weixin] Send failed`）、`D:\Hermes\logs\agent.log`（adapter 细节：`session expired ... retrying without context_token`）。

## 发一条消息

```bash
cd /d/Hermes/hermes-agent
python hermes_cli/main.py send --list weixin                       # 看可用目标
python hermes_cli/main.py send --json --to "weixin:<chat_id>" "文字"
```

- 别拿 wecom-cli 去发个人微信。
- 个人微信的 chat_id 就是 `channel_directory.json` 里那个 `...@im.wechat`。

## 报错 `iLink sendmessage session not ready: ret=-2 errmsg=prepare failed — the user must send the bot a message first (or re-pair)` 意味着什么

1. iLink 要求每条回复回显该 peer 最新的 `context_token`（收到 inbound 时 adapter 会存进 `.context-tokens.json`）。
2. token 过期时 send 返回 `-2 prepare failed`；adapter 会自动**去掉 context_token 再试一次**，仍失败才报上面这句 —— 所以「再重发一遍」没用（已重试 + 纯文本兜底都试过）。
3. 现象特征：**单向** —— 凡哥发进来的消息能收到（inbound 正常，agent 照样生成回复），**但回复发不出去**。
4. 常见触发：这个对话**长时间没互动**（十几天）后的第一次。看 `.context-tokens.json` 的 mtime 停在最后一次成功互动那天能佐证。
5. iLink 原话给的出路两条：让用户**再给 bot 发一条消息**，或**重新配对**（扫码）。**「再发一条」实测没用**（凡哥发来消息后紧接着的回复仍失败）；**重新扫码重配**是 iLink 给的唯一出路 → 见下面「扫码重配」一节。
6. 诊断别只看 `hermes send` 的报错：去 `gateway.log` / `agent.log` 确认 gateway 自己也尝试发过、同样失败（= 通道回不去，不是命令写错）。

## 扫码重配（凡哥说「微信里找不到和你的对话窗口」/ send 报 session not ready → 直接走这步）

**凡哥令：再次找不到窗口，就重复这套操作，不用再问一遍。**

脚本：`scripts/weixin_qr_relogin.py`（本技能内；运行用 `D:/Hermes/scripts/weixin_qr_relogin.py` 同内容）。它 `sys.path.insert(0, r"D:/Hermes/plugins")` 后 `from weixin import adapter`，跑 `adapter.qr_login("D:/Hermes", timeout_seconds=600)`。别跑 `hermes gateway setup`（纯交互向导要逐题答），直接跑脚本。

1. 后台跑：`cd /d/Hermes && python D:/Hermes/scripts/weixin_qr_relogin.py`（terminal background=true, notify=true）。
2. 读输出（`process_manage log` offset=1）：第 2 行是 URL `https://liteapp.weixin.qq.com/q/7GiQu1?qrcode=<hash>&bot_type=3` → 用 `qrcode` 库生成 PNG 存 `D:/Hermes/cache/scratch/weixin_qr_<n>.png` → `MEDIA:` 发给凡哥，配一句「用微信扫这个码，手机上点确认 —— 码几分钟就过期，过期说一声重出」。
3. ⚠️ 码过期会自动刷新（最多 3 次，共约 10 分钟）——**每次刷新 URL 变，发出去那张 PNG 立刻作废**；看到输出出现「二维码已过期，正在刷新」就重读 URL、重出 PNG 再发。三次都过期 → 进程打印 `LOGIN_FAILED`，重跑脚本出全新码。**凡哥没扫成（有事情耽搁）是常态，别催，直接重出。** 凡哥说「显示已过期」→ 别从旧日志里翻旧 URL（已作废）：kill 掉旧进程、重跑脚本拿全新码（重新计 10 分钟）→ 立刻出 PNG 发出去。
4. 扫码确认后（代码事实）：`qr_login` 自己 `save_weixin_account`（写 `D:/Hermes/weixin/accounts/<account_id>.json`），脚本把 creds 存 `D:/Hermes/cache/scratch/weixin_relogin_creds.json`（account_id/token/base_url/user_id）并打印 `LOGIN_OK ...` / `STASH=...`（**token 不许贴给凡哥**）。
5. 扫码确认后的收尾（已实测：扫码成功 → 进程打印 `LOGIN_OK account_id=... user_id=...` + `STASH=...`；`.env` 三键改完；**adapter 在启动时把 token 读进内存 → 必须重启 gateway 才生效**）：
   - 把 creds 的 account_id / token / base_url 写回 `D:/Hermes/.env` 的 `WEIXIN_ACCOUNT_ID` / `WEIXIN_TOKEN` / `WEIXIN_BASE_URL`（`WEIXIN_DM_POLICY=allowlist`、`WEIXIN_ALLOWED_USERS` 不动）。核对时只打印长度，别打印值。
   - ⚠️ 在聊天轮次里直接跑 `hermes gateway restart` 会被拒：`Refusing to restart the gateway: 1 live session(s) would be interrupted` —— 当前这个对话轮自己就是那条 live session；**别顺手加 `--yes`**（会打断本轮回复）。
   - 改用**脱离进程树**的脚本：`scripts/weixin_restart_and_send.py weixin:<chat_id> "要发的话"`，用 `subprocess.Popen(..., creationflags=0x00000008|0x00000200)`（DETACHED_PROCESS|CREATE_NEW_PROCESS_GROUP，stdin/stdout/stderr 都 DEVNULL）起。它先 sleep 20s（等本轮回复发完）→ `gateway restart --yes` → 等 4s → `gateway status` → `send --json --to weixin:<chat_id> ...`，全程写 `D:/Hermes/cache/scratch/weixin_restart_and_send.log`。
   - 这条 detach 路径的最后一公里（重启后 send 是否 success）**以 log 为准**：下一轮先读 log，看到 send 成功才跟凡哥说「发出去了」；没看到就如实说还没确认。

## 凡哥说「微信里找不到和你的对话窗口」

- ⚠️ **别拿 `gateway.log` 的 `inbound message: platform=weixin` 当「他微信里找得到窗口」的证据** —— 他可能在 **Hermes 桌面那个「微信」专用对话** 里发的（session 的 platform 照样是 weixin），微信 App 那头仍然找不到窗口；他说找不到就直接走扫码重配，别再说「窗口是通的」。
- 窗口是 iLink bot 身份（`...@im.bot`），不是普通好友；历史会话在 `state.db` 查：`select id, chat_id, message_count, last_activity_at from sessions where source='weixin'`。
- 会话标题（`title`）和最后一条消息时间可以直接报给他当「窗口还在」的证据。