#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""steady-a-share / fetch.py

取 A 股个股与指数数据，落 JSON + CSV 到指定目录。

用法:
  python fetch.py stock 600519 --start 2015-01-01 --adjust hfq --out data
  python fetch.py index 000300 --start 2005-01-01 --out data
  python fetch.py dividends 600519 --out data
  python fetch.py valuation 600519 --start 2015-01-01 --out data
  python fetch.py pe 000922 --start 2016-01-01 --out data

数据源（全部免费、无需注册）:
  个股日线  腾讯 fqkline（qfq/hfq，单次 640 根，按年分段）
            → 雪球 kline（before=前复权 / after=后复权，第二复权源）
            → 新浪（仅不复权，且只用于 --adjust none）
  交易日历  中证 000300 index-perf（覆盖率校验用）
  个股估值  雪球 kline 的 pe/pb 列 → 东财 RPT_VALUEANALYSIS_DET（2018 起）
  指数行情  中证指数官网 index-perf（价格与全收益各一套代码）
  指数 PE   中证指数官网 indexCsiDsPe（字段名 peg，值是市盈率）
  指数股息率 中证指数官网 data-service/indexValuation（每日估值表，dp 字段）
  分红      东方财富 RPT_SHAREBONUS_DET
  现价      腾讯 qt.gtimg.cn（GBK，~ 分隔）

硬规矩:
  - 复权数据覆盖率 <90% 时非零退出，不静默降级到不复权。
  - 长周期（>2 年）拒绝 --adjust none。
  - 取不到的数据写 \"未核到\"，不估算、不用全收益-价格差冒充股息率。

依赖: Python 3.9+ 标准库；有 requests 时优先使用，没有则用 urllib。
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    import requests  # type: ignore
except Exception:  # pragma: no cover
    requests = None

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
TZ8 = dt.timezone(dt.timedelta(hours=8))

TR_MAP = {
    "000300": "H00300", "000905": "H00905", "000985": "H00985",
    "000922": "H00922", "930955": "H20955", "000852": "H00852",
    "000016": "H00016", "000688": "H00688", "000932": "H00932",
    "H00300": "H00300", "H00922": "H00922", "H20955": "H20955",
}

# 中证每日估值表（data-service/indexValuation）只覆盖这 8 只主要指数。
CSI_VALUATION_NAMES = {
    "000001": "上证指数", "000010": "上证180", "000016": "上证50",
    "000300": "沪深300", "000009": "上证380", "000015": "红利指数",
    "000922": "中证红利", "000905": "中证500",
}

EM = "https://datacenter-web.eastmoney.com/api/data/v1/get"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


# ---------------------------------------------------------------- 基础工具

def now_iso():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def http_get(url, headers=None, retries=3, timeout=25):
    """GET 并返回 bytes；带指数退避重试。"""
    hdrs = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "identity"}
    if headers:
        hdrs.update(headers)
    last = None
    for attempt in range(retries):
        try:
            if requests is not None:
                r = requests.get(url, headers=hdrs, timeout=timeout)
                r.raise_for_status()
                return r.content
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as exc:  # noqa: BLE001
            last = exc
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"请求失败({retries}次): {url} :: {last}")


def http_text(url, headers=None, retries=3, timeout=25, encoding="utf-8"):
    raw = http_get(url, headers=headers, retries=retries, timeout=timeout)
    if raw[:2] == b"\x1f\x8b":
        import gzip
        raw = gzip.decompress(raw)
    return raw.decode(encoding, errors="replace")


def parse_date(s):
    s = str(s).strip()
    for fmt in ("%Y-%m-%d", "%Y%m%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return dt.datetime.strptime(s[:len(fmt) + 2].strip(), fmt).date()
        except ValueError:
            continue
    raise ValueError(f"无法解析日期: {s}")


def fnum(v):
    try:
        if v is None or v == "":
            return None
        x = float(v)
        if x != x:  # NaN
            return None
        return x
    except (TypeError, ValueError):
        return None


def ensure_dir(path):
    os.makedirs(path, exist_ok=True)
    return path


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)


def minus_year(d, n=1):
    try:
        return d.replace(year=d.year - n)
    except ValueError:
        return d.replace(year=d.year - n, day=28)


class CodeError(Exception):
    """代码不合法。kind='format' 表示不是六位数字/前缀不认；kind='unknown' 表示
    格式对但代码段不属于任何交易所（这类是『查无此码』，不是格式错）。"""

    def __init__(self, kind, digits, message):
        super().__init__(message)
        self.kind = kind
        self.digits = digits


# 北交所/新三板代码段在行情/资料里统一记 .NQ（东财内部 secid 用 0.xxxxxx）。
MARKET_SUFFIX = {"sh": "SH", "sz": "SZ", "bj": "NQ"}


def classify_code(code):
    """全技能共用的代码归一：返回 (digits, market, suffix)。

    market ∈ {'sh','sz','bj'}，suffix ∈ {'SH','SZ','NQ'}。
    先判交易所代码段，再判前后缀是否自相矛盾；判不出来的抛 CodeError(kind='unknown')，
    即『查无此码』，不要拿它去套任何一张表（否则 999999 会被误报成银行/保险模板）。
    """
    raw = str(code).strip().upper()
    m = re.match(r"^(?:(SH|SZ|BJ|NQ)\.?)?\s*(\d{6})(?:\.(SH|SZ|BJ|NQ))?$", raw)
    if not m:
        raise CodeError("format", str(code).strip(),
                        f"{code} 不是六位数字（可带 SH/SZ/BJ 前缀或 .SH/.SZ/.NQ 后缀）")
    prefix, digits, suffix_in = m.group(1), m.group(2), m.group(3)
    if prefix and suffix_in and prefix != suffix_in:
        raise CodeError("unknown", digits, f"{raw} 前后缀自相矛盾（{prefix} 与 .{suffix_in}）")
    prefix = prefix or suffix_in
    if not prefix:
        if digits[0] == "6":
            market = "sh"
        elif digits[0] in "03":
            market = "sz"
        elif digits[0] in "48" or digits.startswith("92"):
            market = "bj"
        else:
            raise CodeError(
                "unknown", digits,
                f"{digits} 不属于任何交易所代码段（沪 6xxxxx / 深 00xxxx,30xxxx / "
                f"北 43xxxx,8xxxxx,92xxxx）")
    else:
        if digits[0] == "6":
            market = "sh"
        elif digits[0] in "03":
            market = "sz"
        elif digits[0] in "48" or digits.startswith("92"):
            market = "bj"
        else:
            raise CodeError(
                "unknown", digits,
                f"{digits} 不属于任何交易所代码段（沪 6xxxxx / 深 00xxxx,30xxxx / "
                f"北 43xxxx,8xxxxx,92xxxx），与所写 {prefix} 也对不上")
        if {"SH": "sh", "SZ": "sz", "BJ": "bj", "NQ": "bj"}[prefix] != market:
            raise CodeError("unknown", digits,
                            f"{raw} 交易所标记与代码段不符（{digits} 应属 .{MARKET_SUFFIX[market]}）")
    return digits, market, MARKET_SUFFIX[market]


