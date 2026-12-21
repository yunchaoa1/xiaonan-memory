---
name: windows-app-runtime-troubleshooting
description: 程序窗口不见了/启动报错/进程杀不掉时用。先取证再动手。
version: 1.0.0
author: 小南
license: internal
metadata:
  hermes:
    tags: [windows, 窗口, 进程, 托盘, 启动失败, 单例锁, 诊断]
    related_skills: [windows-system-maintenance, computer-use]
---

# 本机应用运行态故障（窗口 / 进程 / 托盘 / 启动报错）

管的是「软件装好了、以前能用，今天它不对了」这一类：弹报错框、窗口不见了、图标找不到、
关不掉、后台留着进程。**不管**磁盘/路径/装卸载（那是 `windows-system-maintenance`）。

## When to Use

- 凡哥发截图说：「这个应用怎么了」「× 不掉」「打不开」「托盘里没有图标」「又提示这个错误」
- 启动时报 `another app instance is starting` / 单例冲突类英文
- 明明没开却提示已在运行，或任务管理器里有一堆同名进程

## 回复结构（凡哥要看的是判断，不是过程）

**结论一句 → 证据（实测数字/现象） → 我做了什么 → 你该怎么做**。四段以内说完。
凡哥问「怎么了」，他要的是「坏没坏 + 谁的问题 + 现在怎么办」，不是命令流水账。
**如果是我操作造成的，第一句就认，别绕**（他的尺子：认账比圆场值钱）。

## 铁律 1 · 先取证，再动手（三步都要做）

```bash
# ① 谁在跑、什么时候起的（启动时间是最有用的线索：老的那个才是真身）
powershell -NoProfile -Command "Get-Process <名> -EA SilentlyContinue | Select Id,StartTime,Responding,MainWindowTitle | ft -a"

# ② 窗口到底在不在（关键：进程活着 ≠ 窗口可见）
python <技能目录>/scripts/win_probe.py list <进程名>

# ③ 它自己的日志尾部
#   常见位置：%APPDATA%\<厂商目录>\logs\latest.log 及 startup.log
```

判读表：

| 现象 | 结论 |
|---|---|
| 有窗口 hwnd、`visible=False` | **没崩，是隐藏了**（X 被当成「藏到托盘」） |
| 有窗口、visible=True、Responding=False | 真假死 → 结束进程重启 |
| 根本没窗口、进程在 | 启动阶段卡住（单例锁/UAC/内核没起来）→ 看 startup.log |
| 多个同名进程 | 老的持有单例锁，新的是被拒后残留的报错壳 |

**别跳过第 ② 步直接说「它没开」**——「进程在但窗口隐藏」和「进程挂了」是两种完全不同的处置。

## 铁律 2 · 托盘类程序的 X = 隐藏，不是退出

Clash / V2Ray 系客户端、各类常驻小工具，点右上角 **X 的语义是「藏到托盘」**，进程照样活着。
要真退出：**托盘图标右键 → 退出**，或结束进程。

推论（很常见的误判）：
- 用户「关掉」了它 → 其实它还占着单例锁 → 再双击就报 `another app instance is starting`，
  而且**第二个实例不会去唤起第一个的窗口**，只弹一个错误框然后僵在那里。
- 所以「反复双击没反应」的根因通常是**第一个实例隐藏着**，不是软件坏了。
- **不要建议用户改配置去「关闭即退出」**（多数版本没有这个开关）；建议他点 **—** 最小化，别点 X。
- 用户说「以前点任务栏图标就出来，现在点就报错」= 同一个机制，必须把这层区别讲给他，
  否则他会以为软件坏了、要求你「恢复成以前那样」：
  以前窗口是**最小化**，任务栏上有**窗口按钮**，点它是还原，不起新进程；
  现在窗口**隐藏到托盘**，窗口按钮消失，他点的是**固定在任务栏的启动图标**，
  那等于再启一次程序 → 撞单例锁 → 弹框。

## 铁律 3 · 🚫 不许用 Win32 强行显示一个程序认为已隐藏的窗口

