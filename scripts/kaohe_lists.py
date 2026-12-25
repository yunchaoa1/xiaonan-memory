# -*- coding: utf-8 -*-
"""考核证据收集（只读）——从飞书消息库里抽【派活】【问题】【验收】等，落成记录 + 每月清单草稿。
谁看：小南负责记录；月底小南出草稿 → 小吴核对 → 凡哥定分。
用法：python kaohe_lists.py            （增量）
      python kaohe_lists.py --regen    （按全部消息重算清单）
产物：D:/Hermes/xiaonan-memory/集团/考核证据/
        records.jsonl               全部抽到的记录（按 message_id 去重）
        派活_YYYY-MM.md             含四件套是否齐全、缺哪样
        退回清单_YYYY-MM.md
        问题清单_YYYY-MM.md
        逾期未验清单_YYYY-MM.md      （已提测/到承诺日仍无验收结论）
        对不上清单_YYYY-MM.md        （验收行缺项/结论不合规/#号对不上派活/验收人不对（应为 何锦波/吴伟俊））
        加分候选_YYYY-MM.md          （只扫关键词列候选，不判分）
"""
import json
import os
import re
import sys
import time
from datetime import date, datetime

# 默认路径不变；测试时可用环境变量指向副本，避免改动真实消息库
MSGS = os.environ.get("KAOHE_MSGS") or r"D:\Hermes\cache\feishu_sync\messages.jsonl"
OUT = os.environ.get("KAOHE_OUT") or r"D:\Hermes\xiaonan-memory\集团\考核证据"
REC = os.path.join(OUT, "records.jsonl")
# 验收豁免（凡哥拍板的外部确认，如甲方已同意，不走内部验收）：{ "#43": {"依据": "...", "确认人": "凡哥", "日期": "2026-12-23"} }
WAIVE = os.path.join(OUT, "验收豁免.json")


def load_waivers():
    if not os.path.exists(WAIVE):
        return {}
    try:
        with open(WAIVE, encoding="utf-8") as f:
            d = json.load(f)
        return {str(k).lstrip("#"): v for k, v in d.items()}
    except Exception:
        return {}

FAIL = ("有瑕疵", "明显不足", "不可用", "退回", "不通过")
FIXED_ACCEPTOR = "吴伟俊"  # 默认应验收人；负责人是吴伟俊时改用何锦波（见 acceptor()，2026-12-22 补）
OWNER_WU = "吴伟俊"


def acceptor(owner):
    """应验收人（2026-12-22 补，谁都不能验自己的活）：
    负责人是吴伟俊的（小吴自己的活，如 #37 #38）→ 何锦波；其余 → 吴伟俊。
    """
    return "何锦波" if str(owner or "").strip() == OWNER_WU else FIXED_ACCEPTOR

CONCLUSIONS = ("通过", "有瑕疵", "明显不足", "不可用")
NOTICE_TYPES = ("预检", "催验收", "复验", "已提测", "加分提名")
ADD_KEYWORDS = ("差点", "避免了", "幸好", "感谢", "多亏", "在用")
NAME_RE = r"@([\u4e00-\u9fa5A-Za-z0-9_]+)"

os.makedirs(OUT, exist_ok=True)