def norm_stock(code):
    """600519 -> sh600519 ; 000001 -> sz000001。格式错 / 北交所要分开报。"""
    try:
        digits, market, _suffix = classify_code(code)
    except CodeError as exc:
        if exc.kind == "format":
            raise SystemExit(
                f"代码格式不支持: {code}（需要六位数字，可带 sh/sz 前缀；"
                f"这不是『查无此码』，是格式本身不认）")
        raise SystemExit(
            f"代码格式不支持: {exc.digits} 首位不在 0/3/6 内，无法判断交易所")
    if market == "bj":
        raise SystemExit(
            f"代码格式不支持: {digits} 是北交所代码，腾讯/雪球/新浪均不覆盖，"
            f"请改用指数或手工取数")
    return market + digits


def norm_index(code):
    code = str(code).strip().upper()
    if not re.match(r"^(H?\d{6})$", code):
        raise SystemExit(f"指数代码格式不支持: {code}（需要六位数字，可带 H 前缀）")
    bare = code[1:] if code.startswith("H") else code
    if bare.startswith("399"):
        raise SystemExit(
            f"指数代码格式不支持: {code} 是国证/深证指数（399xxx），"
            f"中证指数接口不覆盖，本技能取不到；请换中证系列指数或手工取数")
    return code


def period_chunks(start, end):
    """按自然年切段，保证每段不超过腾讯 640 根上限。"""
    cur = dt.date(start.year, 1, 1)
    while cur <= end:
        seg_end = min(dt.date(cur.year, 12, 31), end)
        yield max(cur, start), seg_end
        cur = dt.date(cur.year + 1, 1, 1)


# ---------------------------------------------------------------- 个股日线

class SourceUnreachable(RuntimeError):
    """数据源没应答（网络/代理/限流/服务异常）。与『标的确实没有数据』严格区分：
    这类失败绝不能被上层判成『查无此码』，也不能当成空结果继续算。"""


def brief(text, limit=150):
    """把异常文本压成一行，避免把 requests 的长栈塞进用户可见报错。"""
    s = " ".join(str(text).split())
    return s if len(s) <= limit else s[:limit] + "…"


TENCENT_HOSTS = [
    "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=",
    "https://ifzq.gtimg.cn/appstock/app/fqkline/get?param=",
]


def tencent_kline(symbol, start, end, adjust="qfq"):
    """腾讯前/后复权日线，按年分段拼接。某域名连续失败两次即停用，切备用域名。

    全部段都失败且没有任何一次拿到正常应答时，抛 SourceUnreachable（网络/服务异常），
    不再返回空列表让上层误判成『查无此码』。
    """
    rows, warns = [], []
    fails = {h: 0 for h in TENCENT_HOSTS}
    dead = set()
    ok_segments, errors = 0, []
    for seg_start, seg_end in period_chunks(start, end):
        param = f"{symbol},day,{seg_start.isoformat()},{seg_end.isoformat()},640,{adjust}"
        payload, seg_err = None, []
        for host in [h for h in TENCENT_HOSTS if h not in dead]:
            try:
                txt = http_text(host + param, retries=2, timeout=20)
                payload = json.loads(txt)
            except Exception as exc:  # noqa: BLE001
                fails[host] = fails.get(host, 0) + 1
                seg_err.append(f"{host.split('/')[2]}: {exc}")
                if fails[host] >= 2:
                    dead.add(host)
                continue
            if payload.get("code") == 0:
                fails[host] = 0
                break
            fails[host] = fails.get(host, 0) + 1
            seg_err.append(f"{host.split('/')[2]}: code={payload.get('code')} "
                           f"msg={payload.get('msg')}")
            if fails[host] >= 2:
                dead.add(host)
            payload = None
        time.sleep(0.15)
        if not payload:
            if seg_err:
                warns.append(f"腾讯 {seg_start}~{seg_end} 全部域名失败: {seg_err[-1]}")
                errors.append(seg_err[-1])
            continue
        ok_segments += 1
        node = (payload.get("data") or {}).get(symbol) or {}
        if adjust == "qfq":
            arr = node.get("qfqday") or node.get("day")
        elif adjust == "hfq":
            arr = node.get("hfqday") or node.get("day")
        else:
            arr = node.get("day")
        arr = arr or []
        for item in arr:
            if len(item) < 6:
                continue
            d = parse_date(item[0])
            if d < seg_start or d > seg_end:
                continue
            rows.append({
                "date": d.isoformat(),
                "open": fnum(item[1]), "close": fnum(item[2]),
                "high": fnum(item[3]), "low": fnum(item[4]),
                "volume": fnum(item[5]),
            })
        if len(arr) >= 640:
            warns.append(f"腾讯 {seg_start.year} 段返回 640 根，可能被截断，已按年切分仍触顶")
    if dead:
        warns.append("腾讯域名连续失败已停用: " + ", ".join(sorted(h.split("/")[2] for h in dead)))
    if not rows and ok_segments == 0 and errors:
        raise SourceUnreachable(f"腾讯全部域名无正常应答（最后一次: {errors[-1]}）")
    dedup = {}
    for r in rows:
        dedup[r["date"]] = r
    return [dedup[k] for k in sorted(dedup)], warns


