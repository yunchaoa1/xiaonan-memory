---
name: fange-reminders
description: Use when 凡哥要"到时候提醒我"（承诺到期核实/某日前落地/定时通知）时。可靠提醒三板斧与踩过的坑。
version: 1.0.0
author: 小南
license: MIT
metadata:
  hermes:
    tags: [提醒, cron, 到期核实, 带人]
    related_skills: [project-dashboard, team-management-ops]
---

## When to Use

凡哥说「X 前落地，到时候提醒我去核实」「下周五前完成，记得提醒我」时加载——目标是在**未来某天主动弹给他**，并带上具体核实点；不是现在写个待办就算完。

# 给凡哥挂"到时候提醒我"

## 触发
凡哥说「X 前落地，到时候提醒我去核实」「下周五前完成，记得提醒我」——要在**未来某天主动弹给他**，不是现在写个待办就完事。

## 三板斧（至少做前两条）

### 1. Hermes cron · **no_agent 脚本版**（最可靠：不走大模型）
```python
# D:\Hermes\scripts\remind_<主题>.py —— print() 的内容原样投递
print("⏰ 提醒：…\n① …\n② …")
```
```
cronjob(action='create', name='提醒·…', schedule='2026-10-19T11:00:00',
        no_agent=True, script='remind_<主题>.py', deliver='bot-chat')
```
- ⚠ **一次性任务只有 120 秒宽限**：电脑/App 过点没开 → 任务被删、一次都不投（见坑 6）→ 关键提醒优先塞进循环提醒正文，或配 Windows 任务计划兜底
- ⚠ **deliver 必须显式写 `bot-chat`**：不写默认 `local`＝只存本地、**不推送**（等于没提醒）
- 时刻选**上午 11:00**（2026-10-11 凡哥定：`九点三十分我还没到公司，明天11点提醒我` → **工作类提醒默认 11:00，别再默认 9:30**）；承诺期最后一天提醒（能当天就去催），不要等过了期限

### 2. Windows 任务计划（Hermes 没开也能弹）
```vbs
' D:\Hermes\scripts\remind_<主题>.vbs —— 600 秒自动关，不卡电脑
Set sh = CreateObject("WScript.Shell")
sh.Popup "提醒正文…", 600, "小南提醒 · …", 64
```
```
schtasks /Create /TN "Hermes_提醒_<主题>" /TR "wscript.exe \"D:\Hermes\scripts\remind_<主题>.vbs\"" /SC ONCE /ST 09:30 /SD 2026/10/16 /F
```
验证：`schtasks /Query /TN "Hermes_提醒_<主题>" /FO LIST`（看 Next Run Time / Status: Ready）

### 3. 落在台账与总控台（给人看的兜底）
- `D:\Hermes\xiaonan-memory\集团\台账数据.json` 加一条 `状态:"待办"`、`work_date`＝承诺日、写清"到期提醒凡哥核实"
- `DASHBOARD.md` 对应项目分支加节点；脑图 `project_tree_data.py` 加 `block` 节点后跑 `gen_xmind.py`
- 提醒正文里带**3 个具体核实点**（不写"记得核实"这种废话）

## 第四类：不设期限、但要定期追问（「不压时间，但别放任」）

凡哥常这么定事：「我不给他定时间，让他自己排，但你要替我记着定期问他进度。」这不是定时提醒，是**追催节拍**——期限不存在，节拍必须存在。

### 做法
1. 待办条目里加 `追` 字段（三层都要有，缺一个就说不清上次问过没）：
```json
"追": {"节奏": "每周一、周四", "下次": "2026-12-03", "上次": "2026-11-30（会上问）"}
```
- 截止写 `小吴自排（凡哥不压时间）`，**不要为了填字段硬编一个日期**——编了他就会当承诺来考核
- 状态写当前实况（`小吴自己安排节奏，未设交付日`），别写「进行中」这种看不出进度的词
2. 用 `python D:\Hermes\scripts\todo_due.py` 算今天该追谁（读待办，纯本地，0 花费）：输出【已逾期】和【今天该追问】两块；`--all` 看未到期。SOUL 的每日播报已改成先跑它，**别再凭印象回忆**
3. 问完之后更新 `追.下次` 和 `追.上次`，否则下次还会重复报同一句

### 会上怎么说（凡哥认这个说法）
> 「这个我不给你定时间，你按自己节奏排。但每周一、周四，你给我一句话：测到哪了、卡在哪。不用写文档，一句话就行。」

**不定时间 ＋ 固定回话节奏**＝不压人但不放任。给宽限期时必须同时给回话节拍，否则等于放弃。

## 坑（都实测踩过）
0. **别设计依赖「会话开始」的自动触发 —— 那个信号根本拿不到（2026-11-30 凡哥当面否掉两版）**
   现象：为「每天第一次说话时自动拉日报」设计了「新会话开始时跑」——凡哥反问「你怎么分辨哪次是开机第一次会话」，并指出他的窗口连开半个月没换过，永远没有「开始」。改成「每句话都跑一次」他又不同意（嫌多余动作）。
   根因：会话边界对我不透明（关 App／新建对话／上下文压缩都算），而用户窗口可能长期不关；任何以「会话开始」为条件的自动化都会漏或空转。
   **对策**：① 需要「每天一次」的效果时，做**幂等**：每次触发都先查 state 里的 `last_digest_date`，今天已做过就只回一行「已做过，无新增」，不做完整播报 ② 更好的做法是**让他开口触发**（他说「查日报」「上班了」才做），他明确表示接受：宁可自己说一句，也不要我猜 ③ 凡哥否掉自动触发后，要**同时改掉 SOUL 和待办里的旧说法**，否则下次会话照样自动跑
