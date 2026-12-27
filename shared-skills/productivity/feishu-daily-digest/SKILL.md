---
name: feishu-daily-digest
description: 凡哥说「上班了」/「拉飞书消息」/「同步信息」时用。接口读全部群与私聊＋日报（＋微信两块），出汇总。
version: 1.0.0
author: 小南
license: MIT
metadata:
  hermes:
    tags: [feishu, daily, team-ops, evidence]
    related_skills: [team-management-ops, fange-execution-team]
---

# 飞书每日群与日报汇总（口令：上班了）

## 触发

凡哥说 **「上班了」「拉飞书新消息」「拉去飞书最新内容」「我要和你信息同步」「同步信息」** → 立刻跑本流程。别人说这句不触发。

**「同步信息」＝飞书 ＋ 微信一起拉**（2026-12-23 定）：飞书走本流程；微信能读的只有两块——① Hermes 微信渠道（`state.db` 里 `sessions.source='weixin'` 的对话，看他微信发我的）；② 企微/微信收下来的文件（`xwechat_files/…/msg/file/YYYY-MM`、`WXWork/…/Cache/File/YYYY-MM`，按 mtime 列当天新文件）。**个人微信里别人的聊天读不到**（微信不开放，只在企业微信开了会话存档才有；见 wecom-cli 技能）——汇报时明说「个人微信聊天读不到，只读了你发我的和企业微信来的文件」，别含糊说「都拉了」。
他上班时间不固定，**所以不用 cron 定时**，纯口令触发。

**微信那两块怎么拉（实测命令）**：
```bash
# ① Hermes 微信渠道（看他微信发我的）
python - <<'EOF'
import sqlite3, datetime
c = sqlite3.connect(r"D:\Hermes\state.db")
for r in c.execute("select id,last_activity_at from sessions where source='weixin' order by last_activity_at desc limit 3"):
    print(r[0], datetime.datetime.fromtimestamp(r[1]))
EOF
# ② 微信/企微收下来的文件（按 mtime 列当天的）
ls -lt "/d/Documents/WXWork/*/Cache/File/$(date +%Y-%m)" | head -20
find /d/Documents/xwechat_files -newermt "<上次汇报时间>" -type f -size +20k | grep -vi db_storage
```
- 微信渠道会话常叫「友好问候」，**看 `last_activity_at` 定有没有新的**；没有就直说没有。
- 微信/企微文件只报文件名和类型；里面的账号/密码/发票正文不复述。

## ★ 汇报只盯两件事（2026-12-25 凡哥定，最高优先）

凡哥原话：「你只要盯紧飞书的技术部群里派的活还有交付这一块，其他的都是放在待办事情里，我一件一件去处理。你现在信息感觉很乱。」→ 每次同步只报三块，按下面的样子写，用大白话、1、2、3 编号，不许夹英文／表名／字段名：

1. **派活**：技术部群里新派的活（谁派给谁、干什么、哪天交）——一条一句。
2. **交付**：谁交了、谁验收了、禅道上哪些标了完成；**到日子没交的只点人名和事**。
3. **日报质量**（2026-12-25 改口径）：**先把每个人的日报原文原样贴出来**（卡片里「按问题→措施→效果」那一栏的文字，不改字、不删句、不缩成一句话），然后在原文下面写两行：
   - **解析**：这人交的事能不能对得上他手上的派活；有数字/结果吗；卡点和下一步写了吗；有没有把没做完的写成做完了。
   - **建议怎么改**：指名到人、给一句他能直接改的写法（例：「唐光辉：#34 一键发布已交，日报里写清哪个平台发成了、发了几条、什么时间」）。
   不写建议＝没看完。只有「交了」两个字一律算不合格。