class Xueqiu:
    """雪球 kline。首次请求前访问首页拿 cookie；有 requests 用 Session，
    没有则用 urllib + CookieJar。"""

    def __init__(self):
        self._sess = None
        self._opener = None

    def get_text(self, url):
        if requests is not None:
            if self._sess is None:
                self._sess = requests.Session()
                self._sess.headers.update({"User-Agent": UA})
                self._sess.get("https://xueqiu.com/", timeout=25)
            r = self._sess.get(url, timeout=25)
            r.raise_for_status()
            return r.text
        if self._opener is None:
            import http.cookiejar
            cj = http.cookiejar.CookieJar()
            self._opener = urllib.request.build_opener(
                urllib.request.HTTPCookieProcessor(cj))
            self._opener.open(urllib.request.Request(
                "https://xueqiu.com/", headers={"User-Agent": UA}), timeout=25).read()
        with self._opener.open(urllib.request.Request(
                url, headers={"User-Agent": UA}), timeout=25) as resp:
            return resp.read().decode("utf-8", errors="replace")


XQ = Xueqiu()


def xueqiu_kline(symbol, start, end, adjust="qfq", with_valuation=True):
    """雪球复权日线，向前翻页。返回 (rows, warns)。"""
    typ = {"qfq": "before", "hfq": "after", "none": "normal"}[adjust]
    ind = "kline,pe,pb" if with_valuation else "kline"
    sym = symbol.upper()
    rows, warns = [], []
    cursor = int(dt.datetime.combine(end + dt.timedelta(days=1),
                                     dt.time(0, 0), tzinfo=TZ8).timestamp() * 1000)
    start_ms = int(dt.datetime.combine(start, dt.time(0, 0),
                                      tzinfo=TZ8).timestamp() * 1000)
    for page in range(40):
        url = ("https://stock.xueqiu.com/v5/stock/chart/kline.json"
               f"?symbol={sym}&begin={cursor}&period=day&type={typ}"
               f"&count=-800&indicator={ind}")
        try:
            payload = json.loads(XQ.get_text(url))
        except Exception as exc:  # noqa: BLE001
            if not rows:
                # 一根都没拿到：是网络/服务失败，不是"这个标的没有日线"
                raise SourceUnreachable(f"雪球无应答: {exc}") from exc
            warns.append(f"雪球第 {page + 1} 页失败: {exc}")
            break
        data = payload.get("data") or {}
        cols = data.get("column") or []
        items = data.get("item") or []
        if not items:
            break
        idx = {c: i for i, c in enumerate(cols)}
        for it in items:
            try:
                d = dt.datetime.fromtimestamp(it[idx["timestamp"]] / 1000.0, tz=TZ8).date()
            except Exception:  # noqa: BLE001
                continue
            rows.append({
                "date": d.isoformat(),
                "open": fnum(it[idx["open"]]), "close": fnum(it[idx["close"]]),
                "high": fnum(it[idx["high"]]), "low": fnum(it[idx["low"]]),
                "volume": fnum(it[idx["volume"]]),
                "pe": fnum(it[idx["pe"]]) if "pe" in idx else None,
                "pb": fnum(it[idx["pb"]]) if "pb" in idx else None,
            })
        oldest = min(it[idx["timestamp"]] for it in items)
        if oldest <= start_ms:
            break
        cursor = oldest - 86400000
        time.sleep(0.2)
    dedup = {}
    for r in rows:
        dedup[r["date"]] = r
    out = [dedup[k] for k in sorted(dedup) if start.isoformat() <= k <= end.isoformat()]
    return out, warns


def sina_kline(symbol, count=1023):
    url = ("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
           f"CN_MarketData.getKLineData?symbol={symbol}&scale=240&ma=no&datalen={count}")
    txt = http_text(url, retries=3)
    arr = json.loads(txt)
    return [{
        "date": parse_date(it["day"]).isoformat(),
        "open": fnum(it.get("open")), "close": fnum(it.get("close")),
        "high": fnum(it.get("high")), "low": fnum(it.get("low")),
        "volume": fnum(it.get("volume")),
    } for it in arr]


def csindex_perf(code, start, end):
    url = ("https://www.csindex.com.cn/csindex-home/perf/index-perf"
           f"?indexCode={code}&startDate={start.strftime('%Y%m%d')}&endDate={end.strftime('%Y%m%d')}")
    txt = http_text(url, headers={"Referer": "https://www.csindex.com.cn/"}, retries=3, timeout=40)
    payload = json.loads(txt)
    if str(payload.get("code")) != "200":
        raise RuntimeError(f"中证返回 code={payload.get('code')} msg={payload.get('msg')}")
    rows = []
    for it in payload.get("data") or []:
        d = parse_date(it["tradeDate"])
        rows.append({
            "date": d.isoformat(),
            "open": fnum(it.get("open")), "high": fnum(it.get("high")),
            "low": fnum(it.get("low")), "close": fnum(it.get("close")),
            "pct": fnum(it.get("changePct")),
            "amount_yi": fnum(it.get("tradingValue")),
            "pe": fnum(it.get("peg")),
        })
    rows.sort(key=lambda r: r["date"])
    # 中证 index-perf 会在 startDate 当天补一根"与前一日完全相同"的行
    # （2004-01-01 是休市日也返回 1204.61/0.83）。只在首两根完全相同时去掉首根。
    if len(rows) >= 2 and rows[0]["close"] == rows[1]["close"] and rows[0]["pct"] == rows[1]["pct"]:
        rows = rows[1:]
    return rows


