#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""steady-a-share / metrics.py

用 fetch.py 的输出算"稳"的指标：年化、最大回撤（含峰谷日）、正收益年份占比、
最差单年、持有 N 年正收益概率、全收益与价格口径差、PE 十年分位、当前股息率。

用法:
  python metrics.py --price data/000300_price.csv --tr data/000300_tr.csv \
      --pe data/000300_pe.csv --dp data/000300_dp.json --out data/000300_metrics.json
  python metrics.py --price data/600519_bars.csv --pe data/600519_valuation.csv \
      --out data/600519_metrics.json

口径（与 08_投资研究 底稿一致）:
  年化      (末/初)^(365.25/日历天数) - 1，日频收盘
  最大回撤  日频收盘相对历史最高点的最大跌幅，同时给峰值日→谷底日→修复日
  年度收益  以每年最后一个交易日收盘 / 上一年最后一个交易日收盘 - 1
  持有期胜率 每个交易日为起点，持有满 N 个日历年（非交易日顺延），收益>0 的比例
  独立窗口  独立窗口 <2 时报"样本不足，胜率不作结论"，不再给一个百分比

起始年处理（M1）:
  fetch.py 会多取一年做 warmup，meta.params.start 是用户请求的起点；
  本脚本按这个起点裁剪指标区间，但保留 warmup 年的收盘价用来算第一年的年度收益。
