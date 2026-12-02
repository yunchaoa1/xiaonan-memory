#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""steady-a-share / check.py

两件事：
  1) truth     三道验真 —— 经营现金流/净利润、审计意见、大股东质押与占资
  2) rebalance 再平衡偏离度 —— 目标权重 vs 当前权重，算偏离与买卖金额

用法:
  python check.py truth 600519 --out data
  python check.py rebalance --target data/target.json --holdings data/holdings.json \
      --threshold 5 --out data

原则：拿不到的数据写 "未核到"，不用行业均值、往年值或猜测补；不输出买卖建议，
只输出"偏离多少、要调多少金额"。

数据源：东方财富 F10（RPT_F10_FINANCE_MAINFINADATA / RPT_F10_FINANCE_GBALANCE /
RPT_F10_FINANCE_GINCOME / RPT_F10_FINANCE_GCASHFLOW / RPT_CSDC_LIST），免费、无需 key。
验真同时把利润表、现金流量表、资产负债表全表落 CSV，方便回查原始行。
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch import CodeError, classify_code  # noqa: E402  与 fetch.py 共用同一套代码归一

try:
    import requests  # type: ignore
except Exception:  # pragma: no cover
    requests = None

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
EM = "https://datacenter-web.eastmoney.com/api/data/v1/get"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PASS, FAIL, UNKNOWN = "pass", "fail", "未核到"
NA = "不适用"  # 指标在该标的上没有经济含义（如净利润≤0 时的 OCF/净利润）


def now_iso():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def http_json(url, headers=None, retries=3, timeout=30):
    hdrs = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "identity",
            "Referer": "https://data.eastmoney.com/"}
    if headers:
        hdrs.update(headers)
    last = None
    for attempt in range(retries):
        try:
            if requests is not None:
                r = requests.get(url, headers=hdrs, timeout=timeout)
                r.raise_for_status()
                raw = r.content
            else:
                import urllib.request
                with urllib.request.urlopen(urllib.request.Request(url, headers=hdrs),
                                            timeout=timeout) as resp:
                    raw = resp.read()
            if raw[:2] == b"\x1f\x8b":
                import gzip
                raw = gzip.decompress(raw)
            return json.loads(raw.decode("utf-8", errors="replace"))
        except Exception as exc:  # noqa: BLE001
            last = exc
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"请求失败: {url} :: {last}")


def em_report(report, code, extra="", page_size=10, sort_col="REPORT_DATE"):
    """东财 datacenter 通用取数。"""
    url = (f"{EM}?reportName={report}&columns=ALL&source=WEB&client=WEB"
           f"&pageNumber=1&pageSize={page_size}"
           f"&sortColumns={sort_col}&sortTypes=-1"
           f"&filter=(SECURITY_CODE%3D%22{code}%22){extra}")
    payload = http_json(url)
    if payload.get("code") == 9201:  # 返回数据为空：不是错误，是这家公司没有这张表
        return []
    if payload.get("code") != 0:
        raise RuntimeError(f"{report} code={payload.get('code')} msg={payload.get('message')}")
    return (payload.get("result") or {}).get("data") or []


def dump_financials(code, outdir, page_size=40):
    """把利润表 / 现金流量表 / 资产负债表全表落 CSV（S3）。

    返回 [(label, path, rows)]，失败写进 warnings 由调用方打印。
    """
    specs = [
        ("RPT_F10_FINANCE_GINCOME", "income", "利润表"),
        ("RPT_F10_FINANCE_GCASHFLOW", "cashflow", "现金流量表"),
        ("RPT_F10_FINANCE_GBALANCE", "balance", "资产负债表"),
    ]
    out, warnings = [], []
    for report, suffix, label in specs:
        try:
            rows = em_report(report, code, page_size=page_size)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"{label}({report}) 取数失败: {exc}")
            continue
        if not rows:
            warnings.append(f"{label}({report}) 返回空，未写 CSV")
            continue
        # 各期字段可能不完全一致，按出现顺序并集
        fields = []
        seen = set()
        for r in rows:
            for k in r.keys():
                if k not in seen:
                    seen.add(k)
                    fields.append(k)
        path = os.path.join(outdir, f"{code}_{suffix}.csv")
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            for r in reversed(rows):  # 时间正序，方便看趋势
                w.writerow(r)
        out.append((label, path, len(rows)))
    return out, warnings