1. **别起 gateway 调度器**：桌面版 App 自带 in-process 调度器（60s tick；App 启动时补跑错过的任务）。再 `hermes gateway start` 会出现**两个调度器互抢** → 任务"被领走但未执行"、**静默消失**（`hermes cron runs` 查不到、任务还从列表没了）。查状态：`hermes cron status`
2. **必须验证通道**：建一个 2 分钟后的测试任务 → `hermes cron run <id>` 立刻触发 → `hermes cron runs <id>` 看 `completed`，再 `grep "delivered to Bot Chat" D:\Hermes\logs\agent.log` 确认投递 → 验证完删掉测试任务。**没验过就等于没挂**
3. **日期先核星期**：`date -d "2026-10-17" "+%A"`——凡哥把 10-17（周六）说成"下周五"过；核完在回复里点出来并给出建议日期
4. **余额风险**：大模型版 cron 遇 402 Insufficient Balance 直接失败 → 纯提醒一律 `no_agent`
5. **别双报**：同一件事只留一个 cron；改需求时先 `cronjob(action='list')` 找旧的删掉
6. **⚠️ 待办 JSON 的标题键必须统一用「项」——写错一个键，整份提醒发不出去（2026-11-23 实测）**
   现象：11-23 11:00 每日提醒 cron 报 `Script exited with code 1 … KeyError: '项'`，**当天一条都没投递**。
   根因：周会当天新增的 4 条待办被写成 `{"事项": …}` 而不是 `{"项": …}`，脚本 `t['项']` 硬取键直接崩；前面的正常内容全被 traceback 吃掉。
   对策：① 加待办一律用 `项`（`台账数据.json` 的任务用 `节点`，两者别混） ② 脚本取标题一律容错 `t.get("项") or t.get("事项") or t.get("节点") or ""`，禁写 `t['项']` ③ **改完必须本地跑一遍** `python D:\Hermes\scripts\remind_fange_daily.py; echo EXIT=$?`，看到 `EXIT=0` 才算修好——no_agent 脚本崩了不会二次重试，只会静默丢一天 ④ 新增/改完待办后顺手把脚本跑一次，这是唯一能提前发现键写错的办法

7. **⚠️ 一次性任务（one-shot）只有 120 秒宽限 —— 过点就被删、永不触发（2026-10-16 实测）**
   实测：10-16 09:30 的「核实小唐三块」一次性任务，电脑/App 当时没开着（App 14:51 才启动）→ 被判定 `run time outside grace window (120s)` → **任务被直接删除、一次都没投递**，只在 `D:\Hermes\cron\output\<job_id>\` 留一条"removed before firing"记录，**不会主动告诉你**（等于静默丢失）。
   对照：**循环任务宽限是 7200 秒（2 小时）** —— 同一天 11:00 的每日提醒 App 起来后自动 `missed its scheduled time … Running now` 补跑投递了 → **日常两条（11:00 / 17:30）是稳的，脆的只有一次性任务**。
   **对策**：① 关键提醒优先塞进**循环提醒的正文**（承诺到期就写进 11:00 例行提醒/下班提醒的数据源），别单开一次性 ② 非要一次性 → 同时建 **Windows 任务计划**（三板斧 #2）兜底 ③ 每次 App 启动后扫一眼 `D:\Hermes\cron\output\`，见到 removal 记录就立刻补挂 ④ **承诺期最后一天的提醒，前一天先 `action='list'` 确认任务还在、`last_run_at` 对得上**

8. **⚠️ 别假设"反正有定时任务兜底" —— 动手前先 `cronjob(action='list')` 回读**
   实测：记忆和 SOUL 里都写着「17:50 自动提交记忆」，实际 `D:\Hermes\cron\jobs.json` 里是 `jobs: []`（0 条），那个任务早已不存在——按文档假设它在跑，收工归档就整个漏掉，而且**不会有任何报错**。
   对策：① 任何要"靠某个既有任务兜底"的动作（收工归档、每日提醒、日报拉取）动手前先 `cronjob(action='list')`，看 id 在不在、`last_run_at` 对不对得上 ② 不在了就当场二选一并告诉他：重建（建完回读 `next_run_at`）或改成手动跑一遍 ③ **文档、记忆、总控台里的任务号只是线索，不是事实**

9. **⚠️ no_agent 脚本里用 `shell=True` 拉长跑子进程 → cron 报「Script timed out after 3600s」，可脚本自己 0.1 秒就返回了**
   现象：看门狗手动跑快得看不见，cron 却挂满 3600 秒报超时，`cron/output/<id>/` 里写 `Script timed out after 3600s`。
   根因：`subprocess.Popen('cd /d … && python x.py >> log 2>&1', shell=True)` 中间多一层 cmd.exe，cmd.exe 要等 python 退出；cron 等的是脚本 stdout 关闭 → 子进程活多久就等多久。
   对策：① 不经 shell，列表参数 + `cwd=` + 自己接句柄（`stdout=open(log,'a')`、`stderr=subprocess.STDOUT`、`close_fds=True`）+ `creationflags=CREATE_NO_WINDOW|CREATE_NEW_PROCESS_GROUP` ② env 里剔掉 `PYTHONPATH`/`PYTHONHOME`（Hermes 的环境变量会一路传下去盖掉子进程自己的库，症状是子进程报 ImportError 找不到自己的包）③ 验证：手动跑一次，**秒回**才算对（还挂着说明有人在等它）。完整代码见 comfyui-env-ops 技能里的 07-守护脚本重复拉起踩坑.md

10. **cron 报失败先去看 `cron/output/<job_id>/` 那一份（里有真报错/超时原文）和 `jobs.json` 的 `last_error`，别只看投递到聊天里的那句提示**——提示语只有一句「script failed」，是脚本崩了还是超时、崩在哪一行，只有那份文件有。。