def trading_calendar(start, end):
    """交易日历：优先中证 000300，失败时用雪球 SH000300。返回 (set, source)。"""
    try:
        rows = csindex_perf("000300", start, end)
        if rows:
            return {r["date"] for r in rows}, "csindex 000300"
    except Exception:  # noqa: BLE001
        pass
    try:
        rows, _ = xueqiu_kline("SH000300", start, end, "none", with_valuation=False)
    except SourceUnreachable as exc:
        raise SystemExit(f"取不到交易日历：雪球不可达（{exc}），无法校验覆盖率，停止。"
                         f"这是网络/服务异常，稍后重试")
    if rows:
        return {r["date"] for r in rows}, "xueqiu SH000300"
    raise SystemExit(
        "取不到交易日历（中证 000300 与雪球 SH000300 都失败），无法校验覆盖率，停止")


def listing_date(symbol):
    """上市日：雪球 quote 的 issue_date（毫秒时间戳，发行日）；取不到返回 None（不编）。"""
    try:
        txt = XQ.get_text("https://stock.xueqiu.com/v5/stock/quote.json"
                          f"?symbol={symbol.upper()}&extend=detail")
        q = (json.loads(txt).get("data") or {}).get("quote") or {}
        v = q.get("issue_date") or q.get("listed_date")
        if isinstance(v, (int, float)):
            return dt.datetime.fromtimestamp(v / 1000.0, tz=TZ8).date()
        if v:
            return parse_date(v)
    except Exception:  # noqa: BLE001
        pass
    return None


