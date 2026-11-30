# -*- coding: utf-8 -*-
"""Windows 窗口/进程 只读探针（纯标准库）。

用法:
    python win_probe.py list <进程名或pid>      列出该进程的所有顶层窗口
    python win_probe.py listall                 列出所有可见的带标题窗口
    python win_probe.py find <关键字>           按窗口标题搜索
    python win_probe.py closetest <pid>         发一次 WM_CLOSE，回报「隐藏了」还是「退出了」
    python win_probe.py center <进程名或pid>    把主窗口移到主屏中央（只移动，不改可见状态）

设计约束：故意不提供 ShowWindow，强制显示一个程序认为已隐藏的窗口会让它的关闭逻辑短路。
退出码: 0 正常; 1 参数/未找到。
"""
import ctypes
import subprocess
import sys
import time
from ctypes import wintypes

user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


class RECT(ctypes.Structure):
    _fields_ = [('left', ctypes.c_long), ('top', ctypes.c_long),
                ('right', ctypes.c_long), ('bottom', ctypes.c_long)]


IGNORE_CLASSES = ('IME', 'MSCTFIME UI', 'Tao Thread Event Target',
                  'Default IME', 'GDI+ Hook Window Class')


def enum_windows():
    rows = []

    @WNDENUMPROC
    def cb(hwnd, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        title = ctypes.create_unicode_buffer(512)
        user32.GetWindowTextW(hwnd, title, 512)
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        r = RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        rows.append({
            'hwnd': hwnd, 'pid': pid.value,
            'visible': bool(user32.IsWindowVisible(hwnd)),
            'minimized': bool(user32.IsIconic(hwnd)),
            'class': cls.value, 'title': title.value,
            'rect': (r.left, r.top, r.right, r.bottom),
        })
        return True

    user32.EnumWindows(cb, 0)
    return rows


def pids_of(target):
    """按 pid 数字或进程名取 pid 集合。"""
    if target.isdigit():
        return {int(target)}
    name = target[:-4] if target.lower().endswith('.exe') else target
    try:
        out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq %s.exe' % name, '/FO', 'CSV', '/NH'],
                             capture_output=True, text=True, timeout=20).stdout
    except Exception as exc:
        print('tasklist 调用失败:', exc)
        return set()
    pids = set()
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 2 and parts[0].lower() == (name + '.exe').lower():
            try:
                pids.add(int(parts[1]))
            except ValueError:
                pass
    return pids


def alive(pid):
    h = kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return False
    code = wintypes.DWORD()
    kernel32.GetExitCodeProcess(h, ctypes.byref(code))
    kernel32.CloseHandle(h)
    return code.value == 259  # STILL_ACTIVE


def primary_work_area():
    """主屏工作区（与 GetWindowRect 同一坐标空间，不用自己乘缩放比）。"""
    class MONITORINFO(ctypes.Structure):
        _fields_ = [('cbSize', wintypes.DWORD), ('rcMonitor', RECT),
                    ('rcWork', RECT), ('dwFlags', wintypes.DWORD)]

    user32.MonitorFromPoint.restype = ctypes.c_void_p
    user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
    hmon = user32.MonitorFromPoint(wintypes.POINT(0, 0), 1)  # MONITOR_DEFAULTTOPRIMARY
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    user32.GetMonitorInfoW(hmon, ctypes.byref(mi))
    return mi.rcWork


def cmd_center(target):
    """只移动主窗口到主屏中央。故意不带 SWP_SHOWWINDOW：不改变可见状态（铁律 3）。"""
    pids = pids_of(target)
    if not pids:
        print('没找到进程:', target)
        return 1
    rows = [r for r in enum_windows() if r['pid'] in pids and r['title']
            and r['class'] not in IGNORE_CLASSES]
    if not rows:
        print('没有可移的主窗口')
        return 1
    main = max(rows, key=lambda x: (x['rect'][2] - x['rect'][0]) * (x['rect'][3] - x['rect'][1]))
    hwnd, rect = main['hwnd'], main['rect']
    w, h = rect[2] - rect[0], rect[3] - rect[1]
    work = primary_work_area()
    aw, ah = work.right - work.left, work.bottom - work.top
    x = work.left + max(0, (aw - w) // 2)
    y = work.top + max(0, (ah - h) // 2)
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    ok = user32.SetWindowPos(hwnd, 0, x, y, 0, 0, 0x0001 | 0x0004)  # SWP_NOSIZE | SWP_NOZORDER
    r2 = RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r2))
    print('hwnd=%s 尺寸=%dx%d 主屏工作区=%s' % (hwnd, w, h, (work.left, work.top, work.right, work.bottom)))
    print('移动前 rect=%s -> 移动后 rect=%s ok=%s' % (rect, (r2.left, r2.top, r2.right, r2.bottom), bool(ok)))
    if not main['visible']:
        print('>>> 注意：这个窗口当前是隐藏的，本命令不会把它显出来（避免内部状态短路）。')
        print('    要它出现：让用户点托盘图标，或结束进程重启。')
    return 0 if ok else 1