def fnum(v):
    try:
        if v is None or v == "":
            return None
        x = float(v)
        return None if x != x else x
    except (TypeError, ValueError):
        return None


def norm_code(code):
    """归一代码：返回 (digits, secucode, market)。

    与 fetch.py 共用 classify_code：先判交易所代码段（沪 6 / 深 0,3 / 北 43,8,92），
    再判前后缀是否自相矛盾。判不出来的是『查无此码』，绝不拿它去套东财 F10 ——
    否则 999999 会被误报成『银行/保险常用另一套表』，430047 会被错标成 .SZ。
    """
    try:
        digits, market, suffix = classify_code(code)
    except CodeError as exc:
        if exc.kind == "format":
            raise SystemExit(f"代码格式错误: {code}（需要六位数字，可带 SH/SZ/BJ 前缀；"
                             f"这不是『查无此码』，是格式本身不认）")
        raise SystemExit(f"查无此码: {code} —— {exc}。交易所无此代码段，"
                         f"不要拿它去套财报模板（与格式错误不同）。")
    return digits, f"{digits}.{suffix}", market


QUOTE_API = "https://qt.gtimg.cn/q="


def http_text(url, retries=2, timeout=15):
    """GBK 文本 GET（腾讯行情快照用），失败重试后抛异常。"""
    hdrs = {"User-Agent": UA, "Referer": "https://gu.qq.com/"}
    last = None
    for attempt in range(retries):
        try:
            if requests is not None:
                r = requests.get(url, headers=hdrs, timeout=timeout)
                r.raise_for_status()
                return r.content.decode("gbk", errors="replace")
            import urllib.request
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdrs),
                                        timeout=timeout) as resp:
                return resp.read().decode("gbk", errors="replace")
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(1 + attempt)
    raise RuntimeError(f"请求失败: {url} :: {last}")


def confirm_listed(digits, market):
    """用腾讯行情快照确认标的真实存在，返回证券简称；查不到返回 None。

    快照对不存在的代码返回 `v_pv_none_match="1"`，这是"确实没有这个标的"的硬证据；
    网络/接口异常返回 "未确认"（打警告），不阻断后续 F10 验真，也不冒充"查无此码"。
    """
    try:
        txt = http_text(f"{QUOTE_API}{market}{digits}")
    except Exception as exc:  # noqa: BLE001
        print(f"  ! 行情快照不可用，跳过存在性确认: {exc}")
        return "未确认"
    m = re.search(r'v_(?:sh|sz|bj)' + digits + r'="([^"]*)"', txt)
    if not m:
        return None
    parts = m.group(1).split("~")
    if len(parts) < 3 or parts[2].strip() != digits:
        return None
    name = parts[1].strip()
    return name or "（快照无简称）"


FIN_INDUSTRY = ("银行", "保险", "证券", "多元金融", "信托")


def get_industry(code):
    """尽力取行业名；取不到返回 None（不阻断主流程）。"""
    try:
        rows = em_report("RPT_DMSK_FN_BALANCE", code, page_size=1)
        if rows:
            return (rows[0].get("INDUSTRY_NAME") or "").strip() or None
    except Exception:  # noqa: BLE001
        pass
    return None