def cmd_stock(args):
    outdir = ensure_dir(args.out)
    symbol = norm_stock(args.code)
    digits = symbol[2:]
    end = parse_date(args.end) if args.end else dt.date.today()
    requested_start = parse_date(args.start) if args.start else dt.date(2005, 1, 1)
    if requested_start >= end:
        raise SystemExit("--start 必须早于 --end")

    explicit_adjust = args.adjust is not None
    adjust = args.adjust or "qfq"
    if adjust == "none" and (end - requested_start).days > 730:
        raise SystemExit(
            f"拒绝 --adjust none：{requested_start}~{end} 超过 2 年，不复权数据"
            f"会把分红/送转当成价格下跌，长周期年化与回撤全部失真。请用 --adjust qfq/hfq")

    # 多取一年：让 metrics 能算到请求起始年的年度收益（M1）
    warm_start = minus_year(requested_start, 1)

    warnings, source, rows = [], None, []
    xq_n, xq_ok = 0, False
    net_errors = []  # 数据源没应答（网络/限流）——绝不能当成"查无此码"
    if adjust in ("qfq", "hfq"):
        try:
            rows, warns = tencent_kline(symbol, warm_start, end, adjust)
            warnings.extend(warns)
            if rows:
                source = "tencent_fqkline"
        except SourceUnreachable as exc:
            net_errors.append(f"腾讯: {exc}")
            warnings.append(f"腾讯不可达: {exc}")
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"腾讯整体失败: {exc}")
        if len(rows) < 20:
            warnings.append(f"腾讯仅 {len(rows)} 根，改用第二复权源雪球")
            try:
                rows2, warns2 = xueqiu_kline(symbol, warm_start, end, adjust)
                warnings.extend(warns2)
                xq_ok, xq_n = True, len(rows2)
                if len(rows2) > len(rows):
                    rows, source = rows2, "xueqiu_kline"
            except SourceUnreachable as exc:
                net_errors.append(f"雪球: {exc}")
                warnings.append(f"雪球不可达: {exc}")
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"雪球复权源失败: {exc}")
        if len(rows) < 20:
            if xq_ok and xq_n == 0:
                raise SystemExit(
                    f"查无此码: {digits} 在雪球返回 0 根日线、腾讯也取不到；"
                    f"交易所无此证券或已退市。请核对代码后再试（与格式错误不同）。")
            if net_errors:
                raise SystemExit(
                    f"数据源不可达（网络或限流），本次未能取数，不是查无此码：{symbol}。\n"
                    f"  已失败: {'; '.join(brief(x) for x in net_errors)}\n"
                    f"  处理：检查网络/代理后重试；不要据此判断该代码不存在或已退市。")
            raise SystemExit(
                f"两个复权源（腾讯 / 雪球）都取不到 {symbol} 的 {adjust} 日线；"
                f"拒绝降级到不复权（会静默改变口径）。已取 {len(rows)} 根。\n"
                f"  最近错误: {warnings[-1] if warnings else '无'}")
    else:
        try:
            rows, warns = tencent_kline(symbol, warm_start, end, "none")
            warnings.extend(warns)
            if rows:
                source = "tencent_fqkline"
        except SourceUnreachable as exc:
            net_errors.append(f"腾讯: {exc}")
            warnings.append(f"腾讯不可达: {exc}")
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"腾讯整体失败: {exc}")
        if len(rows) < 20:
            warnings.append("腾讯不复权失败，降级新浪（约最近 1023 根）")
            try:
                rows = sina_kline(symbol, 1023)
                source = "sina_kline"
            except Exception as exc:  # noqa: BLE001
                if net_errors:
                    raise SystemExit(
                        f"数据源不可达（网络或限流），本次未能取数，不是查无此码：{symbol}。\n"
                        f"  已失败: {'; '.join(brief(x) for x in net_errors)}; 新浪: {brief(exc)}\n"
                        f"  处理：检查网络/代理后重试；不要据此判断该代码不存在或已退市。")
                raise SystemExit(f"腾讯与新浪都失败: {exc}")

    raw_rows = rows
    rows = [r for r in rows if warm_start.isoformat() <= r["date"] <= end.isoformat()]
    if not rows:
        if raw_rows:
            raise SystemExit(
                f"数据源不覆盖请求区间，停止：{source} 实取 {len(raw_rows)} 根"
                f"（{raw_rows[0]['date']}~{raw_rows[-1]['date']}），"
                f"请求 {warm_start}~{end} 落在区间外。这是截断，不是『查无此码』。")
        raise SystemExit(
            f"查无此码: {digits} 在两个数据源都没有任何日线；"
            f"交易所无此证券或已退市（这与『格式错误』是两回事）")

    # 前复权负价格：显式指定 qfq 时直接拒绝，让用户改 hfq
    bad = [r for r in rows if not r["close"] or r["close"] <= 0]
    if adjust == "qfq" and bad:
        ratio = len(bad) / len(rows)
        if explicit_adjust:
            raise SystemExit(
                f"前复权有 {len(bad)}/{len(rows)} 根（{ratio:.1%}）收盘价 ≤0"
                f"（长期高分红标的的复权缺陷）。请改用 --adjust hfq；后复权收益率口径不变。")
        warnings.append(f"前复权 {ratio:.1%} 根为非正价格，改用后复权(hfq)重取"
                        f"（收益率口径不变，绝对价位不可直接引用）")
        try:
            rows_h, warns_h = xueqiu_kline(symbol, warm_start, end, "hfq")
            warnings.extend(warns_h)
            bad_h = sum(1 for r in rows_h if not r["close"] or r["close"] <= 0)
            if rows_h and bad_h == 0:
                rows, adjust, source = rows_h, "hfq", "xueqiu_kline"
            else:
                raise SystemExit("前复权为负且后复权重取失败/仍有非正价，停止（不拿负价格算收益）")
        except SystemExit:
            raise
        except Exception as exc:  # noqa: BLE001
            raise SystemExit(f"前复权为负，后复权重取失败: {exc}")

    # ---- 覆盖率校验（F1：实际根数 < 应有交易日 90% 必须非零退出）
    ld = listing_date(symbol)
    eff_start = max(requested_start, ld) if ld else requested_start
    cal, cal_src = trading_calendar(eff_start, end)
    expected = len(cal)
    actual_rows = [r for r in rows if r["date"] >= eff_start.isoformat()]
    coverage = (len(actual_rows) / expected) if expected else 0.0
    # 腾讯"部分年份成功、部分年份 501"时，先让雪球补一次，再决定是否退出
    if expected and coverage < 0.90 and source != "xueqiu_kline" and adjust in ("qfq", "hfq"):
        try:
            rows2, warns2 = xueqiu_kline(symbol, warm_start, end, adjust)
            warnings.extend(warns2)
            actual2 = [r for r in rows2 if r["date"] >= eff_start.isoformat()]
            cov2 = len(actual2) / expected
            bad2 = sum(1 for r in rows2 if not r["close"] or r["close"] <= 0)
            if cov2 > coverage and bad2 == 0:
                warnings.append(
                    f"腾讯覆盖率仅 {coverage:.1%}，改用雪球 {cov2:.1%}（{len(actual2)}/{expected}）")
                rows, source, coverage, actual_rows = rows2, "xueqiu_kline", cov2, actual2
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"覆盖率不足后雪球补取失败: {exc}")
    if expected and coverage < 0.90:
        first = actual_rows[0]["date"] if actual_rows else "无"
        raise SystemExit(
            f"覆盖率不足，停止：请求 {requested_start}~{end}，应有 {expected} 个交易日，"
            f"实取 {len(actual_rows)} 根（{coverage:.1%} < 90%），首根 {first}。\n"
            f"  数据源 {source} adjust={adjust} 已截断，拒绝用残段算年化/胜率。\n"
            f"  最近告警: {warnings[-1] if warnings else '无'}")

    bad = [r for r in rows if not r["close"] or r["close"] <= 0]
    if bad:
        warnings.append(f"{len(bad)} 根收盘价非正，metrics 会剔除")

    base = os.path.join(outdir, digits)
    write_csv(base + "_bars.csv", rows, ["date", "open", "high", "low", "close", "volume"])
    write_json(base + "_bars.json", {
        "meta": {
            "kind": "stock_bars", "code": digits, "symbol": symbol,
            "source": source, "adjust": adjust,
            "start": rows[0]["date"], "end": rows[-1]["date"], "rows": len(rows),
            "fetched_at": now_iso(), "warnings": warnings,
            "params": {"start": requested_start.isoformat(), "end": end.isoformat(),
                       "warmup_start": warm_start.isoformat(), "adjust": adjust},
            "quality": {
                "listing_date": ld.isoformat() if ld else None,
                "calendar_source": cal_src,
                "expected_trading_days": expected,
                "actual_rows_in_window": len(actual_rows),
                "coverage_pct": round(coverage * 100, 2),
                "coverage_gate_pct": 90,
            },
        },
        "bars": rows,
    })
    print(f"[stock] {digits} {len(rows)} 根 {rows[0]['date']}~{rows[-1]['date']} "
          f"source={source} adjust={adjust}")
    print(f"  覆盖率 {coverage:.1%}（{len(actual_rows)}/{expected} 交易日，日历 {cal_src}）")
    for w in warnings:
        print("  ! " + w)
    print(f"  -> {base}_bars.csv / {base}_bars.json")

    # ---- 个股 PE/PB（S1）：优先雪球 pe/pb 列，其次东财估值分析（2018 起）
    try:
        val_rows, val_src, val_note = stock_valuation(symbol, rows, requested_start, end)
        if val_rows:
            write_csv(base + "_valuation.csv", val_rows, ["date", "pe", "pb", "close"])
            write_json(base + "_valuation.json", {
                "meta": {"kind": "stock_valuation", "code": digits, "source": val_src,
                         "note": val_note, "start": val_rows[0]["date"],
                         "end": val_rows[-1]["date"], "rows": len(val_rows),
                         "fetched_at": now_iso()},
                "rows": val_rows,
            })
            print(f"[valuation] {digits} {len(val_rows)} 根 {val_rows[0]['date']}~"
                  f"{val_rows[-1]['date']} source={val_src}")
            if val_note:
                print(f"  ! {val_note}")
        else:
            print(f"[valuation] {digits} 未核到：{val_note}")
    except Exception as exc:  # noqa: BLE001
        print(f"  ! 个股 PE/PB 未核到: {exc}")


