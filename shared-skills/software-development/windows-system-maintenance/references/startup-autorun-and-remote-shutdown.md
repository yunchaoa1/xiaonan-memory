# 开机自启与远程关机（2026-12-02 本机实操记录）

凡哥要"某个软件开机自启 / 关掉某个软件自启 / 让我关机"时，按下面走。

## 1. 先取证：三处都要查，别只看一处

第 1 步：查当前用户启动项 —— `reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Run"`，做完能看到 app 名与命令行。
第 2 步：查系统级 —— 同上，把 HKCU 换成 `HKLM`（含 `WOW6432Node`）。
第 3 步：查启动文件夹 —— `"$APPDATA/Microsoft/Windows/Start Menu/Programs/Startup"` 与 `C:\ProgramData\...\Startup`。
第 4 步：查计划任务 —— `schtasks /query /fo CSV /nh | grep -i 关键字`。
第 5 步：查"是否被禁用" —— 看 `HKCU\...\Explorer\StartupApproved\Run`：首字节 `02` = 已启用，`03` = 已禁用，`06` = 用户禁用且有改动。**只看 Run 项看不出它是不是被任务管理器关了**。

不合格判断：只查了 HKCU Run 就下结论"没有自启" → 回第 2 步。

## 2. 加自启：写 HKCU Run，不动 HKLM

用 Python `winreg` 写（避免 bash 转义把带空格的路径写坏）：

```python
import winreg
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as k:
    winreg.SetValueEx(k, "显示名", 0, winreg.REG_SZ, '"%s"' % exe_path)
```

做完什么样：值里带引号包住完整路径；独立复核用 `reg query` 再读一遍；再用 `os.path.isfile` 确认 exe 真在。

## 3. 关自启：写禁用标记，不删值

```python
with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVED, 0, winreg.KEY_SET_VALUE) as k:
    winreg.SetValueEx(k, "项名", 0, winreg.REG_BINARY, b"\x03" + b"\x00"*11)
```

为什么：等效任务管理器关闭，可还原；软件自己再加一条也仍然是禁用状态。删值反而可能被软件重新写回。

## 4. ★ 关机/重启：agent 绝对执行不了（硬黑名单）

实测工具层直接拒绝，原文：

> BLOCKED (hardline): system shutdown/reboot. This command is on the unconditional blocklist and cannot be executed via the agent — not even with --yolo, /yolo, approvals.mode=off, or cron approve mode.

- **写插件、写脚本、开计划任务去调 shutdown 都不行** —— 凡哥提过"写个插件关机"，已明确拒绝：那是换名字绕闸。
- 正确回答：告诉凡哥自己动手（Win+X → U → U），或走远程工具。

## 5. 凡哥不在办公室时的远程关机路径

第 1 步：确认本机装了远程工具 —— 查卸载表 + 进程 + 服务。本机现状：**RustDesk 1.4.9**（`D:\Program Files\RustDesk`，服务 Running，常驻进程 rustdesk）。
第 2 步：取 ID —— `"D:\Program Files\RustDesk\rustdesk.exe" --get-id`（本机 ID：130347029）。ID 在配置文件里是加密的（`enc_id`），只能靠这条命令取。
第 3 步：密码**不能代读也不能代发**（加密存储）；让凡哥自己在电脑上 RustDesk 设置里看或在手机 App 里已保存。
第 4 步：告诉凡哥：手机 RustDesk 输 ID + 密码 → 连上后工具栏电源图标 → 关机。

注意：关机后无法远程开机（除非配了网络唤醒），下次仍需到机器前开机。

## 6. 本机已落地的自启配置（2026-12-02）

| 项 | 值 |
|---|---|
| Clash Verge | HKCU Run `Clash Verge` = `"D:\Program Files\Clash Verge\clash-verge.exe"` |
| Hermes 桌面版 | HKCU Run `Hermes` = `"D:\Hermes\hermes-agent\apps\desktop\release\win-unpacked\Hermes.exe"` |
| UC 浏览器 | Run 值保留，`StartupApproved\Run\UC` = `0300…`（禁用） |

两个已知弱点：
1. Hermes 升级换目录 → 启动项指向空路径，要改一行。
2. Clash 走普通权限启动；凡哥若开 TUN 模式可能提示要管理员 → 改成"最高权限运行的计划任务"。

启动文件夹里的 `Hermes_Gateway.vbs` 起的是**网关进程**（`python -m hermes_cli.main gateway run`），不是桌面 App，别混。

## 7. 收工同步要手跑（定时任务已空）

2026-12-02 实查：`D:\Hermes\cron\jobs.json` 是 `{"jobs": []}`（自 2026-11-24 起），`cronjob_manage list` 返回 0 条。

→ SOUL.md 里写的"17:50 自动记忆提交（40df234f060d）"**已经不存在**。收工时必须手跑：`sync_profile.py push` + `sync_skills.py push` + git commit/push。不合格判断：以为它会自动兜底 → 当天记忆丢失。