`ShowWindow(hwnd, SW_SHOW)` 能把窗口弄回屏幕，**但 Tauri / Electron 这类框架内部记着自己「已隐藏」，
两边状态一不一致，它的关闭与隐藏逻辑就短路——表现为「点 X 完全没反应」**。
我干过一次，用户第一次问的是「打不开」，被我救成第二次问「× 不掉」，白折腾一轮。

正确恢复顺序（从便宜到贵）：
1. **让用户点托盘图标**——走程序自己的 show 路径，状态天然一致，首选
2. 找不到托盘图标 → 先按下面「托盘图标去哪了」查，别急着上 Win32
3. 都不行 → **结束进程 + 重新启动**，一步到位，状态干净

写完这条就够：**能重启解决的事，不要用手法去「救」窗口。**

## 铁律 4 · 结束进程前先看后端和系统代理

代理类 / 带后台内核的程序，GUI 和内核是两个进程（如 `xxx.exe` + `xxx-mihomo.exe` / `xxx-core.exe`）。
**强杀 GUI 会留下系统代理指向已死端口 → 整机看起来「断网」，用户会以为是你搞坏的。**

```bash
# 动手前记下：系统代理开着没有、指向哪
powershell -NoProfile -Command "Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings' | Select ProxyEnable,ProxyServer | fl"
# 结束 GUI 后立刻确认内核是否还在监听
netstat -ano | grep LISTENING | grep <代理端口>
```

顺序：**先确认内核进程在 → 杀 GUI → 验通路 → 再启动 GUI**。
温和关不掉（X 被拦）时只能 `Stop-Process -Force`，那就更要先把上面这条验一遍。

## 铁律 5 · 修完必须实测三样，才准说「好了」

1. 窗口状态：`win_probe.py list` 看到 `visible=True` 或按预期 `False`
2. 进程在、数量对（别留下重复实例）
3. **业务通路**：代理类直接打端口 `curl -s -o /dev/null -w "%{http_code}" -x http://127.0.0.1:<端口> --max-time 10 https://www.google.com/generate_204` → 要 `204`

顺手可以再验一次「X 是不是恢复了」：
```bash
python <技能目录>/scripts/win_probe.py closetest <pid>
# 期望：点X后 visible=False + 进程仍活 = 恢复成「隐藏到托盘」的正常行为
```

## 让「点图标就出窗口」可靠：优先用程序自己的唤醒接口

单例类程序（Clash Verge 等）再点启动图标会新起进程，撞单例锁后只弹报错、**不唤醒已有窗口**，
这是上游已知缺陷（clash-verge-rev issue #8118，v2.5.10 仍在）。官方认可的稳妥路径只有托盘图标。

想给用户一个「点一下就出窗口」的入口，别用 Win32 强显，走它的本地 IPC：

```bash
# Clash Verge：%APPDATA%\io.github.clash-verge-rev.clash-verge-rev\singleton-instance.json
#   {"port":7426,"token":"..."}；路由 GET /commands/visible，头 x-instance-token
curl -s --noproxy "*" -H "x-instance-token: <token>" "http://127.0.0.1:<port>/commands/visible"
# 返回 ok = 走程序自己的 show_main_window，状态一致，点 X 之后依然正常
```

封装成 .ps1 + 桌面 .lnk（图标指向程序 exe）即可给用户一个可靠的「调出窗口」按钮：
唤醒成功就 exit；**进程还在但唤醒失败时不要再 Start-Process**，否则又弹单例报错框。
实测例子：`D:\Hermes\scripts\clash-show-window.ps1`。

## 托盘图标去哪了

- 注册表能查到系统认不认识它：
  `HKCU\Control Panel\NotifyIconSettings\*` 里按 `ExecutablePath` 匹配软件名。
  **条目存在但没有 `IsPromoted` 值 = 被折叠进 `^` 溢出区**（不是丢了）。
- **别凭外形猜图标**：托盘图标和窗口标题栏图标常常不是同一个（本例窗口是猫脸、托盘是蓝色圆环，
  我照着窗口图标去找，直接找空）。