def stock_valuation(symbol, bar_rows=None, start=None, end=None, try_xueqiu=True):
    """个股 PE/PB 日序列。返回 (rows, source, note)。"""
    if bar_rows:
        vr = [{"date": r["date"], "pe": r.get("pe"), "pb": r.get("pb"),
               "close": r.get("close")} for r in bar_rows
              if r.get("pe") is not None or r.get("pb") is not None]
        if vr:
            return vr, "xueqiu_kline pe/pb", ""
    # 腾讯日线不带 pe/pb：单独向雪球要一次估值序列（保证 10 年分位有数据）
    if try_xueqiu and start is not None and end is not None:
        try:
            xr, _ = xueqiu_kline(symbol, start, end, "qfq")
            vr = [{"date": r["date"], "pe": r["pe"], "pb": r["pb"], "close": r["close"]}
                  for r in xr if r.get("pe") is not None or r.get("pb") is not None]
            if vr:
                return vr, "xueqiu_kline pe/pb", ""
        except Exception:  # noqa: BLE001
            pass
    if start is None:
        start = dt.date(2018, 1, 1)
    if end is None:
        end = dt.date.today()
    rows, page, pages = [], 1, 1
    while page <= pages and page <= 20:
        url = (EM + "?reportName=RPT_VALUEANALYSIS_DET&columns=ALL&source=WEB&client=WEB"
               f"&pageNumber={page}&pageSize=1000&sortColumns=TRADE_DATE&sortTypes=-1"
               f"&filter=(SECURITY_CODE%3D%22{symbol[2:]}%22)")
        payload = json.loads(http_text(url, headers={"Referer": "https://data.eastmoney.com/"},
                                       retries=2))
        res = payload.get("result") or {}
        pages = int(res.get("pages") or 0)
        data = res.get("data") or []
        if not data:
            break
        for it in data:
            d = parse_date(it.get("TRADE_DATE"))
            if d < start or d > end:
                continue
            rows.append({"date": d.isoformat(), "pe": fnum(it.get("PE_TTM")),
                         "pb": fnum(it.get("PB_MRQ")), "close": fnum(it.get("CLOSE_PRICE"))})
        page += 1
        time.sleep(1.0)
    rows.sort(key=lambda r: r["date"])
    note = ""
    if rows and start.isoformat() < rows[0]["date"]:
        note = (f"东财估值分析只回溯到 {rows[0]['date']}，{start}~{rows[0]['date']} 的 PE/PB "
                f"未核到；10 年分位窗口实际不足 10 年")
    return rows, "eastmoney RPT_VALUEANALYSIS_DET", note


# ---------------------------------------------------------------- 指数行情

def csindex_dp(code):
    """中证每日估值表：返回 (snapshot|None, reason|None)。只有 8 只主要指数。"""
    bare = code
    if code.startswith("H2"):
        bare = "93" + code[2:]
    elif code.startswith("H"):
        bare = "0" + code[1:]
    name = CSI_VALUATION_NAMES.get(bare)
    if name is None:
        return None, (f"{code} 不在中证每日估值表的 8 只主要指数内，"
                      f"股息率未核到（不估算）")
    url = "https://www.csindex.com.cn/csindex-home/data-service/indexValuation"
    payload = json.loads(http_text(url, headers={"Referer": "https://www.csindex.com.cn/"},
                                   retries=3, timeout=40))
    if str(payload.get("code")) != "200":
        return None, f"中证估值表 code={payload.get('code')} msg={payload.get('msg')}"
    data = payload.get("data") or {}
    for it in data.get("indexValuations") or []:
        if (it.get("indexName") or "").strip() == name:
            return {
                "index_code": code, "index_name": name,
                "trade_date": parse_date(it.get("tradeDate")).isoformat(),
                "dp_pct": fnum(it.get("dp")),
                "pe": fnum(it.get("pe")), "pe_ttm": fnum(it.get("peg")),
                "pb": fnum(it.get("pb")),
            }, None
    return None, f"中证估值表里没有 {name}（{code}）这一行，股息率未核到"


def cmd_index(args):
    outdir = ensure_dir(args.out)
    code = norm_index(args.code)
    end = parse_date(args.end) if args.end else dt.date.today()
    requested_start = parse_date(args.start) if args.start else dt.date(2005, 1, 1)
    warm_start = minus_year(requested_start, 1)

    warnings = []
    price_rows = csindex_perf(code, warm_start, end)
    if not price_rows:
        raise SystemExit("中证 price 序列为空，未写文件（不生成示例数据）")

    tr_code = args.tr_code or TR_MAP.get(code)
    if tr_code is None:
        if code.startswith("000"):
            tr_code = "H" + code[1:]
        elif code.startswith("93"):
            tr_code = "H2" + code[2:]
        warnings.append(f"全收益代码为推断值 {tr_code}，请核对后再用")
    tr_rows = []
    try:
        tr_rows = csindex_perf(tr_code, warm_start, end)
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"全收益 {tr_code} 取数失败: {exc}（价格序列仍可用）")

    base = os.path.join(outdir, code)
    write_csv(base + "_price.csv", price_rows,
              ["date", "open", "high", "low", "close", "pct", "amount_yi", "pe"])
    write_json(base + "_price.json", {
        "meta": {"kind": "index_price", "code": code, "source": "csindex index-perf",
                 "start": price_rows[0]["date"], "end": price_rows[-1]["date"],
                 "rows": len(price_rows), "fetched_at": now_iso(), "warnings": warnings,
                 "params": {"start": requested_start.isoformat(), "end": end.isoformat(),
                            "warmup_start": warm_start.isoformat()}},
        "bars": price_rows,
    })
    print(f"[index] {code} 价格 {len(price_rows)} 根 {price_rows[0]['date']}~{price_rows[-1]['date']}")

    if tr_rows:
        write_csv(base + "_tr.csv", tr_rows,
                  ["date", "open", "high", "low", "close", "pct"])
        write_json(base + "_tr.json", {
            "meta": {"kind": "index_total_return", "code": tr_code,
                     "source": "csindex index-perf", "rows": len(tr_rows),
                     "start": tr_rows[0]["date"], "end": tr_rows[-1]["date"],
                     "params": {"start": requested_start.isoformat(), "end": end.isoformat()},
                     "fetched_at": now_iso()},
            "bars": tr_rows,
        })
        print(f"[index] {tr_code} 全收益 {len(tr_rows)} 根 {tr_rows[0]['date']}~{tr_rows[-1]['date']}")

    try:
        pe_rows = csindex_pe(code, requested_start, end)
        if pe_rows:
            write_csv(base + "_pe.csv", pe_rows, ["date", "pe", "index_name"])
            print(f"[index] {code} PE {len(pe_rows)} 根 {pe_rows[0]['date']}~{pe_rows[-1]['date']}")
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"PE 历史取数失败: {exc}")
        print(f"  ! PE 未核到: {exc}")

    # 当前股息率（S4）：中证每日估值表 dp 字段；取不到写未核到
    try:
        snap, reason = csindex_dp(code)
    except Exception as exc:  # noqa: BLE001
        snap, reason = None, f"接口失败: {exc}"
    write_json(base + "_dp.json", {
        "meta": {"kind": "index_dividend_yield", "code": code,
                 "source": "csindex data-service/indexValuation (dp)",
                 "fetched_at": now_iso(),
                 "field_note": "dp 为股息率(%)，单日快照，不是历史序列"},
        "status": "ok" if snap else "未核到",
        "snapshot": snap,
        "reason": reason,
    })
    if snap:
        print(f"[index] {code} 股息率 {snap['dp_pct']}%"
              f"（{snap['trade_date']}，中证每日估值表 dp）")
    else:
        print(f"[index] {code} 股息率 未核到：{reason}")
        warnings.append(f"股息率未核到：{reason}")

    for w in warnings:
        print("  ! " + w)
    print(f"  -> {base}_price.csv / {base}_tr.csv / {base}_pe.csv / {base}_dp.json")


