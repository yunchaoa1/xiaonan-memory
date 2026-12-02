#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""单个 Windows 启动项管理（HKCU 级，不需要管理员）。

用法:
  python manage_startup.py list
  python manage_startup.py on   <名称> <exe完整路径> [--args "..."]
  python manage_startup.py off  <名称>
  python manage_startup.py enable <名称>
  python manage_startup.py del  <名称>

为什么关掉用 StartupApproved 标记而不是直接删值:
  它是任务管理器「启动应用」页背后的开关 —— Run 值还在（程序自己检查也没意见），
  但登录时不拉起；凡哥点一下「启用」就能还原，不用回忆原始路径。

标记格式: 12 字节 REG_BINARY，首字节 02=启用 / 03=禁用，其余补零。
没有标记 = 默认启用。
"""
import os
import sys
import winreg

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
HKLM_RUN = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"
ENABLED = b"\x02" + b"\x00" * 11
DISABLED = b"\x03" + b"\x00" * 11


def _read_run(root, path):
    out = {}
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_QUERY_VALUE) as k:
            i = 0
            while True:
                try:
                    name, val, _ = winreg.EnumValue(k, i)
                except OSError:
                    break
                out[name] = val
                i += 1
    except FileNotFoundError:
        pass
    return out


def _read_flags():
    flags = {}
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVED, 0, winreg.KEY_QUERY_VALUE) as k:
            i = 0
            while True:
                try:
                    name, val, _ = winreg.EnumValue(k, i)
                except OSError:
                    break
                flags[name] = val
                i += 1
    except FileNotFoundError:
        pass
    return flags


def _state(name, flags):
    raw = flags.get(name)
    if raw is None:
        return "启用(无标记)"
    return "已禁用" if raw[:1] == b"\x03" else "已启用"


def cmd_list():
    flags = _read_flags()
    hkcu = _read_run(winreg.HKEY_CURRENT_USER, RUN)
    hklm = _read_run(winreg.HKEY_LOCAL_MACHINE, HKLM_RUN)
    print("=== 当前用户 Run (HKCU) ===")
    for n, v in sorted(hkcu.items()):
        print("  [%s] %s = %s" % (_state(n, flags), n, v))
    print("=== 系统级 Run (HKLM，只读，改它要管理员) ===")
    for n, v in sorted(hklm.items()):
        print("  %s = %s" % (n, v))
    folder = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup")
    print("=== 启动夹: %s ===" % folder)
    if os.path.isdir(folder):
        for f in sorted(os.listdir(folder)):
            if f.lower() != "desktop.ini":
                print("  [%s] %s" % (_state(f, flags), f))


def cmd_on(name, exe, args=""):
    if not os.path.isfile(exe):
        print("!! exe 不存在，未写入:", exe)
        return 2
    cmd = '"%s"' % exe + ((" " + args) if args else "")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as k:
        winreg.SetValueEx(k, name, 0, winreg.REG_SZ, cmd)
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVED, 0, winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as k:
        winreg.SetValueEx(k, name, 0, winreg.REG_BINARY, ENABLED)
    _verify(name, cmd)
    return 0


def _set_flag(name, blob):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVED, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, name, 0, winreg.REG_BINARY, blob)


def cmd_off(name):
    _set_flag(name, DISABLED)
    _verify(name)
    return 0


def cmd_enable(name):
    _set_flag(name, ENABLED)
    _verify(name)
    return 0


def cmd_del(name):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as k:
        try:
            winreg.DeleteValue(k, name)
            print("Run 值已删除:", name)
        except FileNotFoundError:
            print("Run 里没有这一项:", name)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVED, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, name)
    except FileNotFoundError:
        pass
    return 0


def _verify(name, expect=None):
    cur = _read_run(winreg.HKEY_CURRENT_USER, RUN).get(name)
    flags = _read_flags()
    print("回读: %s = %r | 状态: %s" % (name, cur, _state(name, flags)))
    if expect is not None and cur != expect:
        print("!! 回读与预期不一致，检查权限或键名")


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    op = argv[1].lower()
    if op == "list":
        cmd_list()
        return 0
    if op == "on":
        if len(argv) < 4:
            print("用法: on <名称> <exe完整路径> [--args \"...\"]")
            return 1
        args = ""
        if "--args" in argv:
            args = argv[argv.index("--args") + 1]
        return cmd_on(argv[2], argv[3], args)
    if op in ("off", "enable", "del"):
        if len(argv) < 3:
            print("用法: %s <名称>" % op)
            return 1
        return {"off": cmd_off, "enable": cmd_enable, "del": cmd_del}[op](argv[2])
    print("未知操作:", op)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