def load_jsonl(p):
    if not os.path.exists(p):
        return []
    out = []
    with open(p, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try:
                    out.append(json.loads(line))
                except Exception:
                    pass
    return out


def clean(s):
    return re.sub(r"\*+", "", s or "").replace("**", "").strip()


def names_in(s):
    out = []
    for n in re.findall(NAME_RE, s or ""):
        if n not in out:
            out.append(n)
    return out


def extract_task_ids(raw, text):
    """任务号：优先 taskID=，兼容 #123 写法。返回 ["#4", "#5"]"""
    ids = re.findall(r"taskID=(\d+)", raw or "")
    if not ids:
        ids = re.findall(r"#\s*(\d+)", text or "")
    out = []
    for i in ids:
        tag = "#" + i
        if tag not in out:
            out.append(tag)
    return out


def parse_cn_date(s, ref_year, ref_month):
    """从「12 月 11 日（周五）」这类文本解析日期；跨年时月份小于消息月则算下一年。"""
    m = re.search(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日", s or "")
    if not m:
        return None
    mo, dy = int(m.group(1)), int(m.group(2))
    yr = ref_year + (1 if mo < ref_month else 0)
    try:
        return date(yr, mo, dy)
    except ValueError:
        return None


def due_trim(due_s):
    """去掉旧格式承诺完成日里粘进来的「。后端由 @xxx 验收」。"""
    s = re.split(r"[，。]\s*(?:后端|前端|接口|页面)?\s*由\s*@", due_s or "")[0].strip()
    return s.rstrip("。．. ")


BLOCK_RE = re.compile(r"(?m)^\s*(?:\*\*)?任务[一二三四五六七八九十\d]+\s*[｜|]")


def split_dispatch_blocks(c):
    """新格式（2026-12-22 起）一条消息里含「任务一｜/任务二｜/任务三｜」多个块：
    按块切开，每块前面补上消息抬头（含 @负责人），保证 parse_dispatch 取到的第一个 @ 是负责人。
    旧格式（一条消息一个任务）原样返回 [c]。"""
    ms = list(BLOCK_RE.finditer(c or ""))
    if len(ms) < 2:
        return [c]
    head = (c[:ms[0].start()]).strip()
    blocks = []
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(c)
        blk = c[m.start():end].strip()
        # 最后一块尾部常带整条消息的「测试及验收 / 请引用本条回复」，切掉免得干扰解析
        blk = re.split(r"\n\s*(?:\*\*)?测试及验收", blk)[0].strip()
        blocks.append(head + "\n" + blk)
    return blocks


def parse_dispatch(c, ref_time=""):
    """【派活】：项目 / 负责人 / 承诺完成日 / 验收人 / 算完成的标志 / 禅道任务号。"""
    t = clean(c)
    proj = re.search(r"项目[：:]\s*([^\n]+)", t)
    owner = re.findall(NAME_RE, t)
    due = re.search(r"承诺完成日[：:]\s*([^\n]+)", t) or re.search(r"计划完成[ \t　]*([^\n]+)", t)
    if not due:
        # 2026-12-25 补：没写「承诺完成日」的，从消息尾行「验收：12月24日（周四）下班前完成。」/「已验收：…」认日期
        due = re.search(r"(?m)^[ \t　]*(?:已验收|验收)\s*[：:]\s*([^\n]*?\d{1,2}\s*月\s*\d{1,2}\s*日[^\n]*)", t)
    pri = re.search(r"优先级[：:]\s*([^\n]+)", t)
    blk = re.search(r"任务[一二三四五六七八九十\d]+\s*[｜|]\s*([^\n]+)", t)
    task_name, dispatch_kind = "", ""
    if blk:
        # 新格式块头：「任务一｜影剧工坊参考图管理及分镜拆分（P0，新增）」
        title = blk.group(1).strip()
        task_name = title
        km = re.search(r"(新增|排期调整)", title)
        dispatch_kind = km.group(1) if km else ""
        pm0 = re.search(r"(P\d)", title)
        name = re.sub(r"[（(][^）)]*[）)]\s*$", "", title).strip()
        proj_s, pri_extra = name, (pm0.group(1) if pm0 else "")
    elif not proj:
        m = re.search(r"【派活[^】]*】\s*([^\n]+)", t)
        if m:
            head = re.sub(r"^[①-⑳\s]+", "", m.group(1)).strip()
            pm = re.search(r"(P\d)", head)
            pri_s = pm.group(1) if pm else ""
            parts = re.split(r"[｜|]", head)
            name = parts[0].strip()
            if pm and pm.group(1) in name:
                name = name.split(pm.group(1))[0].strip()
            proj_s, pri_extra = name, pri_s
        else:
            proj_s, pri_extra = "", ""
    else:
        proj_s, pri_extra = proj.group(1).strip(), ""
    std_m = re.search(r"(?:算完成的标志|完成标准|验收标准|交付标准|完成标志)[：:]?[ \t　]*(.*?)(?=\n\s*(?:\*\*|【|🔗|🌸|计划完成)|$)", t, re.S)
    acc_m = re.search(r"验收人[：:]\s*([^\n]+)", t)
    zt_ids = extract_task_ids(c, t)

    # 验收人：新格式「验收人：@xxx」；旧格式（12-09）「后端由 @吴伟俊 验收，前端由 @何锦波 验收」
    acc_names = []
    acc_display = ""
    if acc_m:
        raw_acc = acc_m.group(1).strip()
        acc_names = names_in(raw_acc)
        if not acc_names:
            acc_names = [x.strip() for x in re.split(r"[、,，\s/]+", raw_acc) if x.strip() and x.strip() != "验收"]
        acc_display = raw_acc
    if not acc_names:
        pairs = re.findall(
            r"(?:([\u4e00-\u9fa5]{1,4})?由\s*)?@([\u4e00-\u9fa5A-Za-z0-9_]+)\s*验收", t)
        parts = []
        for label, nm in pairs:
            if nm in acc_names:
                continue
            acc_names.append(nm)
            label = (label or "").strip()
            if label and label not in ("由", "，", "。"):
                parts.append("%s：@%s" % (label, nm))
            else:
                parts.append("@" + nm)
        acc_display = "；".join(parts)

    due_s = due_trim(due.group(1).strip()) if due else ""
    ym = re.search(r"(\d{4})-(\d{2})", str(ref_time or ""))
    due_date = parse_cn_date(due_s, int(ym.group(1)) if ym else date.today().year,
                             int(ym.group(2)) if ym else date.today().month)
    return {
        "项目": proj_s,
        "负责人": owner[0] if owner else "",
        "应验收人": acceptor(owner[0] if owner else ""),
        "优先级": (pri.group(1).strip() if pri else pri_extra),
        "承诺完成日": due_s,
        "承诺日期": due_date.isoformat() if due_date else "",
        "验收人": acc_display,
        "验收人名单": acc_names,
        "标准": (clean(std_m.group(1)) if std_m else ""),
        "禅道": (zt_ids[0] if zt_ids else ""),
        "禅道任务号": zt_ids,
        "任务名": task_name,
        "派活类型": dispatch_kind,
    }


def parse_accept(c):
    """验收行：验收：@验收人｜#任务号 任务名｜现象：…｜结论：通过／有瑕疵／明显不足／不可用"""
    t = clean(c)
    nm = names_in(t)
    who = nm[0] if nm else ""
    tid_m = re.search(r"#\s*(\d+)", t) or re.search(r"任务号[：:]\s*#?(\d+)", t)
    tid = tid_m.group(1) if tid_m else ""
    task = ""
    if tid:
        tm = re.search(r"#\s*" + tid + r"\s*([^｜|\n]*)", t)
        task = tm.group(1).strip(" ｜|。") if tm else ""
    if not task:
        task_m = re.search(r"任务[：:]\s*([^｜|\n]+)", t)
        task = task_m.group(1).strip() if task_m else ""
    if not task:
        # 无 #号时，任务名通常单独占一段：「验收：@人｜任务名｜现象：…｜结论：…」
        for seg in re.split(r"[｜|]", t):
            seg = seg.strip()
            if (seg and "@" not in seg and "验收" not in seg and "现象" not in seg
                    and "结论" not in seg and "任务" not in seg):
                task = seg
                break
    phen_m = re.search(r"现象[：:]\s*([^｜|\n]+)", t)
    concl_m = re.search(r"结论[：:]\s*([^｜|\n]+)", t)
    concl = concl_m.group(1).strip() if concl_m else ""
    concl = concl.rstrip("。．.；; ")
    return {
        "谁": who,
        "验收人": who,
        "任务": task,
        "任务号": ("#" + tid) if tid else "",
        "任务号数字": tid,
        "现象": phen_m.group(1).strip() if phen_m else "",
        "结论": concl,
    }


def parse_notice(c, kind):
    """预检/催验收/复验/已提测/加分提名：记下 谁、任务号、说明。"""
    t = clean(c)
    nm = names_in(t)
    ids = extract_task_ids(c, t)
    body = t
    if "【%s】" % kind in body:
        body = re.sub(r"^.*?【%s】\s*" % kind, "", body, count=1, flags=re.S)
    else:
        body = re.sub(r"(?m)^\s*%s\s*[：:]\s*" % kind, "", body, count=1)
    return {
        "谁": nm[0] if nm else "",
        "任务号": ids[0] if ids else "",
        "禅道任务号": ids,
        "说明": body.strip(),
    }


def classify(content):
    c = content or ""
    t = clean(c)
    if "@谁｜" in t or "@谁｜" in c:  # 规则说明/模板示例消息，不是真验收
        return None
    if re.search(r"【派活[^】]*】", c):  # 【派活】/【派活及排期调整】
        return "派活"
    if re.search(r"(^|\n)\s*(?:\*\*)?【问题】", t) or re.search(r"(^|\n)\s*【问题反馈】", t):
        return "问题"
    for k in NOTICE_TYPES:
        if ("【%s】" % k) in c or re.search(r"(^|\n)\s*%s\s*[：:]" % k, t):
            return k
    if "【验收】" in c or re.search(r"(^|\n)\s*验收\s*[：:]", t):
        return "验收"
    return None


def apply_dispatch_checks(r):
    missing = []
    if not r.get("承诺完成日"):
        missing.append("承诺完成日")
    if not r.get("验收人名单"):
        missing.append("验收人")
    if not r.get("标准"):
        missing.append("算完成的标志")
    if not r.get("禅道任务号"):
        missing.append("禅道任务号")
    r["四件套"] = "齐" if not missing else "缺"
    r["缺项"] = "、".join(missing)


def check_acceptance(r, disp_by_id):
    probs = []
    tid = str(r.get("任务号数字") or "")
    d = disp_by_id.get(tid) if tid else None
    if not tid:
        probs.append("缺任务号")
        r["任务号比对"] = "缺号"
    elif not d:
        probs.append("任务号对不上派活")
        r["任务号比对"] = "对不上"
    else:
        r["任务号比对"] = "一致"
    if not r.get("谁"):
        probs.append("缺验收人")
        r["验收人比对"] = "缺验收人"
    else:
        # 2026-12-22 补：验收人按负责人定（负责人是吴伟俊 → 何锦波，其余 → 吴伟俊）；谁都不能验自己的活
        expect = acceptor((d or {}).get("负责人", ""))
        r["应验收人"] = expect
        if r.get("谁") != expect:
            probs.append("验收人不对（应为 %s）" % expect)
            r["验收人比对"] = "不对（应为 %s）" % expect
        else:
            r["验收人比对"] = "一致"
    if not r.get("现象"):
        probs.append("缺现象")
    concl = r.get("结论", "")
    if not concl:
        probs.append("缺结论")
    elif concl not in CONCLUSIONS:
        probs.append("结论不合规")
    r["对不上"] = probs


def dispatch_ids(r):
    v = r.get("禅道任务号")
    if isinstance(v, list) and v:
        return v
    z = r.get("禅道")
    return [z] if z else []


def short_ts(r):
    return str(r.get("time") or "")[5:16]


def record_key(r):
    """记录去重键：多块消息用「消息id#块序号」，单块消息用消息id。"""
    return r.get("块键") or r.get("message_id")


def biz_key(r):
    """稳定业务键（2026-12-25 补）：同一任务被重发（如 12-24 17:21 / 18:31 两版）算同一条，
    只留 time 最新的那条，旧的不再 append。
    派活按「负责人｜任务名（项目）」；没有任务名的老格式（一条消息一个任务，如美业平台/影剧工坊
    同项目多个禅道号）仍退回 message_id/块键，免得把不同禅道号误当重复。其他类型同样退回 record_key。"""
    if r.get("type") == "派活" and str(r.get("任务名") or "").strip():
        owner = str(r.get("负责人") or "").strip()
        name = str(r.get("项目") or r.get("任务名") or "").strip()
        if owner and name:
            return "派活|%s|%s" % (owner, name)
    return record_key(r)


def merge_parsed(r, parsed):
    """重解析并回记录（2026-12-25 补）：解析出非空值才覆盖，解析为空则保留原值——
    人工补过的承诺完成日/承诺日期/验收人/标准/禅道不会被洗回空。"""
    for k, v in parsed.items():
        if v not in ("", [], None) or k not in r:
            r[k] = v


def _mmdd(due_s="", iso=""):
    d = str(iso or "")
    if len(d) >= 10:
        return d[5:10]
    m = re.search(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日", str(due_s or ""))
    if m:
        return "%02d-%02d" % (int(m.group(1)), int(m.group(2)))
    return str(due_s or "")


def apply_schedule_adjustment(r, a):
    """把一条排期调整回写到原派活行：承诺完成日/算完成的标志/验收人以新消息为准，
    原承诺保留在「原承诺完成日」，并在「备注」标明排期调整（不新增行）。"""
    if not a:
        return
    if a.get("原承诺完成日") and not r.get("原承诺完成日"):
        r["原承诺完成日"] = a.get("原承诺完成日")
        r["原承诺日期"] = a.get("原承诺日期", "")
    if a.get("承诺完成日"):
        r["承诺完成日"] = a.get("承诺完成日")
        r["承诺日期"] = a.get("承诺日期", r.get("承诺日期", ""))
    if a.get("标准"):
        r["标准"] = a.get("标准")
    if a.get("验收人"):
        r["验收人"] = a.get("验收人")
        r["验收人名单"] = a.get("验收人名单", [])
    r["应验收人"] = acceptor(r.get("负责人", ""))
    old_s = a.get("原承诺完成日") or r.get("原承诺完成日", "")
    old_d = a.get("原承诺日期") or r.get("原承诺日期", "")
    new_s = a.get("承诺完成日") or r.get("承诺完成日", "")
    new_d = a.get("承诺日期") or r.get("承诺日期", "")
    r["备注"] = "排期调整：%s → %s（原承诺 %s；%s 消息）" % (
        _mmdd(old_s, old_d), _mmdd(new_s, new_d), _mmdd(old_s, old_d), short_ts(a))


def write_lines(name, lines):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main(regen=False, today=None):
    msgs = load_jsonl(MSGS)
    existing = [] if regen else load_jsonl(REC)
    seen = set() if regen else {record_key(r) for r in existing}
    # 稳定业务键索引：同一任务重发 → 命中已有记录，不 append（只留 time 最新的）
    biz_index = {}
    for r in existing:
        bk0 = biz_key(r)
        if bk0 and bk0 not in biz_index:
            biz_index[bk0] = r
    recs = []
    adjustments = []
    added = 0
    changed = False
    for m in msgs:
        c = str(m.get("content") or "")
        kind = classify(c)
        if not kind:
            continue
        mid = m.get("message_id")
        if kind == "派活":
            blocks = split_dispatch_blocks(c)  # 新格式一条消息多块；旧格式返回 [c]
        else:
            blocks = [c]
        multi = len(blocks) > 1
        for bi, bc in enumerate(blocks):
            key = ("%s#%d" % (mid, bi + 1)) if multi else mid
            if key in seen:
                continue
            rec = {
                "message_id": mid,
                "time": m.get("create_time"),
                "chat": m.get("chat_name"),
                "sender": m.get("sender"),
                "type": kind,
                "raw": bc,
            }
            if multi:
                rec["块"] = str(bi + 1)
                rec["块键"] = key
            bk = None
            if kind == "派活":
                p = parse_dispatch(bc, m.get("create_time"))
                if p.get("派活类型") == "排期调整":
                    # 排期调整块不新增行：记下来，按禅道号回写到原派活（改承诺日/标准，标备注）
                    adjustments.append({
                        "禅道": p.get("禅道", ""),
                        "禅道任务号": p.get("禅道任务号", []),
                        "time": m.get("create_time"),
                        "message_id": mid,
                        "sender": m.get("sender"),
                        "承诺完成日": p.get("承诺完成日", ""),
                        "承诺日期": p.get("承诺日期", ""),
                        "标准": p.get("标准", ""),
                        "验收人": p.get("验收人", ""),
                        "验收人名单": p.get("验收人名单", []),
                        "raw": bc,
                    })
                    seen.add(key)
                    continue
                rec.update(p)
                bk = biz_key(rec)
                old = biz_index.get(bk)
                if old is not None:
                    # 禅道号不同的不是同一任务（美业平台/影剧工坊同批多个号），不合并
                    old_ids = {str(x).lstrip("#") for x in dispatch_ids(old)}
                    new_ids = {str(x).lstrip("#") for x in dispatch_ids(rec)}
                    if old_ids and new_ids and not (old_ids & new_ids):
                        bk = "%s|%s" % (bk, "+".join(sorted(new_ids)))
                        old = biz_index.get(bk)
                if old is not None:
                    # 同一任务重发：只留 time 最新那条；比旧记录旧就不入库，比它新就原地换新版本
                    seen.add(key)
                    if str(rec.get("time") or "") > str(old.get("time") or ""):
                        for k2, v2 in rec.items():
                            if k2 not in old or v2:
                                old[k2] = v2
                        changed = True
                    continue
            elif kind == "验收":
                rec.update(parse_accept(c))
            elif kind in NOTICE_TYPES:
                rec.update(parse_notice(c, kind))
            recs.append(rec)
            seen.add(key)
            if bk:
                biz_index.setdefault(bk, rec)
            added += 1

    allrecs = recs if regen else existing + recs

    # 规范化：旧记录也按当前规则重解析（修旧格式验收人等），不靠重跑 regen
    # 2026-12-25 补：重解析用 merge_parsed——解析为空的字段保留原值，不洗掉人工补的内容
    for r in allrecs:
        raw = str(r.get("raw") or "")
        if r.get("type") == "派活":
            keep_adj = r.get("排期调整列表")
            merge_parsed(r, parse_dispatch(raw, r.get("time")))
            if keep_adj:
                r["排期调整列表"] = keep_adj
                for a in keep_adj:
                    apply_schedule_adjustment(r, a)
            elif r.get("派活类型") == "新增":
                r["备注"] = "新增"
            _wv = load_waivers()
            for _t in dispatch_ids(r):
                _k = str(_t).lstrip("#")
                if _k in _wv:
                    w = _wv[_k]
                    r["备注"] = (str(r.get("备注", "")) + "｜验收豁免（%s 凡哥定）：%s" % (w.get("日期", ""), w.get("依据", ""))).strip("｜")
        elif r.get("type") == "验收":
            merge_parsed(r, parse_accept(raw))
        elif r.get("type") in NOTICE_TYPES:
            merge_parsed(r, parse_notice(raw, r["type"]))

    disp_all = [r for r in allrecs if r.get("type") == "派活"]

    # 排期调整回写：按禅道号找到原派活行（时间不晚于调整消息），改承诺完成日/标准，标备注；不加行
    if adjustments:
        adjustments.sort(key=lambda a: (str(a.get("time") or ""), str(a.get("message_id") or "")))
        for a in adjustments:
            tid = str(a.get("禅道") or "").lstrip("#")
            target = None
            for r in sorted(disp_all, key=lambda x: str(x.get("time") or "")):
                if not tid or tid not in [str(x).lstrip("#") for x in dispatch_ids(r)]:
                    continue
                if str(r.get("time") or "") <= str(a.get("time") or ""):
                    target = r
            if not target:
                continue
            a = dict(a)
            if not a.get("原承诺完成日"):
                a["原承诺完成日"] = target.get("原承诺完成日") or target.get("承诺完成日", "")
                a["原承诺日期"] = target.get("原承诺日期") or target.get("承诺日期", "")
            lst = target.get("排期调整列表") or []
            if not any(x.get("message_id") == a.get("message_id") and x.get("禅道") == a.get("禅道") for x in lst):
                lst.append(a)
            target["排期调整列表"] = lst
            apply_schedule_adjustment(target, a)

    for r in disp_all:
        apply_dispatch_checks(r)

    disp_by_id = {}
    for r in disp_all:
        for tid in dispatch_ids(r):
            disp_by_id[tid.lstrip("#")] = r

    acc_all = [r for r in allrecs if r.get("type") == "验收"]
    for r in acc_all:
        check_acceptance(r, disp_by_id)

    if regen or added or changed:
        with open(REC, "w", encoding="utf-8") as f:
            for r in allrecs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    today = today or date.today()
    months = sorted({str(r.get("time") or "")[:7] for r in allrecs if r.get("time")})
    stat = {"逾期未验": 0, "对不上": 0, "加分候选": 0}

    for mo in months:
        sub = sorted([r for r in allrecs if str(r.get("time") or "")[:7] == mo],
                     key=lambda x: str(x.get("time") or ""))
        disp = [r for r in sub if r["type"] == "派活"]
        acc = [r for r in sub if r["type"] == "验收"]
        probs = [r for r in sub if r["type"] == "问题"]
        back = [r for r in acc if any(k in str(r.get("结论", "")) for k in FAIL)]

        # 派活（含四件套齐不齐、缺哪样；判质量只按派活当时写的标准）
        lines = [f"# 派活记录 {mo}", "",
                 "> 判质量只认这条派活当时写的「算完成的标志」；后来新增的要求不追溯扣分（新要求另派新活）。",
                 "> 四件套 = 承诺完成日 + 验收人（@应验收人） + 算完成的标志 + 禅道任务号。",
                 "> 2026-12-22 补：验收人按负责人定——负责人是吴伟俊的（小吴自己的活）验收人＝何锦波，其余＝吴伟俊；谁都不能验自己的活，验收结论一律发技术部群。「验收人」列是派活里写的，「应验收人」列是按规则算的。", "",
                 "| 时间 | 负责人 | 项目 | 优先级 | 承诺完成日 | 验收人 | 应验收人 | 标准（算完成的标志） | 禅道 | 四件套 | 缺项 | 备注 |",
                 "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in disp:
            lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                short_ts(r), r.get("负责人", ""), r.get("项目", ""),
                r.get("优先级", ""), r.get("承诺完成日", ""), r.get("验收人", ""),
                acceptor(r.get("负责人", "")),
                str(r.get("标准", "")).replace("|", "/").replace("\n", " ") or "—",
                " ".join(dispatch_ids(r)) or "",
                r.get("四件套", ""), r.get("缺项", "") or "—",
                str(r.get("备注", "")).replace("|", "/") or "—"))
        write_lines(f"派活_{mo}.md", lines)

        # 退回清单
        lines = [f"# 退回清单 {mo}（小南自动汇总，待小吴核对）", "",
                 "> 来源：带「结论」为 有瑕疵／明显不足／不可用／退回 的验收消息；判档只看该任务派活当时的「算完成的标志」。", ""]
        if back:
            lines += ["| 时间 | 谁 | 任务 | 现象 | 结论 | 证据（消息 id） |", "|---|---|---|---|---|---|"]
            for r in back:
                lines.append("| %s | %s | %s | %s | %s | %s |" % (
                    short_ts(r), r.get("谁", ""), r.get("任务", ""),
                    r.get("现象", ""), r.get("结论", ""), r.get("message_id", "")))
        else:
            lines.append("（本月暂无退回记录）")
        write_lines(f"退回清单_{mo}.md", lines)

        # 问题清单
        lines = [f"# 问题清单 {mo}（小南自动汇总，待小吴核对）", "",
                 "> 来源：群里带【问题】/【问题反馈】标记的消息；以及验收结论不合格的条目。", ""]
        items = probs + back
        if items:
            lines += ["| 时间 | 报告人 | 内容 | 证据（消息 id） |", "|---|---|---|---|"]
            for r in items:
                txt = r.get("raw", "") if r["type"] == "问题" else (
                    f"{r.get('任务','')}｜{r.get('现象','')}｜{r.get('结论','')}")
                lines.append("| %s | %s | %s | %s |" % (
                    short_ts(r), r.get("sender", ""),
                    clean(txt)[:300].replace("|", "/"), r.get("message_id", "")))
        else:
            lines.append("（本月暂无问题记录）")
        write_lines(f"问题清单_{mo}.md", lines)

        # 逾期未验清单：已提测 / 到承诺日，仍无验收结论
        acc_done = {str(r.get("任务号数字") or "") for r in acc_all if r.get("结论")}
        acc_done |= set(load_waivers().keys())  # 甲方已同意等：凡哥拍板豁免内部验收
        submit_ids = set()
        for r in allrecs:
            if r.get("type") == "已提测":
                for tid in dispatch_ids(r):
                    submit_ids.add(tid.lstrip("#"))
        chase = {}
        for r in allrecs:
            if r.get("type") in ("催验收", "复验"):
                for tid in dispatch_ids(r):
                    chase[tid.lstrip("#")] = "%s %s" % (short_ts(r), r["type"])

        rows = []
        for r in disp:
            ids = dispatch_ids(r)
            todo = [i for i in ids if i.lstrip("#") not in acc_done]
            if not todo:
                continue
            submitted = any(i.lstrip("#") in submit_ids for i in ids)
            due_s = r.get("承诺日期", "")
            due_d = None
            if due_s:
                try:
                    due_d = datetime.strptime(due_s, "%Y-%m-%d").date()
                except ValueError:
                    due_d = None
            # 承诺「……下班前」的，截止到当天结束：当天不算逾期，次日起才算
            if due_d and "下班前" in str(r.get("承诺完成日") or ""):
                reached = today > due_d
            else:
                reached = bool(due_d and today >= due_d)
            if not submitted and not reached:
                continue
            days = max(0, (today - due_d).days) if due_d else ""
            status = "已提测待验收" if submitted else "到期未提测"
            last = "；".join([chase[i.lstrip("#")] for i in ids if i.lstrip("#") in chase])
            rows.append((days if isinstance(days, int) else -1, r, todo, due_s, status, days, last))
        rows.sort(key=lambda x: (-x[0], str(x[1].get("time") or "")))
        stat["逾期未验"] += len(rows)
        lines = [f"# 逾期未验清单 {mo}（小南自动汇总，待小吴核对）", "",
                 "> 口径：派活表里（已有「已提测」或已到承诺完成日）且仍无验收结论的禅道任务；"
                 "验收人按负责人定：负责人是吴伟俊的（小吴自己的活）由何锦波验，其余由吴伟俊验（2026-12-22 补）；"
                 "承诺完成日写「下班前」的，当天截止到下班、不算逾期（次日起才算）；"
                 "天数为今天（%s）－应完成日期。" % today.isoformat(),
                 "> 验收结论按 验收： 记录里的 #任务号 匹配；已提测不再当作交付时间，只作催验收依据。", ""]
        if rows:
            lines += ["| 负责人 | 项目 | 禅道 | 未验收号 | 承诺完成日 | 应完成日期 | 状态 | 逾期天数 | 应验收人 | 最近催验收/复验 |",
                      "|---|---|---|---|---|---|---|---|---|---|"]
            for _, r, todo, due_s, status, days, last in rows:
                lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    r.get("负责人", ""), str(r.get("项目", "")).replace("|", "/"),
                    " ".join(dispatch_ids(r)), " ".join(todo),
                    str(r.get("承诺完成日", "")).replace("|", "/"), due_s or "—",
                    status, days if days != "" else "—",
                    acceptor(r.get("负责人", "")), last or "—"))
        else:
            lines.append("（本月没有逾期未验的任务）")
        write_lines(f"逾期未验清单_{mo}.md", lines)

        # 对不上清单
        bad = [r for r in acc if r.get("对不上")]
        stat["对不上"] += len(bad)
        lines = [f"# 对不上清单 {mo}（小南自动汇总，待小吴核对）", "",
                 "> 口径：验收行应为「验收：@应验收人｜#任务号 任务名｜现象：…｜结论：通过／有瑕疵／明显不足／不可用」"
                 "（应验收人按负责人定：负责人是吴伟俊的＝何锦波，其余＝吴伟俊；2026-12-22 补，谁都不能验自己的活）。",
                 "> 缺现象、结论不是这四个词、缺/错任务号、验收人不对（应为 何锦波/吴伟俊）的，都进本单。", ""]
        if bad:
            lines += ["| 时间 | 验收人(@) | 任务号 | 任务名 | 问题项 | 应验收人（应然） | 证据（消息 id） |",
                      "|---|---|---|---|---|---|---|"]
            for r in bad:
                d = disp_by_id.get(str(r.get("任务号数字") or ""))
                expect = acceptor((d or {}).get("负责人", ""))
                lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
                    short_ts(r), ("@" + r["谁"]) if r.get("谁") else "—",
                    r.get("任务号", "") or "—", str(r.get("任务", "")).replace("|", "/") or "—",
                    "、".join(r.get("对不上") or []),
                    str(expect).replace("|", "/"), r.get("message_id", "")))
        else:
            lines.append("（本月没有对不上的验收）")
        write_lines(f"对不上清单_{mo}.md", lines)

        # 加分候选：扫关键词，列候选不判分
        cand = []
        for m in msgs:
            ts = str(m.get("create_time") or "")
            if ts[:7] != mo:
                continue
            c = str(m.get("content") or "")
            hit = [k for k in ADD_KEYWORDS if k in c]
            if hit:
                cand.append((ts, m, hit))
        cand.sort(key=lambda x: x[0])
        stat["加分候选"] += len(cand)
        lines = [f"# 加分候选 {mo}（小南自动扫描，待小吴核对）", "",
                 "> 口径：只按关键词扫出候选，不判分。关键词：差点 / 避免了 / 幸好 / 感谢 / 多亏 / 在用。", ""]
        if cand:
            lines += ["| 时间 | 发言人 | 命中关键词 | 摘要 | 证据（消息 id） |", "|---|---|---|---|---|"]
            for ts, m, hit in cand:
                summary = clean(str(m.get("content") or "")).replace("\n", " ").replace("|", "/")[:160]
                lines.append("| %s | %s | %s | %s | %s |" % (
                    ts[5:16], m.get("sender", ""), "、".join(hit), summary, m.get("message_id", "")))
        else:
            lines.append("（本月暂无加分候选）")
        write_lines(f"加分候选_{mo}.md", lines)

    counts = {k: sum(1 for r in allrecs if r["type"] == k)
              for k in ("派活", "验收", "问题") + NOTICE_TYPES}
    print("考核证据 %s：新增 %d 条，累计 %d 条（派活 %d / 验收 %d / 问题 %d / 预检 %d / 催验收 %d / 复验 %d / 已提测 %d / 加分提名 %d）" % (
        time.strftime("%Y-%m-%d %H:%M"), added, len(allrecs),
        counts["派活"], counts["验收"], counts["问题"], counts["预检"], counts["催验收"],
        counts["复验"], counts["已提测"], counts["加分提名"]))

    # 派活四件套缺项统计
    miss_cnt = {k: 0 for k in ("承诺完成日", "验收人", "算完成的标志", "禅道任务号")}
    incomplete = []
    for r in disp_all:
        for k in (r.get("缺项") or "").split("、"):
            if k in miss_cnt:
                miss_cnt[k] += 1
        if r.get("四件套") != "齐":
            incomplete.append("%s %s(%s)" % (r.get("负责人", ""), r.get("项目", ""), r.get("缺项", "")))
    print("派活四件套：共 %d 条，齐 %d，缺 %d（承诺完成日缺 %d / 验收人缺 %d / 算完成的标志缺 %d / 禅道任务号缺 %d）" % (
        len(disp_all), len(disp_all) - len(incomplete), len(incomplete),
        miss_cnt["承诺完成日"], miss_cnt["验收人"], miss_cnt["算完成的标志"], miss_cnt["禅道任务号"]))
    if incomplete:
        print("缺项明细：" + "；".join(incomplete))

    # 验收核对统计
    def pcount(label):
        return sum(1 for r in acc_all if any(label in x for x in (r.get("对不上") or [])))
    print("验收核对（应验收人：负责人是吴伟俊→何锦波，其余→吴伟俊）：验收 %d 条，对不上 %d 条（缺现象 %d / 结论不合规 %d / 缺结论 %d / 缺任务号 %d / 任务号对不上派活 %d / 缺验收人 %d / 验收人不对 %d）" % (
        len(acc_all), sum(1 for r in acc_all if r.get("对不上")),
        pcount("缺现象"), pcount("结论不合规"), pcount("缺结论"), pcount("缺任务号"),
        pcount("任务号对不上派活"), pcount("缺验收人"), pcount("验收人不对")))
    print("本月清单：逾期未验 %d 条 / 对不上 %d 条 / 加分候选 %d 条" % (
        stat["逾期未验"], stat["对不上"], stat["加分候选"]))
    return 0


if __name__ == "__main__":
    today_arg = None
    for a in sys.argv[1:]:
        if a.startswith("--today="):
            try:
                today_arg = datetime.strptime(a.split("=", 1)[1], "%Y-%m-%d").date()
            except ValueError:
                pass
    sys.exit(main(regen="--regen" in sys.argv, today=today_arg))