def check_cashflow(code, years=3):
    industry = get_industry(code)
    if industry and any(k in industry for k in FIN_INDUSTRY):
        return {"status": UNKNOWN, "industry": industry,
                "reason": f"金融业（{industry}）经营现金流口径不适用，需改看拨备/不良/偿付能力，人工核"}
    try:
        rows = em_report("RPT_F10_FINANCE_MAINFINADATA", code, page_size=40)
    except Exception as exc:  # noqa: BLE001
        return {"status": UNKNOWN, "reason": f"接口失败: {exc}", "detail": []}
    annual = [r for r in rows if "年报" in str(r.get("REPORT_TYPE") or "")]
    detail, na_years = [], []
    for r in annual[:years]:
        ocf = fnum(r.get("NETCASH_OPERATE_PK"))
        np_ = fnum(r.get("PARENTNETPROFIT"))
        rd = (r.get("REPORT_DATE") or "")[:10]
        if np_ is not None and np_ <= 0:
            # 分母≤0 时 OCF/净利润 没有经济含义（亏损公司两个负数相除反而接近 1），
            # 绝不能判 pass，只能记"不适用"，并进观察名单人工看亏损原因。
            na_years.append(rd[:4])
            detail.append({
                "report_date": rd,
                "ocf_yi": round(ocf / 1e8, 2) if ocf is not None else None,
                "net_profit_yi": round(np_ / 1e8, 2),
                "ratio": None,
                "na_reason": "净利润≤0，比值无经济含义",
            })
            continue
        if ocf is None or np_ is None or np_ == 0:
            detail.append({"report_date": rd, "ocf": ocf, "net_profit": np_, "ratio": None})
            continue
        detail.append({
            "report_date": rd,
            "ocf_yi": round(ocf / 1e8, 2),
            "net_profit_yi": round(np_ / 1e8, 2),
            "ratio": round(ocf / np_, 3),
        })
    if na_years:
        return {
            "status": NA,
            "reason": (f"不适用（净利润≤0，比值无经济含义）：{len(na_years)}/{min(len(annual), years)} "
                       f"期亏损（{'、'.join(na_years)}）"),
            "na_years": na_years,
            "threshold": "近3年均值≥0.8 且无单年<0.5（仅对净利润>0 的年报有定义）",
            "detail": detail,
        }
    ratios = [x["ratio"] for x in detail if x.get("ratio") is not None]
    if len(ratios) < 2:
        return {"status": UNKNOWN, "reason": "年报样本不足 2 期", "detail": detail}
    mean = sum(ratios) / len(ratios)
    worst = min(ratios)
    status = PASS if (mean >= 0.8 and worst >= 0.5) else FAIL
    return {
        "status": status,
        "mean_ratio": round(mean, 3),
        "min_ratio": round(worst, 3),
        "threshold": "近3年均值≥0.8 且无单年<0.5",
        "detail": detail,
    }


def check_audit(code):
    try:
        rows = em_report("RPT_F10_FINANCE_GBALANCE", code, page_size=12)
    except Exception as exc:  # noqa: BLE001
        return {"status": UNKNOWN, "reason": f"接口失败: {exc}"}
    annual = [r for r in rows if "年报" in str(r.get("REPORT_TYPE") or "")]
    if not annual:
        return {"status": UNKNOWN,
                "reason": "该报表模板无年报行（银行/保险常用另一套表），去巨潮或年报 PDF 手工核"}
    for r in annual:
        op = (r.get("OPINION_TYPE") or "").strip()
        if op:
            ok = "标准无保留" in op
            return {
                "status": PASS if ok else FAIL,
                "opinion": op,
                "report_date": (r.get("REPORT_DATE") or "")[:10],
                "note": "" if ok else "非标意见：出局，不给'明年再看'",
            }
    return {"status": UNKNOWN, "reason": "年报行未带 OPINION_TYPE，需去巨潮/年报 PDF 手工核"}


def check_pledge(code):
    try:
        rows = em_report("RPT_CSDC_LIST", code, page_size=5, sort_col="TRADE_DATE")
    except Exception as exc:  # noqa: BLE001
        return {"status": UNKNOWN, "reason": f"接口失败: {exc}"}
    if not rows:
        return {"status": UNKNOWN, "reason": "中登质押序列无记录（可能未质押，也可能未收录，需手工核）"}
    r = rows[0]
    ratio = fnum(r.get("PLEDGE_RATIO"))
    if ratio is None:
        return {"status": UNKNOWN, "reason": "最新记录质押比例为空"}
    return {
        "status": PASS if ratio < 20 else FAIL,
        "pledge_ratio_pct": round(ratio, 2),
        "trade_date": (r.get("TRADE_DATE") or "")[:10],
        "threshold": "<20%",
    }


def check_tunneling(code):
    """大股东占资的代理指标：其他应收款 / 归母净资产。"""
    try:
        rows = em_report("RPT_F10_FINANCE_GBALANCE", code, page_size=12)
    except Exception as exc:  # noqa: BLE001
        return {"status": UNKNOWN, "reason": f"接口失败: {exc}"}
    annual = [r for r in rows if "年报" in str(r.get("REPORT_TYPE") or "")]
    for r in annual:
        other = fnum(r.get("TOTAL_OTHER_RECE"))
        eq = fnum(r.get("TOTAL_PARENT_EQUITY"))
        if other is None or not eq:
            continue
        pct = other / eq * 100
        return {
            "status": PASS if pct < 5 else FAIL,
            "other_receivable_yi": round(other / 1e8, 3),
            "parent_equity_yi": round(eq / 1e8, 2),
            "pct_of_equity": round(pct, 2),
            "report_date": (r.get("REPORT_DATE") or "")[:10],
            "threshold": "<5%",
            "note": "代理指标；≥5% 必须查年报'关联方资金占用'专项说明",
        }
    return {"status": UNKNOWN,
            "reason": "年报缺其他应收款/归母净资产（金融业模板不同），需人工核关联方占资"}