# ---------------------------------------------------------------- 指数 PE

def csindex_pe(code, start, end):
    url = ("https://www.csindex.com.cn/csindex-home/perf/indexCsiDsPe"
           f"?indexCode={code}&startDate={start.strftime('%Y%m%d')}&endDate={end.strftime('%Y%m%d')}")
    txt = http_text(url, headers={"Referer": "https://www.csindex.com.cn/"}, retries=3, timeout=40)
    payload = json.loads(txt)
    if str(payload.get("code")) != "200":
        raise RuntimeError(f"中证 PE 返回 code={payload.get('code')} msg={payload.get('msg')}")
    rows = []
    for it in payload.get("data") or []:
        d = parse_date(it["tradeDate"])
        pe = fnum(it.get("peg"))
        if pe is None or pe <= 0:
            continue
        rows.append({"date": d.isoformat(), "pe": pe,
                     "index_name": it.get("indexName") or ""})
    dedup = {}
    for r in rows:
        dedup[r["date"]] = r
    return [dedup[k] for k in sorted(dedup)]


def cmd_pe(args):
    outdir = ensure_dir(args.out)
    code = norm_index(args.code)
    end = parse_date(args.end) if args.end else dt.date.today()
    start = parse_date(args.start) if args.start else dt.date(2011, 6, 1)
    rows = csindex_pe(code, start, end)
    if not rows:
        raise SystemExit("PE 序列为空（该指数可能不属中证系列），未写文件")
    base = os.path.join(outdir, code)
    write_csv(base + "_pe.csv", rows, ["date", "pe", "index_name"])
    write_json(base + "_pe.json", {
        "meta": {"kind": "index_pe", "code": code, "source": "csindex indexCsiDsPe",
                 "field_note": "接口字段名 peg，实际为市盈率(PE)",
                 "start": rows[0]["date"], "end": rows[-1]["date"], "rows": len(rows),
                 "fetched_at": now_iso()},
        "pe": rows,
    })
    print(f"[pe] {code} {len(rows)} 根 {rows[0]['date']}~{rows[-1]['date']} "
          f"最新 PE={rows[-1]['pe']}")


# ---------------------------------------------------------------- 个股估值（独立命令）

def cmd_valuation(args):
    outdir = ensure_dir(args.out)
    symbol = norm_stock(args.code)
    digits = symbol[2:]
    end = parse_date(args.end) if args.end else dt.date.today()
    start = parse_date(args.start) if args.start else dt.date(2005, 1, 1)
    rows, src, note = [], None, ""
    try:
        xrows, _ = xueqiu_kline(symbol, start, end, "qfq")
        rows = [{"date": r["date"], "pe": r["pe"], "pb": r["pb"], "close": r["close"]}
                for r in xrows if r.get("pe") is not None or r.get("pb") is not None]
        if rows:
            src = "xueqiu_kline pe/pb"
    except Exception as exc:  # noqa: BLE001
        note = f"雪球失败: {exc}"
    if not rows:
        rows, src, note2 = stock_valuation(symbol, None, start, end, try_xueqiu=False)
        note = (note + "；" if note else "") + note2
    if not rows:
        raise SystemExit(f"个股 PE/PB 未核到：{note}")
    base = os.path.join(outdir, digits)
    write_csv(base + "_valuation.csv", rows, ["date", "pe", "pb", "close"])
    write_json(base + "_valuation.json", {
        "meta": {"kind": "stock_valuation", "code": digits, "source": src,
                 "note": note, "start": rows[0]["date"], "end": rows[-1]["date"],
                 "rows": len(rows), "fetched_at": now_iso()},
        "rows": rows,
    })
    print(f"[valuation] {digits} {len(rows)} 根 {rows[0]['date']}~{rows[-1]['date']} "
          f"source={src}")
    if note:
        print("  ! " + note)


# ---------------------------------------------------------------- 分红送转