**追溯责任（秦朝砖刻名，2026-12-25 凡哥定）：** 任何一件活都要能查到「谁负责、谁验收、哪天承诺交、哪条消息说的、禅道几号」，用 `python D:\Hermes\scripts\who.py 关键词`（或 `--person 李林`）查。凡哥问「这个谁干的」「谁负责的」→ 先跑 who.py 拿字段再答，禁凭印象；夸功/追责都按台账里的人说，不模糊到「他们」。

**其他东西一律不往汇报里念**（逾期未验清单、考核核对条数、对不上明细、旧账、提醒类），改成追加到 `集团/凡哥例行与待办.json` 的「待办」里，等凡哥一件件处理。

## ★ 全会话同步（默认走接口，不靠截图）

凡哥要求过：**「飞书里我能看到的消息，你都要看」**。落地不靠他手动点窗口截屏，靠 lark-cli **以他本人身份**全量拉。实测他名下 **27 个会话：4 个群 + 23 个私聊**（含员工私聊、外部联系人、假勤/审批/汇报/考勤 agent 等机器人）。

**第一步：拿会话清单**
```bash
export PATH="$PATH:/c/Users/bobby/AppData/Local/OpenClaw/deps/portable-node"
lark-cli im +chat-list --as user --types p2p,group --page-all --format json > /d/Hermes/cache/feishu_daily/chats.json
```
清单字段：`data.chats[]` 的 `chat_id / name / chat_mode(p2p|group) / p2p_target_type(bot|user)`。

**第二步：按会话拉消息（带时间下界、正序、自动翻页）**
```bash
lark-cli im +chat-messages-list --as user --chat-id <chat_id> \
  --start-time "YYYY-MM-DD HH:MM:SS" --order asc --page-all --format json > /d/Hermes/cache/feishu_daily/msg_<chat>.json
```
返回 `data.messages[]`：`message_id / create_time / sender.name / msg_type / content / mentions[] / deleted`。

**调用四要点（踩过）**
1. `lark-cli` 是**无扩展名的 sh 脚本**：必须 bash 跑 + 把 portable-node 加进 PATH；从 Python `subprocess` 直接 exec 会 `WinError 2 系统找不到指定的文件`。
2. 输出**先重定向到文件再解析**，别直接读 stdout（多会话批量时会很长）。
3. 按 `message_id` 去重 + 每会话存「读到哪」的水位线，只拉增量；否则每次全量重拉，越跑越慢。
4. 群消息**接口就够**，不必再让凡哥点开窗口（下方屏幕 capture 只当接口失败时的兜底，不是主路）。

**读得到 / 读不到（报给他时必须说清，别承诺「全部」）**
- 读得到：他在的群与私聊里的文字消息、@ 关系、撤回标记、文件消息与大小。
- 读不到：他不在的群；已撤回的消息（`content` 会显示 `[Invalid text JSON]`：用 `lark-cli im +messages-mget --message-ids <om_…> --as user` 看 `deleted` 字段，`deleted: true` 就是撤回了；别猜原文、别写进汇总）；语音（要先转写）；附件正文（要下载）；别人发的飞书文档链接正文（要单独抓那篇）。
- **图片消息要下载下来认字**：拿 `message_id` 和 `media.image_key` 跑
  `lark-cli im +messages-resources-download --message-id <om_…> --file-key <image_key> --type image --output <name>`（`--type` 必填，不填报 required flag），落成 .jpg 再用 vision 读。领导发来的截图（简历、报价、页面）往往是事情本体，不下载等于没看到。
- **日报不在聊天里** → 走汇报接口（见「自动读取」节），别在群里找。

