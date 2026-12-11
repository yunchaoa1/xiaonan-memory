"""快速统计目录体积（只读，不修改任何东西）。

git-bash 里的 `du -sh` 在 100GB / 10 万文件的目录上会卡死（实测 400s+ 超时）。
本脚本用 os.scandir 手工遍历，同目录 1 秒内出结果。

用法:
    python dirsize.py "D:/SDkecheng/models" "D:/SDkecheng/ComfyUI"
输出:
    D:/SDkecheng/models     113.01 GB   57 个文件  (0.0s)

注意:
    不跟随软链接（follow_symlinks=False），所以链接目标不会被重复计入。
    若两个路径一个是指向另一个的软链接，两个都会报出体积——先用 ls -ld 确认，别相加。
"""
import os
import sys
import time


def fast_size(root):
    total = 0
    files = 0
    stack = [root]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        elif e.is_file(follow_symlinks=False):
                            total += e.stat(follow_symlinks=False).st_size
                            files += 1
                    except (OSError, PermissionError):
                        pass
        except (OSError, PermissionError):
            pass
    return total, files


def main():
    targets = sys.argv[1:]
    if not targets:
        print(__doc__)
        return
    for t in targets:
        if not os.path.exists(t):
            print(f"{t:40s} 不存在")
            continue
        t0 = time.time()
        sz, n = fast_size(t)
        print(f"{t:40s} {sz / 1073741824:8.2f} GB  {n:>9,} 个文件  ({time.time() - t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