def cmd_dividends(args):
    outdir = ensure_dir(args.out)
    digits = norm_stock(args.code)[2:]
    url_base = ("https://datacenter-web.eastmoney.com/api/data/v1/get"
                "?reportName=RPT_SHAREBONUS_DET&columns=ALL&source=WEB&client=WEB"
                f"&filter=(SECURITY_CODE%3D%22{digits}%22)"
                "&sortColumns=REPORT_DATE&sortTypes=-1&pageSize=50")
    all_rows, warnings = [], []
    for page in range(1, 11):
        try:
            txt = http_text(url_base + f"&pageNumber={page}",
                            headers={"Referer": "https://data.eastmoney.com/"}, retries=3)
            payload = json.loads(txt)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"第 {page} 页失败: {exc}")
            break
        if payload.get("code") != 0:
            warnings.append(f"第 {page} 页 code={payload.get('code')} msg={payload.get('message')}")
            break
        data = (payload.get("result") or {}).get("data") or []
        all_rows.extend(data)
        total = (payload.get("result") or {}).get("count") or 0
        if len(all_rows) >= total or not data:
            break
        time.sleep(1.0)

    records = []
    for r in all_rows:
        per10 = fnum(r.get("PRETAX_BONUS_RMB"))
        ex = r.get("EX_DIVIDEND_DATE")
        records.append({
            "report_date": (r.get("REPORT_DATE") or "")[:10],
            "plan": r.get("IMPL_PLAN_PROFILE") or "",
            "progress": r.get("ASSIGN_PROGRESS") or "",
            "ex_date": (ex or "")[:10] or None,
            "record_date": (r.get("EQUITY_RECORD_DATE") or "")[:10] or None,
            "dps_pretax": round(per10 / 10.0, 6) if per10 is not None else None,
            "bonus_ratio": fnum(r.get("BONUS_IT_RATIO")),
            "transfer_ratio": fnum(r.get("IT_RATIO")),
            "notice_date": (r.get("NOTICE_DATE") or "")[:10] or None,
        })

    implemented = [r for r in records if r["ex_date"] and r["dps_pretax"] is not None]
    implemented.sort(key=lambda r: r["ex_date"])
    today = dt.date.today()
    ttm = [r for r in implemented
           if (today - parse_date(r["ex_date"])).days <= 365]
    ttm_dps = round(sum(r["dps_pretax"] for r in ttm), 6)
    years = sorted({parse_date(r["ex_date"]).year for r in implemented})

    consecutive = 0
    if years:
        y = years[-1]
        ys = set(years)
        while y in ys:
            consecutive += 1
            y -= 1

    price, price_warn = None, None
    try:
        price = tencent_price(norm_stock(digits))
    except Exception as exc:  # noqa: BLE001
        price_warn = f"现价取数失败: {exc}"
        warnings.append(price_warn)

    out = {
        "meta": {
            "kind": "dividends", "code": digits, "source": "eastmoney RPT_SHAREBONUS_DET",
            "fetched_at": now_iso(), "warnings": warnings,
            "field_note": "PRETAX_BONUS_RMB 为每 10 股税前派息，dps_pretax 已除以 10",
            "count": len(records),
        },
        "summary": {
            "ttm_dps": ttm_dps,
            "ttm_records": len(ttm),
            "years_paid": len(years),
            "first_paid_year": years[0] if years else None,
            "last_paid_year": years[-1] if years else None,
            "consecutive_years": consecutive,
            "price": price,
            "dividend_yield_pct": round(ttm_dps / price * 100, 3) if price else None,
        },
        "records": records,
    }
    base = os.path.join(outdir, digits)
    write_json(base + "_dividends.json", out)
    write_csv(base + "_dividends.csv", records,
              ["report_date", "ex_date", "record_date", "dps_pretax",
               "bonus_ratio", "transfer_ratio", "progress", "plan", "notice_date"])
    s = out["summary"]
    print(f"[dividends] {digits} 记录 {len(records)} 条，已实施 {len(implemented)} 条，"
          f"连续 {s['consecutive_years']} 年分红，TTM 每股派息 {s['ttm_dps']}")
    if s["dividend_yield_pct"] is not None:
        print(f"  现价 {s['price']}，TTM 股息率 {s['dividend_yield_pct']}%")
    for w in warnings:
        print("  ! " + w)
    print(f"  -> {base}_dividends.json / {base}_dividends.csv")


def tencent_price(symbol):
    txt = http_text("https://qt.gtimg.cn/q=" + symbol, encoding="gbk", retries=3)
    body = txt.split('="', 1)[1].rsplit('"', 1)[0] if '="' in txt else ""
    parts = body.split("~")
    if len(parts) < 5:
        raise RuntimeError("腾讯快照解析失败")
    return float(parts[3])


# ---------------------------------------------------------------- CLI

def main():
    p = argparse.ArgumentParser(description="steady-a-share 取数脚本（免费源，无需 key）")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("stock", help="个股日线（默认 qfq，含覆盖率校验与 PE/PB）")
    sp.add_argument("code")
    sp.add_argument("--start", default=None, help="默认 2005-01-01")
    sp.add_argument("--end", default=None)
    sp.add_argument("--adjust", choices=["qfq", "hfq", "none"], default=None,
                    help="复权方式，默认 qfq；none 只允许 ≤2 年区间")
    sp.add_argument("--out", default="data")
    sp.set_defaults(func=cmd_stock)

    ip = sub.add_parser("index", help="指数价格 + 全收益 + PE + 股息率")
    ip.add_argument("code")
    ip.add_argument("--start", default=None, help="默认 2005-01-01")
    ip.add_argument("--end", default=None)
    ip.add_argument("--tr-code", default=None, help="手工指定全收益代码")
    ip.add_argument("--out", default="data")
    ip.set_defaults(func=cmd_index)

    pp = sub.add_parser("pe", help="指数 PE 历史（中证）")
    pp.add_argument("code")
    pp.add_argument("--start", default=None)
    pp.add_argument("--end", default=None)
    pp.add_argument("--out", default="data")
    pp.set_defaults(func=cmd_pe)

    vp = sub.add_parser("valuation", help="个股 PE/PB 历史（雪球 → 东财估值分析）")
    vp.add_argument("code")
    vp.add_argument("--start", default=None, help="默认 2005-01-01")
    vp.add_argument("--end", default=None)
    vp.add_argument("--out", default="data")
    vp.set_defaults(func=cmd_valuation)

    dp = sub.add_parser("dividends", help="个股分红送转")
    dp.add_argument("code")
    dp.add_argument("--out", default="data")
    dp.set_defaults(func=cmd_dividends)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

# ----------------------------------------------------------------
# 文件路径：D:/Hermes/skills/research/steady-a-share/scripts/fetch.py