"""
import argparse
import bisect
import csv
import datetime as dt
import json
import math
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def d(s):
    return dt.date.fromisoformat(str(s)[:10])


def load_bars(path):
    rows = []
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            try:
                c = float(r["close"])
            except (KeyError, TypeError, ValueError):
                continue
            if c <= 0:
                continue
            rows.append((d(r["date"]), c))
    rows.sort(key=lambda x: x[0])
    dedup = {}
    for dd, c in rows:
        dedup[dd] = c
    return sorted(dedup.items())


def load_pe(path):
    rows = []
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            try:
                v = float(r["pe"])
            except (KeyError, TypeError, ValueError):
                continue
            if v > 0:
                rows.append((d(r["date"]), v))
    rows.sort(key=lambda x: x[0])
    dedup = {}
    for dd, v in rows:
        dedup[dd] = v
    return sorted(dedup.items())


def load_meta(path):
    meta_path = os.path.splitext(path)[0] + ".json"
    if not os.path.exists(meta_path):
        return {}
    try:
        with open(meta_path, "r", encoding="utf-8") as fh:
            return (json.load(fh) or {}).get("meta") or {}
    except Exception:  # noqa: BLE001
        return {}


def load_dp(path):
    if not path:
        return None
    if path.lower().endswith(".json"):
        with open(path, "r", encoding="utf-8") as fh:
            obj = json.load(fh) or {}
        if obj.get("status") == "ok" and obj.get("snapshot"):
            s = obj["snapshot"]
            return {"pct": s.get("dp_pct"), "trade_date": s.get("trade_date"),
                    "source": (obj.get("meta") or {}).get("source"),
                    "status": "ok"}
        return {"pct": None, "trade_date": None, "status": "未核到",
                "source": (obj.get("meta") or {}).get("source"),
                "reason": obj.get("reason")}
    # CSV: date,dp
    rows = []
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            v = r.get("dp") or r.get("dp_pct")
            try:
                rows.append((d(r["date"]), float(v)))
            except (TypeError, ValueError):
                continue
    if not rows:
        return {"pct": None, "status": "未核到"}
    rows.sort()
    return {"pct": rows[-1][1], "trade_date": rows[-1][0].isoformat(),
            "source": os.path.basename(path), "status": "ok"}


def cagr(series):
    if len(series) < 2:
        return None
    days = (series[-1][0] - series[0][0]).days
    if days <= 0:
        return None
    return (series[-1][1] / series[0][1]) ** (365.25 / days) - 1


def daily_returns(series):
    out = []
    for i in range(1, len(series)):
        prev = series[i - 1][1]
        if prev > 0:
            out.append(series[i][1] / prev - 1)
    return out


def max_drawdown(series):
    peak_v, peak_d = series[0][1], series[0][0]
    best = {"mdd": 0.0, "peak": series[0][0], "trough": series[0][0]}
    for dd, v in series:
        if v > peak_v:
            peak_v, peak_d = v, dd
        dd_pct = v / peak_v - 1
        if dd_pct < best["mdd"]:
            best = {"mdd": dd_pct, "peak": peak_d, "trough": dd}
    rec = None
    if best["mdd"] < 0:
        peak_v_at = None
        for dd, v in series:
            if dd == best["peak"]:
                peak_v_at = v
            if dd > best["trough"] and peak_v_at is not None and v >= peak_v_at:
                rec = dd
                break
    best["recovery"] = rec
    return best


def year_returns(series):
    """以每年最后一个交易日收盘计算，返回 [(year, ret)]。需要上一年收盘。"""
    if not series:
        return []
    last_by_year = {}
    for dd, v in series:
        last_by_year[dd.year] = (dd, v)
    years = sorted(last_by_year)
    out = []
    for i in range(1, len(years)):
        y = years[i]
        prev_v = last_by_year[years[i - 1]][1]
        out.append((y, last_by_year[y][1] / prev_v - 1))
    return out


def add_years(dd, n):
    try:
        return dd.replace(year=dd.year + n)
    except ValueError:  # 2 月 29 日
        return dd.replace(year=dd.year + n, day=28)


def holding_stats(series, years):
    dates = [x[0] for x in series]
    vals = [x[1] for x in series]
    rets, wins = [], []
    worst = None
    for i, start_d in enumerate(dates):
        target = add_years(start_d, years)
        j = bisect.bisect_left(dates, target)
        if j >= len(dates):
            break
        r = vals[j] / vals[i] - 1
        rets.append(r)
        wins.append(r > 0)
        if worst is None or r < worst[0]:
            worst = (r, start_d, dates[j])
    if not rets:
        return None
    srt = sorted(rets)
    p10 = srt[max(0, int(round(0.10 * (len(srt) - 1))))]
    med = srt[len(srt) // 2]
    total_days = (dates[-1] - dates[0]).days
    indep = int(total_days // (years * 365.25))
    raw = round(sum(wins) / len(wins) * 100, 2)
    usable = indep >= 2
    return {
        "years": years,
        "windows": len(rets),
        "independent_windows": indep,
        "win_prob_pct": raw if usable else None,
        "win_prob_raw_pct": raw,
        "win_prob_note": None if usable else "样本不足，胜率不作结论（独立窗口 <2）",
        "confidence_note": ("仅 2 个独立窗口，置信度很低" if indep == 2
                            else (None if usable else "独立窗口 <2，胜率不作结论")),
        "median_pct": round(med * 100, 2),
        "p10_pct": round(p10 * 100, 2),
        "worst_pct": round(worst[0] * 100, 2),
        "worst_window": f"{worst[1].isoformat()}→{worst[2].isoformat()}",
        "best_pct": round(srt[-1] * 100, 2),
    }


def summarize(series, label, start_date=None):
    if len(series) < 2:
        return None
    full = series
    calc = [x for x in series if x[0] >= start_date] if start_date else series
    if len(calc) < 2:
        calc = series
    rets = daily_returns(calc)
    mean = sum(rets) / len(rets)
    var = sum((x - mean) ** 2 for x in rets) / max(1, len(rets) - 1)
    vol = math.sqrt(var) * math.sqrt(252)
    md = max_drawdown(calc)
    cg = cagr(calc)
    yrs = year_returns(full)
    if start_date:
        yrs = [(y, r) for y, r in yrs if y >= start_date.year]
    complete = [(y, r) for y, r in yrs if y < series[-1][0].year]
    pos = [1 for _, r in complete if r > 0]
    worst = min(complete, key=lambda x: x[1]) if complete else None
    best = max(complete, key=lambda x: x[1]) if complete else None
    return {
        "label": label,
        "basis": label,
        "start": calc[0][0].isoformat(),
        "end": calc[-1][0].isoformat(),
        "rows": len(calc),
        "cagr_pct": round(cg * 100, 2) if cg is not None else None,
        "mdd_pct": round(md["mdd"] * 100, 2),
        "mdd_peak": md["peak"].isoformat(),
        "mdd_trough": md["trough"].isoformat(),
        "mdd_recovery": md["recovery"].isoformat() if md["recovery"] else None,
        "vol_pct": round(vol * 100, 2),
        "calmar": round(cg / abs(md["mdd"]), 2) if cg is not None and md["mdd"] < 0 else None,
        "complete_years": len(complete),
        "positive_years": len(pos),
        "positive_year_ratio": f"{len(pos)}/{len(complete)}" if complete else None,
        "positive_year_pct": round(len(pos) / len(complete) * 100, 1) if complete else None,
        "worst_year": ({"year": worst[0], "ret_pct": round(worst[1] * 100, 2)} if worst else None),
        "best_year": ({"year": best[0], "ret_pct": round(best[1] * 100, 2)} if best else None),
        "annual_returns": [{"year": y, "ret_pct": round(r * 100, 2)} for y, r in yrs],
        "ytd_pct": (round((series[-1][1] / [v for dd, v in series if dd.year == series[-1][0].year][0] - 1) * 100, 2)
                    if any(dd.year == series[-1][0].year for dd, _ in series) else None),
    }


def pe_stats(pe_rows):
    if not pe_rows:
        return None
    last_d, last_v = pe_rows[-1]
    cutoff = add_years(last_d, -10)
    win = [(dd, v) for dd, v in pe_rows if dd >= cutoff]
    vals = sorted(v for _, v in win)
    if not vals:
        return None
    below = sum(1 for v in vals if v <= last_v)
    span_years = round((win[-1][0] - win[0][0]).days / 365.25, 2)
    full = span_years >= 9.5
    pct = round(below / len(vals) * 100, 1)
    out = {
        "last_date": last_d.isoformat(),
        "last_pe": round(last_v, 2),
        "window_rows": len(vals),
        "window_start": win[0][0].isoformat(),
        "window_years": span_years,
        "window_full_10y": full,
        "min_10y": round(vals[0], 2),
        "median_10y": round(vals[len(vals) // 2], 2),
        "max_10y": round(vals[-1], 2),
        "note": "" if full else "PE 历史不足 10 年，分位窗口按实际长度报",
    }
    if full:
        out["pct_10y"] = pct
    else:
        # 不足 10 年不许叫 pct_10y：字段改名 pct_window，并写明实际年数
        out["pct_window"] = pct
        out["pct_window_years"] = span_years
        out["pct_window_note"] = (f"PE 历史仅 {span_years} 年（<10 年），{pct}% 是 {span_years} "
                                  f"年窗口分位，不是 10 年分位")
    return out


def main():
    p = argparse.ArgumentParser(description="steady-a-share 指标计算")
    p.add_argument("--price", required=True, help="价格序列 CSV（fetch.py 输出）")
    p.add_argument("--tr", default=None, help="全收益序列 CSV（可选）")
    p.add_argument("--pe", default=None, help="PE 序列 CSV（可选）")
    p.add_argument("--dp", default=None, help="股息率 JSON（fetch.py index 的 _dp.json，可选）")
    p.add_argument("--years", default="1,3,5,10", help="持有期档位，逗号分隔")
    p.add_argument("--basis-label", default=None,
                   help="覆盖价格口径标注（默认从同名 JSON 的 meta.adjust 继承）")
    p.add_argument("--out", default=None, help="输出 JSON 路径")
    args = p.parse_args()

    price = load_bars(args.price)
    if len(price) < 30:
        raise SystemExit(f"价格序列只有 {len(price)} 行，不足以计算（不生成占位结果）")

    pmeta = load_meta(args.price)
    tmeta = load_meta(args.tr) if args.tr else {}
    inherit_warnings = list(pmeta.get("warnings") or [])

    requested_start = None
    params = pmeta.get("params") or {}
    if params.get("start"):
        try:
            requested_start = d(params["start"])
        except Exception:  # noqa: BLE001
            requested_start = None

    if args.basis_label is None:
        args.basis_label = (pmeta.get("adjust")
                            or ("price" if pmeta.get("kind") == "index_price" else None))

    price_label = args.basis_label or "price"
    result = {
        "meta": {
            "kind": "metrics",
            "price_file": os.path.abspath(args.price),
            "price_basis": price_label,
            "price_source": pmeta.get("source"),
            "price_adjust": pmeta.get("adjust"),
            "price_params": params or None,
            "price_quality": pmeta.get("quality"),
            "tr_file": os.path.abspath(args.tr) if args.tr else None,
            "tr_source": tmeta.get("source"),
            "pe_file": os.path.abspath(args.pe) if args.pe else None,
            "dp_file": os.path.abspath(args.dp) if args.dp else None,
            "warnings": inherit_warnings + list(tmeta.get("warnings") or []),
            "computed_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "convention": "日频收盘；年化按 365.25 天；年度收益按每年最后一个交易日",
            "requested_start": requested_start.isoformat() if requested_start else None,
            "data_start": price[0][0].isoformat(),
        },
        "price": summarize(price, price_label, requested_start),
    }

    tr = load_bars(args.tr) if args.tr else None
    if tr and len(tr) > 1:
        tstart = requested_start
        if tmeta.get("params", {}).get("start") and not tstart:
            try:
                tstart = d(tmeta["params"]["start"])
            except Exception:  # noqa: BLE001
                tstart = None
        result["total_return"] = summarize(tr, "total_return", tstart)
        gap = None
        if result["price"].get("cagr_pct") is not None and result["total_return"].get("cagr_pct") is not None:
            gap = result["total_return"]["cagr_pct"] - result["price"]["cagr_pct"]
        py = {y: r for y, r in year_returns(price)}
        ty = {y: r for y, r in year_returns(tr)}
        common = sorted(set(py) & set(ty))
        if requested_start:
            common = [y for y in common if y >= requested_start.year]
        yearly = [{"year": y, "gap_pp": round((ty[y] - py[y]) * 100, 2)} for y in common]
        result["total_return_gap"] = {
            "cagr_gap_pp": round(gap, 2) if gap is not None else None,
            "yearly_gap_mean_pp": round(sum(x["gap_pp"] for x in yearly) / len(yearly), 2) if yearly else None,
            "yearly": yearly,
        }

    years = [int(x) for x in str(args.years).split(",") if x.strip()]
    result["holding"] = {}
    hold_series, hold_label = ((tr, "total_return") if (tr and len(tr) > 1)
                               else (price, price_label))
    hold_start = requested_start
    # 持有期窗口从请求起点开始，避免 warmup 年把窗口悄悄拉长
    hold_calc = [x for x in hold_series if x[0] >= hold_start] if hold_start else hold_series
    if len(hold_calc) < 2:
        hold_calc = hold_series
    for n in years:
        h = holding_stats(hold_calc, n)
        if h:
            h["basis"] = hold_label
            result["holding"][str(n)] = h
    if hold_label == "total_return":
        result["holding_price"] = {}
        for n in years:
            ph = price if not requested_start else [x for x in price if x[0] >= requested_start]
            if len(ph) < 2:
                ph = price
            h = holding_stats(ph, n)
            if h:
                result["holding_price"][str(n)] = h

    if args.pe:
        result["pe"] = pe_stats(load_pe(args.pe))

    if args.dp:
        result["dividend_yield"] = load_dp(args.dp)

    # ---- 打印摘要
    pv = result["price"]
    print(f"{pv['basis']} 口径 {pv['start']}~{pv['end']}  {pv['rows']} 根"
          f"（source={pmeta.get('source')} adjust={pmeta.get('adjust')}）")
    print(f"  年化 {pv['cagr_pct']}%   最大回撤 {pv['mdd_pct']}% "
          f"({pv['mdd_peak']}→{pv['mdd_trough']}, 修复 {pv['mdd_recovery']})")
    print(f"  正收益年 {pv['positive_year_ratio']} ({pv['positive_year_pct']}%)  "
          f"最差单年 {pv['worst_year']}  波动 {pv['vol_pct']}%  Calmar {pv['calmar']}")
    if "total_return" in result:
        tv = result["total_return"]
        print(f"全收益口径 年化 {tv['cagr_pct']}%  最大回撤 {tv['mdd_pct']}%  "
              f"正收益年 {tv['positive_year_ratio']}")
        g = result["total_return_gap"]
        print(f"  全收益-价格 年化差 {g['cagr_gap_pp']}pp（逐年均值 {g['yearly_gap_mean_pp']}pp）")
    for k in sorted(result["holding"], key=int):
        h = result["holding"][k]
        low_conf = "  仅 2 个独立窗口，置信度很低" if h["independent_windows"] == 2 else ""
        if h.get("win_prob_pct") is None:
            print(f"  持有 {k} 年：胜率不作结论（独立窗口 {h['independent_windows']} <2，"
                  f"名义窗口 {h['windows']}；原始正收益比例 {h['win_prob_raw_pct']}% 仅供参考）"
                  f"  口径 {h['basis']}")
        else:
            print(f"  持有 {k} 年：胜率 {h['win_prob_pct']}%  中位 {h['median_pct']}%  "
                  f"P10 {h['p10_pct']}%  最差 {h['worst_pct']}% ({h['worst_window']})  "
                  f"窗口 {h['windows']}/独立 {h['independent_windows']}{low_conf}  口径 {h['basis']}")
    if "pe" in result:
        pe = result["pe"]
        if pe.get("window_full_10y"):
            pct_label, pct_val = "10年分位", pe.get("pct_10y")
        else:
            pct_label = f"分位（窗口仅 {pe['window_years']} 年，非10年）"
            pct_val = pe.get("pct_window")
        print(f"  PE {pe['last_pe']} ({pe['last_date']}) {pct_label} {pct_val}%  "
              f"区间 {pe['min_10y']}~{pe['max_10y']} 中位 {pe['median_10y']}"
              f"  窗口 {pe['window_start']}~{pe['last_date']}（{pe['window_years']}年）")
        if pe.get("note"):
            print(f"  ! {pe['note']}")
        if pe.get("pct_window_note"):
            print(f"  ! {pe['pct_window_note']}")
    if "dividend_yield" in result:
        dv = result["dividend_yield"]
        if dv.get("status") == "ok" and dv.get("pct") is not None:
            print(f"  股息率 {dv['pct']}%（{dv['trade_date']}，{dv.get('source')}）")
        else:
            print(f"  股息率 未核到（{dv.get('reason') or '无取数来源'}）；"
                  f"不得用全收益-价格差冒充")

    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=1)
        print(f"  -> {os.path.abspath(args.out)}")


if __name__ == "__main__":
    main()

# ----------------------------------------------------------------
# 文件路径：D:/Hermes/skills/research/steady-a-share/scripts/metrics.py
