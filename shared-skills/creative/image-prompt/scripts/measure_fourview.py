# -*- coding: utf-8 -*-
"""四视图体检：切四格 + 量每格人物边界与高度占比，并把四格切开落盘供人眼复核。

用法：
    python measure_fourview.py <四视图.png> [输出目录]

看什么：
  - 四格宽度应相等（不等说明不是标准四等分，后续裁单张会错位）
  - 前三格人物高度占比应接近（全身图，通常 90%+；差太多说明某格被缩放了）
  - 第四格是半身像：人物高度占比也会很高（半身撑满），**所以高度占比看不出头重脚轻**，
    必须看切出来的 grid_4.png —— 头应占格高 25–35%，超过一半就是贴脸特写，要重出。

不要用目测百分比定四等分边界（会错 5% 以上，裁单张时把第二格带进来）。
"""
import os
import sys

import numpy as np
from PIL import Image


def measure(path, outdir=None):
    im = Image.open(path).convert("RGB")
    W, H = im.size
    a = np.asarray(im)
    print(f"画布: {W} x {H}")
    print(f"四等分每格宽: {W // 4}px\n")

    if outdir:
        os.makedirs(outdir, exist_ok=True)

    bounds = []
    for i in range(4):
        x0, x1 = W * i // 4, W * (i + 1) // 4
        sub = a[:, x0:x1]
        ink = (sub < 240).any(axis=2)
        rows = np.where(ink.any(axis=1))[0]
        if len(rows) == 0:
            print(f"格{i + 1}: 空白格（异常）")
            bounds.append(None)
            continue
        top, bot = int(rows.min()), int(rows.max())
        h = bot - top
        bounds.append((top, bot, h))
        print(
            f"格{i + 1}: x={x0}-{x1} | 人物 {top}→{bot} = {h}px "
            f"| 占画高 {h / H * 100:.1f}%"
        )
        if outdir:
            im.crop((x0, 0, x1, H)).save(os.path.join(outdir, f"grid_{i + 1}.png"))

    hs = [b[2] for b in bounds if b]
    if len(hs) >= 3:
        spread = (max(hs[:3]) - min(hs[:3])) / max(hs[:3]) * 100
        flag = "OK" if spread < 5 else "前三格高度差异过大，检查是否某格被缩放"
        print(f"\n前三格人物高度差: {spread:.1f}%  ({flag})")

    if bounds[3]:
        print(
            "\n第四格请人眼复核：头（顶到下巴）应占格高 25–35%。"
            "超过一半 = 贴脸特写，四格并排会头重脚轻，要重出。"
        )
    if outdir:
        print(f"四格已切到: {outdir}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(os.path.abspath(sys.argv[1])), "_grids"
    )
    measure(sys.argv[1], out)