- 稳妥做法：截图 → 裁右下角 → 放大 → 让视觉模型逐个报「从左到右都有什么」，再对号入座。
- 用户说「没有图标」时先问/说清 **`^` 箭头左边第一个**这种位置，别只说「在托盘里」。

## 常见故障速查

| 报错 / 现象 | 机制 | 处置 |
|---|---|---|
| `another app instance is starting` | 已有实例持有单例锁（`*.lock` / `singleton-instance.lock`），新实例被拒且不唤起老窗口 | 找老实例 → 叫出窗口或结束它 → 再启动 |
| 锁文件读不动、报 `Device or resource busy` | 锁被活进程持有（不是文件坏了） | 结束持锁进程即释放，**不要手删锁文件** |
| 点 X 无任何反应 | 内部状态与实际可见性不一致（见铁律 3） | 结束进程重启 |
| 双击图标弹框、程序不出现 | 单例冲突 | 同上 |

## 坑

- **桌面路径别写死 `C:\Users\<user>\Desktop`**：这台机器的桌面被重定向了（实测 `D:\admin桌面`），
  硬编码路径下 `WScript.Shell` 的 `.Save()` 直接报 `DirectoryNotFoundException`。
  造 .lnk 前一律先取真实桌面：`[Environment]::GetFolderPath('Desktop')`。
- **验证 .lnk 用 `explorer "<路径>.lnk"`**：在 git-bash 里 `cmd //c start "" "x.lnk"` 只会开出一个 cmd 窗口、
  不执行快捷方式，会误判成「快捷方式没生效」。
- **git-bash 里 `taskkill //F` 会被 MSYS 改参数**（`Invalid argument/option - '//F'`）→
  统一用 `powershell -NoProfile -Command "Stop-Process -Id <pid> -Force"`。
- **`wmic process get ...` 在新版 Win11 可能已被移除/无输出**，别据此判断「查不到进程」→ 换 `Get-Process`。
- **窗口 rect 的 x 坐标大于主屏宽度 = 窗口跑到第二块屏了**。先用
  `[System.Windows.Forms.Screen]::AllScreens` 拿各屏边界，别以为窗口「没了」。
  `SetWindowPos` 用的是**物理像素**，逻辑坐标要乘缩放比（150% 缩放 = ×1.5），否则窗口会超出屏幕。
  **重启后窗口会沿用上次位置，常直接落在副屏** → 用户报「还是没出现」，其实窗口好着。
  修完必须看 rect：落在副屏就用 `SetWindowPos` 移到主屏中央（只移动，别带 `SWP_SHOWWINDOW`），再截图确认。
- **移动窗口是安全的**（不带 `SWP_SHOWWINDOW` 就不改可见状态）；**显示窗口是危险的**（铁律 3）。
- **结束 GUI 别急着说「关掉了」**：服务托管的程序，主 GUI 死了后台服务和内核还在跑，用户视角就是
  「任务管理器里还有一堆」。要报就报清楚：哪个是界面、哪个是内核、哪个是服务。
- 同一件事别让用户重复解释：修完把「以后怎么自己开」写成一句可执行动作（点托盘图标 / 点最小化而不是 X）。

## 支撑文件

- `scripts/win_probe.py` —— 纯标准库、只读为主的探针：
  `list <进程名或pid>` 列出所有顶层窗口（pid / hwnd / visible / 最小化 / 类名 / 标题 / 位置）、
  `find <关键字>` 按标题搜窗口、`closetest <pid>` 给它发一次关闭请求并回报「隐藏了还是退出了」、
  `center <进程名或pid>` 把主窗口移到主屏中央（用 MonitorFromPoint 拿主屏工作区，坐标空间与 GetWindowRect 一致，
  不用自己乘缩放比；只移动不带 `SWP_SHOWWINDOW`，隐藏的窗口不会被它显出来）。
  **不含强行显示窗口的功能**——那是铁律 3 禁止的手法，故意不提供。

## 分工

- 本技能：**运行态**（窗口在不在、进程谁是谁、托盘、启动报错、单例锁）
- `windows-system-maintenance`：磁盘/路径/清理/装升降卸
- `computer-use`：真要模拟鼠标键盘去点界面时