def cmd_truth(args):
    digits, secucode, market = norm_code(args.code)
    name = confirm_listed(digits, market)
    if name is None:
        raise SystemExit(f"查无此码: {digits}（{secucode}）在行情快照里查不到 —— "
                         f"交易所无此证券或已退市，与格式错误不同。")
    outdir = args.out
    os.makedirs(outdir, exist_ok=True)
    result = {
        "meta": {
            "kind": "truth_check", "code": digits, "secucode": secucode,
            "name": name if name != "未确认" else None,
            "source": "eastmoney F10 (MAINFINADATA / GBALANCE / CSDC_LIST)",
            "checked_at": now_iso(),
            "rule": "四项全 pass 才算通过；任一 fail 出局；未核到/不适用不得当 pass",
        },
        "cashflow_vs_profit": check_cashflow(digits, args.years),
        "audit_opinion": check_audit(digits),
        "pledge": check_pledge(digits),
        "tunneling": check_tunneling(digits),
    }
    checks = [result["cashflow_vs_profit"], result["audit_opinion"],
              result["pledge"], result["tunneling"]]
    if any(c["status"] == FAIL for c in checks):
        verdict = FAIL
    elif all(c["status"] == PASS for c in checks):
        verdict = PASS
    else:
        verdict = UNKNOWN
    result["verdict"] = verdict

    # 观察名单：不适用 / 未核到 的项要人工看，不能被结论掩盖
    watch = []
    cf = result["cashflow_vs_profit"]
    if cf["status"] == NA:
        watch.append("现金流/净利润: 净利润≤0（亏损），比值无经济含义；"
                     "改看亏损原因、经营现金净流出规模与可支撑年限，不得判 pass")
    for k, label in (("cashflow_vs_profit", "现金流/净利润"),
                     ("audit_opinion", "审计意见"),
                     ("pledge", "大股东质押"),
                     ("tunneling", "资金占用(代理)")):
        if result[k]["status"] == UNKNOWN:
            watch.append(f"{label}: 未核到（{result[k].get('reason') or '无原因'}）")
    result["watch"] = watch
    result["meta"]["verdict_rule"] = "pass/fail/未核到；不适用只进观察名单，绝不等于 pass"

    path = os.path.join(outdir, f"{digits}_truth.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1)

    names = {"cashflow_vs_profit": "现金流/净利润", "audit_opinion": "审计意见",
             "pledge": "大股东质押", "tunneling": "资金占用(代理)"}
    head = f"[truth] {digits} {secucode}" + (f" {name}" if name != "未确认" else "")
    print(head)
    for k, label in names.items():
        c = result[k]
        extra = ""
        if k == "cashflow_vs_profit" and c.get("mean_ratio") is not None:
            extra = f"均值 {c['mean_ratio']} / 最低 {c['min_ratio']}"
        elif k == "audit_opinion" and c.get("opinion"):
            extra = f"{c['opinion']} ({c.get('report_date')})"
        elif k == "pledge" and c.get("pledge_ratio_pct") is not None:
            extra = f"{c['pledge_ratio_pct']}% ({c.get('trade_date')})"
        elif k == "tunneling" and c.get("pct_of_equity") is not None:
            extra = f"其他应收/净资产 {c['pct_of_equity']}%"
        reason = c.get("reason") or c.get("note") or ""
        print(f"  {label:<10} {c['status']:<6} {extra} {reason}")
    print(f"  结论: {verdict}")
    if watch:
        print("  观察:")
        for w in watch:
            print(f"   - {w}")
    print(f"  -> {os.path.abspath(path)}")
    if verdict == UNKNOWN:
        print("  提示: 有项目未核到，按规则卡第 10–13 条逐项核对，"
              "结论与出处写进 data/truth_manual.md（硬约束见规则卡 三-1）")

    # S3：利润表 / 现金流量表 / 资产负债表全表落 CSV
    fin_rows, fin_warnings = dump_financials(digits, outdir)
    if fin_rows:
        print("[financials]")
        for label, fpath, n in fin_rows:
            print(f"  {label}: {n} 期 -> {os.path.abspath(fpath)}")
        result["financials"] = [{"label": lb, "file": os.path.abspath(fp), "rows": n}
                                for lb, fp, n in fin_rows]
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=1)
    for w in fin_warnings:
        print("  ! " + w)