**第三步：用脚本跑增量，不要每次手搓命令**
```bash
python D:/Hermes/scripts/feishu_sync_all.py              # 增量：水位线 state.json + message_id 去重
python D:/Hermes/scripts/feishu_sync_all.py --days 7     # 回填窗口
python D:/Hermes/scripts/feishu_sync_all.py --digest     # 不联网，只按时间倒序列出"别人发给我的"
```
落盘 `D:/Hermes/cache/feishu_sync/messages.jsonl`，每条带 `direction`（out/in）、`approval`（卡片快照：`已同意（卡片）`／`已拒绝（卡片）`／`待审批（卡片快照）`）、`media`（image_key／file_name／duration）。
**脚本跑完会顺带拉一遍禅道进度**（`D:\Hermes\scripts\zentao_sync.py`，落 `D:\Hermes\cache\zentao\latest.json`，变化追 `changes.jsonl`）——凡哥说「拉飞书最新内容」时要报两块：飞书新增 ＋ 禅道进度（哪个迭代、几项开发/测试完成、谁还差、期限）。脚本输出末尾那段「禅道同步 … 变化 N 条」直接拿来用。禅道 API 偶发 SSLEOF 超时，脚本带重试。
**脚本报「本次新增 0」不等于没新东西**：cron 17:00 也会跑同一个脚本，水位线已经往前走过了——要报「上次汇报之后的新增」，在 messages.jsonl 里按 `create_time` 大于上次汇报时间自己筛一遍（先 `date` 定现在几点），再逐条报。

**报之前必看的两个字段（名字不算数）**
1. **发送人 `sender`**：会话名是「这个框属于谁」，不是「这句话是谁说的」。只把 `direction=in` 的进「别人找你的事」清单——凡哥自己发出去的话被他看到当成了对方汇报，就是错在这里。
2. **状态字段**：审批/申请卡片里的「待你审批」是**当时快照**，不是现状。`messages.jsonl` 里的 `approval` 字段也是解析卡片那一刻写的，之后人批了它不会自己变。要报「还没批」之前必须现查：`lark-cli approval tasks query --params '{"topic":"2"}' --as user`（已办）按发起人+事项找 `instance_code` → `lark-cli approval instances get --params '{"instance_code":"<…>"}' --as user` 看 `data.status`（`APPROVED`＝已过）；查不到就写「当前状态没查到」，别把卡片文字当结论。卡上已有「已同意」字样可直接当已批。

**隐私**：私聊内容只存本机、不往任何群或第三方转；汇总里只报「谁、什么事、要不要他动」。

**「汇报提交统计」卡片常只有 `[Button]`、读不到名单**：别猜谁没交；把窗口内实际拉到的每人日报卡片数出来，5 份到齐＝均交，并说一句「统计卡没明细，按收到的日报数」。

**敏感信息纪律**：群里出现的账号、初始口令、密钥、客户资料，台账只记「谁发了哪一类」，**汇总里不复述原文**；顺带给处置建议（改个人密码、开强密码策略）。

## 一句话需求

凡哥原话：「团队协作和跨部门协作需要每天对群里的信息做汇总」——汇总结果直接当**考核留痕证据**（谁 @ 了多久没回、谁的配合请求超时、跨部门需求响应时效、日报谁没交）。

## 铁律：先定时间，再拉数据

凡哥 2026-12-07 明确要求：**每次先 `date` 确认「今天是几号、周几」，再拉最新最近的窗口**，不许拿昨天的判断当今天用（他会隔天/隔周末才问，凭印象算日期必错）。

```bash
date "+%Y-%m-%d %H:%M %A"          # 第1步：定今天
python D:\Hermes\scripts\feishu_daily_pull.py --auto   # 第2步：拉最近窗口（--auto 自己按 state 算增量）
```

- 凡哥说「昨天」→ 用 `date` 的结果减一天，不要用会话里上次的日期。
- 凡哥说「最新/最近」→ 拉完按 `commit_time` 倒序看，报到手的最后 N 份，不是报「昨天」。
- 凡哥发截图 → 截图里的提交时间就是线索，先按那个时间对齐再拉，别自己猜是哪天。
- 周末（周六日）一般没人交，别当成漏交报警；跨周末的「当日未交」判定要落在**工作日**。

## 执行步骤