def cmd_list(target):
    pids = pids_of(target)
    if not pids:
        print('没找到进程:', target)
        return 1
    rows = [r for r in enum_windows() if r['pid'] in pids]
    print('进程 %s -> pid %s' % (target, sorted(pids)))
    if not rows:
        print('  该进程没有任何顶层窗口（可能还在启动，或只有后台服务）')
        return 0
    main_title = ''
    for r in sorted(rows, key=lambda x: -(x['rect'][2] - x['rect'][0])):
        if r['class'] in IGNORE_CLASSES and not r['title']:
            continue
        print('  pid=%-6s hwnd=%-8s visible=%-5s minimized=%-5s class=%-22r title=%r rect=%s'
              % (r['pid'], r['hwnd'], r['visible'], r['minimized'], r['class'], r['title'], r['rect']))
    # 结论提示
    big = [r for r in rows if r['title'] and r['class'] not in IGNORE_CLASSES]
    if big:
        main = max(big, key=lambda x: (x['rect'][2] - x['rect'][0]) * (x['rect'][3] - x['rect'][1]))
        main_title = main['title']
        if not main['visible'] and not main['minimized']:
            print('  >>> 判定: 窗口存在但被隐藏（程序认为它已隐藏）。')
            print('            让用户点托盘图标，或结束进程重启；')
            print('            不要用 Win32 强行 ShowWindow（会让「点 X」失效）。')
        elif main['minimized']:
            print('  >>> 判定: 窗口最小化了，任务栏点一下即可还原。')
        else:
            print('  >>> 判定: 窗口正常可见，标题 =', repr(main_title))
    return 0


def cmd_listall():
    for r in enum_windows():
        if r['visible'] and r['title'] and r['class'] not in IGNORE_CLASSES:
            print('pid=%-6s hwnd=%-8s class=%-22r title=%r rect=%s'
                  % (r['pid'], r['hwnd'], r['class'], r['title'], r['rect']))
    return 0


def cmd_find(kw):
    hit = 0
    for r in enum_windows():
        if kw.lower() in r['title'].lower():
            hit += 1
            print('pid=%-6s hwnd=%-8s visible=%-5s title=%r rect=%s'
                  % (r['pid'], r['hwnd'], r['visible'], r['title'], r['rect']))
    if not hit:
        print('没有窗口标题包含:', kw)
        return 1
    return 0


def cmd_closetest(target):
    pids = pids_of(target)
    if not pids:
        print('没找到进程:', target)
        return 1
    rows = [r for r in enum_windows() if r['pid'] in pids and r['title']
            and r['class'] not in IGNORE_CLASSES]
    if not rows:
        print('没有可测的主窗口')
        return 1
    main = max(rows, key=lambda x: (x['rect'][2] - x['rect'][0]) * (x['rect'][3] - x['rect'][1]))
    pid, hwnd = main['pid'], main['hwnd']
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    print('主窗口 hwnd=%s pid=%s 发WM_CLOSE前 visible=%s' % (hwnd, pid, main['visible']))
    user32.PostMessageW(hwnd, 0x0010, 0, 0)
    time.sleep(3)
    vis = bool(user32.IsWindowVisible(hwnd))
    still = alive(pid) and bool(user32.IsWindow(hwnd))
    print('3秒后 visible=%s 进程存活=%s' % (vis, still))
    if still and not vis:
        print('>>> 正常：X = 隐藏到托盘（程序按设计行为走）')
    elif still and vis:
        print('>>> 异常：窗口没关也没隐藏。多半是「强制显示」造成内部状态不一致 → 结束进程重启')
    elif not still:
        print('>>> 程序真的退出了（该软件 X = 退出）')
    return 0


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    cmd = argv[1].lower()
    if cmd == 'list' and len(argv) >= 3:
        return cmd_list(argv[2])
    if cmd == 'listall':
        return cmd_listall()
    if cmd == 'find' and len(argv) >= 3:
        return cmd_find(argv[2])
    if cmd == 'closetest' and len(argv) >= 3:
        return cmd_closetest(argv[2])
    if cmd == 'center' and len(argv) >= 3:
        return cmd_center(argv[2])
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