def load_weights(path, key):
    with open(path, "r", encoding="utf-8") as fh:
        obj = json.load(fh)
    if not isinstance(obj, dict):
        raise SystemExit(f"{path} 必须是 JSON 对象")
    total_value = obj.get("total_value")
    if key in obj and isinstance(obj[key], dict):
        total_value = obj[key].get("total_value", total_value)
        obj = obj[key]
    weights = {}
    for k, v in obj.items():
        if k == "total_value":
            continue
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            weights[str(k)] = float(v)
    return weights, fnum(total_value)


def cmd_rebalance(args):
    target, tv_target = load_weights(args.target, "target")
    holdings, tv_hold = load_weights(args.holdings, "holdings")
    total_value = tv_hold if tv_hold is not None else (tv_target if tv_target is not None else args.total_value)
    if not target:
        raise SystemExit("目标权重为空")
    if not holdings:
        raise SystemExit("当前权重为空")
    if total_value is None:
        raise SystemExit("缺少 total_value：写进 holdings.json 或用 --total-value 传入")

    st, sh = sum(target.values()), sum(holdings.values())
    warnings = []
    if abs(st - 1.0) > 0.01:
        warnings.append(f"目标权重合计 {st:.4f}，不等于 1.0")
    if abs(sh - 1.0) > 0.01:
        warnings.append(f"当前权重合计 {sh:.4f}，不等于 1.0")

    codes = sorted(set(target) | set(holdings))
    rows, triggered = [], False
    for c in codes:
        tw = target.get(c, 0.0)
        hw = holdings.get(c, 0.0)
        drift_pp = (hw - tw) * 100
        amount = (tw - hw) * total_value
        hit = abs(drift_pp) > args.threshold + 1e-9  # 恰好等于阈值不算超过（避开浮点误差）
        triggered = triggered or hit
        rows.append({
            "code": c,
            "target_pct": round(tw * 100, 2),
            "current_pct": round(hw * 100, 2),
            "drift_pp": round(drift_pp, 2),
            # 字段名只描述"到目标还差多少钱"，不写成交易指令
            "amount_to_target": round(amount, 2),
            "direction": ("below" if drift_pp < 0 else "above" if drift_pp > 0 else "on_target"),
            "exceeds_threshold": hit,
        })

    result = {
        "meta": {
            "kind": "rebalance_check", "checked_at": now_iso(),
            "target_file": os.path.abspath(args.target),
            "holdings_file": os.path.abspath(args.holdings),
            "total_value": total_value, "threshold_pp": args.threshold,
            "warnings": warnings,
            "note": "只算偏离与金额，不构成买卖建议；执行前核对份额、费用与税费",
        },
        "triggered": triggered,
        "rows": rows,
    }
    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, "rebalance.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1)

    print(f"[rebalance] 总市值 {total_value:,.0f}  阈值 {args.threshold}pp  "
          f"{'超过阈值' if triggered else '未超过阈值'}")
    print(f"  {'代码':<10}{'目标%':>8}{'当前%':>8}{'偏离pp':>9}{'距目标金额':>14}  方向")
    for r in rows:
        print(f"  {r['code']:<10}{r['target_pct']:>8.2f}{r['current_pct']:>8.2f}"
              f"{r['drift_pp']:>9.2f}{r['amount_to_target']:>14,.0f}  {r['direction']}")
    for w in warnings:
        print("  ! " + w)
    print(f"  -> {os.path.abspath(path)}")


def main():
    p = argparse.ArgumentParser(description="steady-a-share 验真与再平衡检查")
    sub = p.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("truth", help="三道验真")
    t.add_argument("code")
    t.add_argument("--years", type=int, default=3, help="现金流比值取最近几个年报")
    t.add_argument("--out", default="data")
    t.set_defaults(func=cmd_truth)

    r = sub.add_parser("rebalance", help="再平衡偏离度")
    r.add_argument("--target", required=True)
    r.add_argument("--holdings", required=True)
    r.add_argument("--threshold", type=float, default=5.0, help="偏离阈值（百分点）")
    r.add_argument("--total-value", type=float, default=None)
    r.add_argument("--out", default="data")
    r.set_defaults(func=cmd_rebalance)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

# ----------------------------------------------------------------
# 文件路径：D:/Hermes/skills/research/steady-a-share/scripts/check.py