1. **先用接口拉全部会话**（见「全会话同步」）——屏幕 capture 只在接口不可用、或要读某张汇报卡片的排版时兜底。
2. **读汇报机器人**（飞书左侧会话「汇报」，带机器人标签）
   - `computer_use(action='capture', app='Feishu.exe', mode='som')`
   - 从 AX 树文本里取：**汇报提交统计**（应交/实交/缺谁）、**每人日报卡片**（今日完成/卡点/解决方法）
2. **读技术部群**（凡哥点开会话后同样 capture 读 AX 树）
3. **读天使控股群**（同上，对象＝帧格视界等合作方）
4. **出汇总**（格式见下），同时把结果落盘
5. **记台账**：日报条数、群留痕事件写进 `集团/台账数据.json`；汇总写 `集团/飞书摘要_YYYY-MM.jsonl`（一行一天，便于月底考核聚合）

## 输出格式（凡哥认这个，2026-12-25 改版）

```
1、派活：昨晚吴伟俊给李林派了两件事（回收新视线账号、建测试账号），昨晚 6 点前做完。
2、交付：李林昨晚发来账号和网址，吴伟俊写了「已完成」。
3、日报（5 人全交）：
　郭东升：好——两条都带数字（6 秒→0.19 秒、132 项测试过），卡点也写了。
　何锦波：好——14 条，每条都写了验证结果。
　李林：看不出这 4 条是哪件派活、词太大（"基线治理""状态机容错"），数字多但读了不知道做完没。
　吴伟俊：像功能清单，没写问题也没写效果；创客学院对上了 #38。
　唐光辉：只写本地生活发布，没提 12-23 就该交的影剧工坊 #34——到期没交、日报也不提。
```

旧的带 条数统计／协作项扣分 的格式留档不用；凡哥要的是"念完能看懂谁在什么进度"。

日报判定跟考核表当前口径走（**12 月起＝单窗口**）：当日 **18:00—次日 9:00** 提交＝及时；**次日 9:00 之后＝视为未交**（20 分制下 −1/次）。
⚠️ 旧的三档（18:00–次日 8:00／8:00–9:00 −2／9:00 后 −4）属 10 月 8 分项版本，**已被覆盖**；写汇总时以 `team-management-ops` §8.14.1 为准，别把 8 点当准点线。

## 🔑 坐标换算（2026-10-30 实测解出，直接用这个公式）

飞书窗口固定在**主屏右半侧**（主屏 0,0 1707×1067，副屏 2560 起；窗口 839,0 → 1708,1019）。
capture 返回的 `bounds` 是**屏幕逻辑坐标**，但 `computer_use(action='click', coordinate=[x,y])` 的入参要先反算：

```
in_x = (目标x - 1267) / 1.043
in_y = (目标y + 11)   / 1.065
```

实测校验：想点技术部群（逻辑 1501,528）→ 传 `[223, 506]` → 工具回报 `Posted click at (1501,528)` → **群真的打开了** ✅。
直接传逻辑坐标（如 `[1500,528]`）会被点到副屏 `(2832,551)`，看着"没反应"其实点飞了。

**做法**：先 `capture(app='Feishu.exe', mode='som')` 拿目标元素的 bounds，按上面公式算出 `coordinate`，再 click，再 capture 验证。

## 📖 群消息读取（不用 OCR）

`som` capture 的元素树里，**聊天区文本全部带 label**：
- `bounds[0] > 1900` 的 Text = 消息内容 / 发言人（按 `bounds[1]` 排序即时间序）
- `bounds[0] > 2100` 的 Text = 日期分隔（如「10月28日」）
- 元素树包含**可视区之外的历史消息**（y 可能是负数），所以能一次读尽量多的记录
- 文件类消息只有文件名+大小（如 `androidApp-debug.apk 10.1 MB`），读不到内容

把元素树 JSON 落地的路径在 capture 结果的 `elements_file` 字段，用 Python 过滤排序比人眼读快。

