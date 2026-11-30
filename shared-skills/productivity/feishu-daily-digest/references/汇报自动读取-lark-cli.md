# 飞书汇报（日报）自动读取 · 已核实路径

目标：不再靠凡哥转发截图，直接从飞书拉「他收到的日报」。

## 一、先分清两件事（最容易走错的地方）

| 想要 | 在哪 | 能读它的接口 |
|---|---|---|
| 团队每天的**日报** | 工作台 → **日报/汇报**应用 | **汇报接口** `report/v1/tasks/query` |
| 群里的讨论、@、卡点 | 飞书群 | 消息接口 / 事件订阅 |

所以「把机器人拉进群、订阅消息」**读不到日报**。凡哥要的是日报，就走汇报接口。

## 二、为什么用 lark-cli

飞书本身不开源，但：① 服务端接口是公开的（开放平台自建应用可调）② **官方 CLI `larksuite/cli` 在 GitHub 开源**（MIT），带 `--as user` 本人身份调用。用它省掉自己写 OAuth 授权的整段活。

安装与自检：
```
npx -y @larksuite/cli@latest install
lark-cli --version
```
装完会把一批 lark-* 技能也装进来；命令在 PATH 里（本机实测 `~/AppData/Local/OpenClaw/deps/portable-node/lark-cli`）。

## 三、绑定：Hermes 环境下不能用 config init

```
lark-cli config init --new
# → {"error":{"type":"config","subtype":"not_configured",
#    "message":"config init is refused inside hermes context
#      (would create a parallel app and shadow the existing hermes binding)"}}
```

原因：Hermes 自己已经有一个飞书应用（凭据在 `D:\Hermes\.env` 的 `FEISHU_APP_ID / FEISHU_APP_SECRET`，就是群里发消息那个机器人）。另建一个会抢绑定。

正路（**带硬要求：必须先问用户确认意图与身份，工具自己也明说 DO NOT bind without user confirmation**）：
```
lark-cli config bind --source hermes --identity user-default
```
- `bot-only`：安全默认，但**不能读个人资源**（汇报、日历、邮件、云盘）→ 读日报做不成。
- `user-default`：允许以凡哥身份操作 → 才是能读汇报的那档；代价是这台机器上的 CLI 能代表他，所以**只在本机用、凭据只存本地**。
- 只是想在同一应用上改身份策略 → 用 `config strict-mode`，不必重绑。

## 四、授权

```
lark-cli auth login
```
凡哥在浏览器里点一次「同意」。这一步只能他做（登录/授权/2FA 归本人）。

前提：该应用在开放平台要有 **「查看汇报任务」`report:task:readonly`** 权限，并**发布版本**才生效（版本没过，接口会报权限错）。加权限、发版本只有租户管理员能操作——凡哥自己就是管理员。

## 五、取数接口（官方文档原文口径）

```
POST https://open.feishu.cn/open-apis/report/v1/tasks/query
```

| 项 | 值 |
|---|---|
| 权限 | 查看汇报任务 `report:task:readonly` |
| 频控 | 10 次/秒 |
| 请求体必填 | `commit_start_time`、`commit_end_time`（秒级时间戳）、`page_token`（**首次必须传空串**）、`page_size`（0–20） |
| 可选 | `rule_id`、`user_id`；查询参数 `user_id_type` |

**最关键的一条（文档原话）**：*「当使用 user access token 访问时，表示获取当前用户发起以及收到的汇报，**且结果不分页**」* —— 用凡哥本人身份调，一次就把「他发起的＋他收到的」汇报全拿到，不用翻页、不用他再转。

CLI 写法：
```
lark-cli api POST /open-apis/report/v1/tasks/query --as user \
  --data '{"commit_start_time":<昨 00:00>,"commit_end_time":<今 00:00>,"page_token":"","page_size":20}'
```

## 六、落地顺序（谁做什么）

1. 小南：装 CLI（已完成，可复现）。
2. 凡哥：回一句「用现有应用，选 user-default」→ 小南执行 bind。
3. 凡哥：开放平台给该应用加「查看汇报任务」权限 → 发布版本（只有他能做）。
4. 凡哥：浏览器点一次授权；小南跑 `auth status` 确认。
5. 小南：写拉取脚本 → 落本地文件 → 小南读文件入库台账。

**触发方式已定（2026-11-30 凡哥否掉两版自动方案）：不要挂定时、不要“会话开始时跑”。** 他要的是他开口才拉（说「查日报」「上班了」「看日报」）。任何“每天一次”的自动方案都得先解决“怎么分辨今天第一次”这个根本拿不到的信号——他的窗口可能连开半个月不换。

## 七、必须提前说清的四个坑

1. **user token 两小时过期**，靠 refresh 续；脚本要处理刷新失败（失败就报，别拿旧数据冒充今天）。**365 天后要本人重新授权一次。**
2. **附件图片下不来**，接口只给文字；日报靠截图交的那部分仍缺。
3. **看不到 ≠ 没交**：汇报可见范围由规则决定，接口拿不到就要写「未读到」，不能判成「没交」。
4. **企业安全策略可能限制权限**，管理员没开就调不通——报错时先查权限与版本，别先怀疑代码。

## 八、已落地的脚本与口径

脚本：`D:\Hermes\scripts\feishu_daily_pull.py`，合并库 `D:\Hermes\cache\feishu_daily\items.json`（按 `task_id` 去重），状态 `state.json`。

```
python feishu_daily_pull.py --auto          # 拉 + 报（凡哥开口时跑这个）
python feishu_daily_pull.py --check          # 只查今天报过没（毫秒级、不联网）
python feishu_daily_pull.py --since 2026-11-23   # 补历史区间
```

三条设计口径（改脚本时别破）：
1. **幂等**：`state.last_digest_date` ＝ 今天且无新增 → 只输出一行「今日已拉过，无新增」，不重复念名单；有新交的只报新增明细。
2. **跨夜归属**：提交时间 < 09:00 的算前一天（对齐考核口径：18:00—次日 9:00 算及时），否则会把人早上补交的算到当天。
3. **拉取窗口回退一天**：`start = last_pull_ts - 86400`，接住跨夜补交；不这样会漏掉凌晨交的。

## 九、读飞书私聊 / 搜消息（实测口径）

要“看看凡哥刚给某人发了什么”，用私聊列表，不要用全局搜索：

```
lark-cli im +chat-messages-list --as user --user-id ou_xxx \
  --order desc --page-size 30 --format json 2>/dev/null > out.json
```

- **`--start/--end`（带 +08:00 的 ISO）实测返回 0 条**：同一会话不加时间参数能拿到全部数据。用 `--order desc` + `--page-size` 拉一段，再在 Python 里按 `create_time` 本地过滤。
- **`+messages-search` 当天的消息搜不到**（索引有延迟）→ 查“今天刚发的”不要指望搜索。
- **输出要 `2>/dev/null`**：CLI 的告警/进度写在 stderr，重定向进同一个文件会让 `json.load` 直接炸（Expecting value: line 1 column 1）。
- **open_id 按应用隔离**：汇报接口返回的 `from_user_id` 能在同一应用的 IM 接口直接用；换了应用就得重新解析（`+contacts` 或按姓名搜）。
- 读出来的内容只入台账摘要，**不要把整段私聊原文落 git**。

## 十、自检清单

- [ ] `lark-cli --version` 有输出
- [ ] `lark-cli auth status` 显示已绑定 + 已授权（`--as user` 可用）
- [ ] 拿一天的数据跑通，条数与该天实际提交人数对得上
- [ ] 落盘文件在小南能读的目录，**不进 git**（含人员汇报正文）
