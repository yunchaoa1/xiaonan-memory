# -*- coding: utf-8 -*-
"""逐格比两份考核表 xlsx：列出所有不同单元格。

用途：派生多份同一口径的考核表后，证明两张表除「标题/姓名/岗位名称」外零差异。

用法：
    uv run --with openpyxl --python 3.11 diff_kaohe_tables.py A.xlsx B.xlsx [--sheet 绩效考核表]

退出码：0 = 无差异；1 = 有差异（差异已打印）；2 = 参数/文件错。
"""
import sys

import openpyxl
from openpyxl.utils import get_column_letter

ALLOW_DIFF = ('①', '员工姓名', '员工岗位')  # 只作提示：不算失败


def dump(ws):
    out = {}
    for r in range(1, ws.max_row + 1):
        for c in range(1, ws.max_column + 1):
            v = ws.cell(r, c).value
            if v not in (None, ''):
                out['%s%d' % (get_column_letter(c), r)] = str(v)
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) < 2:
        print('need two xlsx paths')
        return 2
    sheet = '绩效考核表'
    for i, a in enumerate(sys.argv):
        if a == '--sheet' and i + 1 < len(sys.argv):
            sheet = sys.argv[i + 1]
    wa = openpyxl.load_workbook(args[0])[sheet]
    wb_ = openpyxl.load_workbook(args[1])[sheet]
    A, B = dump(wa), dump(wb_)
    diff = [k for k in A if k in B and A[k] != B[k]]
    only_a = [k for k in A if k not in B]
    only_b = [k for k in B if k not in A]
    print('cells: %d vs %d | differing: %d | only-in-A: %d | only-in-B: %d'
          % (len(A), len(B), len(diff), len(only_a), len(only_b)))
    for k in diff:
        print('[DIFF] %s' % k)
        print('   A: %s' % A[k][:120].replace('\n', ' / '))
        print('   B: %s' % B[k][:120].replace('\n', ' / '))
    for k in only_a:
        print('[ONLY-A] %s = %s' % (k, A[k][:80].replace('\n', ' / ')))
    for k in only_b:
        print('[ONLY-B] %s = %s' % (k, B[k][:80].replace('\n', ' / ')))
    if not diff and not only_a and not only_b:
        print('IDENTICAL')
        return 0
    return 1


if __name__ == '__main__':
    sys.exit(main())