## ⚠️ 其它踩过的坑

1. **文字能读，点击不稳**：AX 树里消息文本、汇报卡片、统计数字全都能直接读，**不需要 OCR**。但 `coordinate` 点击在这台多屏机器上映射异常 —— 传 `[1500,528]` 实际点到 `(2832,551)`，传 `[1001,497]` 点到 `(2312,518)`，**两次都点飞**。
   → **做法**：读群与私聊**一率先走接口**（见「全会话同步」），根本不碰屏幕；只有接口拿不到、或要看汇报卡片的排版时，才请他打开对应会话，我 capture 读 AX 树（他点一下即可，不用截图）。
2. `element=` 裸索引会被拒：报 `bare element_index is not accepted; pass element_token, or snapshot_id together with element_index`。当前 capture 结果**不带 token/snapshot_id**，所以 element 点击走不通。
3. `click` 的 `app` 参数要用 `Feishu.exe`（不是中文名「飞书」，否则报 `input_target_mismatch`）。
4. 窗口最小化 / 锁屏时读不到 → 直接告诉凡哥「飞书窗口得开着」。

## 自动读取（已核实可行，待一次授权）

不依赖屏幕的正路是**官方开源的 lark-cli ＋ 汇报接口**，不是「把应用拉进群读消息」——**日报在飞书「工作台 → 日报」的汇报应用里，不在群里**，加群读消息永远读不到日报。

三步，一次配好以后每天自动跑：
1. 装：`npx -y @larksuite/cli@latest install`（装完 `lark-cli --version` 自助验证）
2. 绑：**Hermes 环境里 `lark-cli config init --new` 会被直接拒绝**（理由：会造出平行应用、抢现有绑定）→ 改走 `lark-cli config bind --source hermes --identity user-default`。⚠️ 这个命令自带硬要求：**必须先问凡哥「绑不绑、用哪种身份」**；选 `bot-only` 读不到个人汇报，选 `user-default` 才能代表他读。
3. 授权：`lark-cli auth login` —— 凡哥在浏览器里点一次「同意」。

取数就一句（用用户身份时**返回「他发起＋他收到」的汇报且不分页**）：
```
lark-cli api POST /open-apis/report/v1/tasks/query --as user \
  --data '{"commit_start_time":<起>,"commit_end_time":<止>,"page_token":"","page_size":20}'
```
权限 `report:task:readonly`；限频 10 次/秒；`page_size` 上限 20（应用身份时）。落盘→小南直接读文件，不再要凡哥转发截图。

完整参数、坑（token 2 小时、365 天重授权、附件图片下不来、看不到≠没交）与落地顺序：`references/汇报自动读取-lark-cli.md`。

## 旧方案（仅留痕，别照做）

~~飞书开放平台自建应用 + `im:chat:readonly` + `im:message:readonly` + 把应用加进两个群 → 拉全部群消息~~

这条对**群消息**有效，对**日报无效**（日报不在群里）。日报走上面的汇报接口。

## 企业微信（公司迁过去以后）

公司 OA 要从飞书迁企业微信。企业微信**没有**飞书那种「读某人所在全部群聊/私聊」的普通接口，唯一官方通道是「会话内容存档」（付费、按席位、只留 5 天、需管理员开）。开通步骤 + 官方文档编号 + 能读/不能读的边界 + 技术接口，全在 `references/wecom-chat-archive.md`——凡哥问「企业微信的消息你能不能读/怎么开通」先读这个，别自己猜。

## 验收标准

- 汇总里每条都能落到「谁、几点、说了什么、有没有回」
- 「别人找我」的条目必须全部来自 `direction=in`；凡哥自己发出的不能混进去
- 涉及审批/申请的，写的是系统当前状态，不是历史卡片的标题
- 日报部分要给出**谁没交 / 谁迟交**
- 落盘成功（`集团/飞书摘要_YYYY-MM.jsonl` 追加一行）才算完成
