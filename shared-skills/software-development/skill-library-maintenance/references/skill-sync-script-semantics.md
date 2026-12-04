# 技能跨机同步脚本 · 语义与陷阱

> 脚本：`D:\Hermes\scripts\sync_skills.py`（**全局脚本，不在技能目录内**）
> 每次新会话启动都要跑 `pull`（SOUL.md 启动同步流程），收工跑 `push`。

## 1. 位置与调用时机

**第 1 步** 跑 `python D:\Hermes\scripts\sync_skills.py status`。
合格：打印自建技能数、外链数、差异分组，`EXIT=0`。不合格（「自建技能为 0」）：HERMES_HOME 算错，回来核实真实路径后再继续。

**第 2 步** 记住时机：新会话启动 `pull`（共享库→运行副本），收工/改完技能 `push`（运行副本→共享库）。
⚠ 别用 `--mirror` 清删除项，它会把另一端独有的技能一起删掉；清删除项手工删目录。

## 2. 同步拓扑

```
D:\Hermes\xiaonan-memory\shared-skills\   ← 唯一编辑源，随 git 跨机同步
        ↓ pull（安装/更新）      ↑ push（导出）
D:\Hermes\skills\                          ← Hermes 实际加载的运行副本
        └─ 28 个 lark-* 是 junction → C:\Users\bobby\.agents\skills\（外部工具管）
```

**第 3 步** 分清类别：只同步 `hermes skills list` 里 `source=local` 的自建技能，builtin 不动。外链目标的本地版**可能比共享库新**（实例 `lark-approval/SKILL.md` 本地 10037 字节 / 2026-12-03 12:21，共享 8700 字节 / 12-02 17:47）。合格：`status` 报「外部链接 28 个」。

## 3. junction 坑与三重识别

**第 4 步** 记住症状：旧版 pull 用 `shutil.rmtree(dst)` 清目录，碰 junction 抛 `OSError: Cannot call rmtree on a symbolic link`，整个 pull 循环中断，后面技能一个没同步。

**第 5 步** 记住最阴的一点：junction 是 reparse point，但 Python 里 **`is_symlink()` 返回 False、`is_dir()` 返回 True**，看起来就是普通目录。

**第 6 步** 三重识别（已落在 `is_link_dir()`，缺一即漏判）：① `p.is_symlink()` ② `p.is_junction()` ③ `os.lstat(p).st_file_attributes & 0x400`（`FILE_ATTRIBUTE_REPARSE_POINT` 兜底）。
合格：对真 junction 返回 True，`realpath` 指向 `C:\Users\bobby\.agents\skills\<name>`。

## 4. 「谁更新谁为准」

**第 7 步** 用 `tree_mtime(d)`（目录树最新文件 mtime，容差 1 秒）比新旧：
- 外链：**只有 shared 更新才写进链接目标**（`copy_into`，不删链接、不删目标多余文件）；本地更新则跳过并列出。
- 普通目录：pull 保持原语义（shared 覆盖 local），但必须告警「本地比共享库新，已按原语义被覆盖（要保留请先 push）」。
- 合格：`status` 出现 `├ 外部链接（谁更新谁为准…）` 与 `└ 普通目录（pull 会覆盖）` 两组，且外链中「本地更新」的没被写。

## 5. 操作顺序铁律：先 push 再 pull

**第 8 步** pull 会覆盖本地较新的普通目录技能。2026-12-04 真实事故：误操作 pull 把 `team-management-ops` / `video-learning` / `working-with-fange` / `yingju-workshop-pipeline` 退回旧版，靠 pull 前的手工快照（`D:\Hermes\cache\scratch\pull-backup`）才还原。
- 顺序：`status` → `push` → `pull`。
- 判据：「仅本地有（待 push）」和「普通目录（pull 会覆盖）」都为空才允许 pull。
- 不合格（普通目录有差异且本地较新）：回 push 那一步，绝不直接 pull。

## 6. 与 curator 后台写入的竞态

**第 9 步** curator / background_review 会在**会话进行中**往技能目录写补丁（新建 reference + patch SKILL.md）。在它写完之后跑 pull，新内容会被一起覆盖。
- 做法：pull 前先 `status`；刚被后台写过补丁的技能**先 push**。
- 实例：`skill-library-maintenance` 在 11:12:35 / 11:12:49 被写入本文件并两次 patch SKILL.md，随后一次 pull 全被覆盖回 11:12 之前（本文件即按会话事实重建）。
- 判据：它出现在普通目录差异里 = 本地新、还没 push。

## 7. 修复后各函数职责

| 函数 | 职责 | 别写错的地方 |
|---|---|---|
| `is_link_dir(p)` | 三重识别链接目录 | 只用 `is_symlink()` = 漏判 junction |
| `tree_mtime(d)` | 目录树最新 mtime | 别用目录自身 mtime |
| `copy_into(src,dst)` | 增量写入真实目录 | 逐文件再判 `is_link_dir` |
| `copy_tree(src,dst)` | 全量镜像；dst 是链接走 `copy_into` | 对链接绝不 `rmtree` |
| `cmd_pull` | 外链比 mtime、普通目录覆盖+告警 | 断链跳过、链接不动 |
| `cmd_push` | 整体跳过外链；`--mirror` 不删链接 | 不导出外链 |
| `cmd_status` | 单列「外部链接 28 个」 | 差异分两组 |

## 8. 验证清单

**第 10 步** 逐条过，缺一条不算完：
1. `pull` → `EXIT=0`，无 `OSError` / `Cannot call rmtree`。
2. `status` → 外链 28 个，外链中「本地更新」的没被写。
3. `lark-approval/SKILL.md` 仍 **10037 字节 / 2026-12-03 12:21**（字节数 + mtime 均不变）。
4. 28 个链接完好：`ls -la D:\Hermes\skills | grep '\->'` 计数 28，逐个 `is_junction()` 全 True。
5. 断链：`is_link_dir True` + `exists False` → pull 跳过、链接不动。

**第 11 步** 记档：根因/改法/实测输出写进 `D:\Hermes\xiaonan-memory\集团\技能同步脚本修复_2026-12-04.md`。
不合格：回第 7 节改对应函数，重跑第 10 步；别靠「看起来正常」收工。
