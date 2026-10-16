# -*- coding: utf-8 -*-
"""
爆款标题 playbook：从公开候选标题中**只归纳修辞技法**（槽位模板），不存可识别原文。
供 rewrite 注入；可选 harvest 增量学习。合规：成稿标题与素材标题连续相同 < 10 字。
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PLAYBOOK = os.path.join(ROOT, "data", "title_playbook.json")
MAX_PATTERNS = 48
TITLE_OVERLAP_LIMIT = 10


def load():
    if not os.path.exists(PLAYBOOK):
        return {"version": 1, "patterns": [], "own_hits": [], "forbidden_verbatim": []}
    with open(PLAYBOOK, encoding="utf-8") as fh:
        return json.load(fh)


def save(data):
    os.makedirs(os.path.dirname(PLAYBOOK), exist_ok=True)
    with open(PLAYBOOK, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)


def max_overlap(a, b, limit=TITLE_OVERLAP_LIMIT):
    a = re.sub(r"\s+", "", a or "")
    b = re.sub(r"\s+", "", b or "")
    if len(a) < 6 or len(b) < 6:
        return 0
    lim = min(limit, len(a), len(b))
    subs = {b[i:i + lim] for i in range(len(b) - lim + 1)}
    for i in range(len(a) - lim + 1):
        if a[i:i + lim] in subs:
            return lim
    for n in range(lim - 1, 5, -1):
        subs = {b[i:i + n] for i in range(len(b) - n + 1)}
        for i in range(len(a) - n + 1):
            if a[i:i + n] in subs:
                return n
    return 0


def title_ok(our_title, source_title, playbook=None):
    """成稿标题是否相对素材标题足够「改写」。"""
    if max_overlap(our_title, source_title) >= TITLE_OVERLAP_LIMIT:
        return False, "与素材标题连续相同 ≥%d 字" % TITLE_OVERLAP_LIMIT
    pb = playbook or load()
    for v in pb.get("forbidden_verbatim") or []:
        if v and max_overlap(our_title, v) >= 8:
            return False, "与 playbook 禁用片段过近"
    return True, ""


def prompt_block(theme=""):
    pb = load()
    lines = ["【爆款标题 playbook · 只模仿技法，禁止抄袭】",
             "- 可以学：句式结构、数字密度、反差、设问、情绪词、地域锚点。",
             "- 禁止：复制素材标题或他人标题连续 %d 字以上；禁止照搬 playbook 外的完整现成标题。" % TITLE_OVERLAP_LIMIT,
             "- wx_title ≤30 字，要有「点进去」的冲动：具体数字/场景 + 悬念或反差。"]
    pats = pb.get("patterns") or []
    if theme:
        pats = [p for p in pats if theme in (p.get("themes") or [])] or pats
    for p in pats[:12]:
        lines.append("  · [%s] %s → %s" % (p.get("id", ""), p.get("name", ""), p.get("template", "")))
    hits = pb.get("own_hits") or []
    if hits:
        lines.append("- 本号历史高打开标题结构（仅作风格参考，勿复用原句）：")
        for h in hits[-5:]:
            lines.append("  · " + (h.get("structure") or h.get("wx_title") or "")[:80])
    return "\n".join(lines)


def merge_patterns(new_items):
    pb = load()
    existing = {p.get("id"): p for p in pb.get("patterns") or []}
    for p in new_items or []:
        pid = (p.get("id") or "").strip() or re.sub(r"\W+", "_", p.get("name", "p"))[:24]
        p["id"] = pid
        p.setdefault("source", "learned")
        if pid in existing:
            existing[pid]["template"] = p.get("template") or existing[pid].get("template")
            existing[pid]["learned_at"] = p.get("learned_at")
        else:
            existing[pid] = p
    pb["patterns"] = list(existing.values())[-MAX_PATTERNS:]
    save(pb)
    return len(new_items or [])


def harvest(date, top=35, channel=None):
    """从 candidates_merged 归纳抽象技法（不写入原文标题）。"""
    sys.path.insert(0, HERE)
    import llm  # noqa: E402

    ch = channel or llm.pick_channel()
    if not ch:
        print("title_playbook harvest：无 LLM，跳过")
        return 0
    merged = os.path.join(ROOT, "candidates_merged", "%s.json" % date)
    if not os.path.exists(merged):
        print("无 %s" % merged)
        return 0
    cands = json.load(open(merged, encoding="utf-8")).get("candidates", [])
    cands.sort(key=lambda x: -(x.get("best_score") or 0))
    samples = [(c.get("title") or "")[:60] for c in cands[:top] if c.get("title")]
    if len(samples) < 5:
        return 0
    prompt = (
        "下面是当日新闻/资讯标题列表，仅用于分析「标题修辞」，不是让你转载。\n"
        "请归纳 3～5 条**抽象**爆款技法，输出 JSON：\n"
        '{"patterns":[{"id":"英文短id","name":"四字技法名","template":"槽位模板，用「」占位，不要写任何列表里的原句",'
        '"themes":["美食探店|知识大学|美食教程|游玩攻略 中选1-3个"]}]}\n'
        "硬性要求：template 里不得出现样本标题连续 6 字以上的片段；不得输出 samples 原文。\n\n"
        "样本（勿写入输出）：\n- " + "\n- ".join(samples[:25])
    )
    try:
        out = llm.chat_json([{"role": "user", "content": prompt}], temperature=0.3, max_tokens=1200, channel=ch)
        items = out.get("patterns") or []
        for p in items:
            p["learned_at"] = date
        n = merge_patterns(items)
        print("title_playbook：新归纳 %d 条技法（累计 %d）" % (n, len(load().get("patterns", []))))
        return n
    except Exception as e:
        print("title_playbook harvest 失败：%s" % e)
        return 0


def refine_titles(art, cand, channel, tries=2):
    """二次润色标题字段，仍过 title_ok。"""
    sys.path.insert(0, HERE)
    import llm  # noqa: E402

    src = cand.get("title") or ""
    theme = cand.get("best_theme") or art.get("theme") or ""
    block = prompt_block(theme)
    base = {
        "title": art.get("title"),
        "wx_title": art.get("wx_title"),
        "subtitle": art.get("subtitle"),
    }
    prompt = (
        "%s\n\n"
        "根据下面成稿摘要，只优化 title / wx_title / subtitle，提升点击欲，保持事实不变。\n"
        "素材原标题（禁止连续抄袭）：%s\n"
        "成稿主题：%s\n"
        "当前标题：%s\n"
        "正文首段摘要：%s\n\n"
        "只输出 JSON：{\"title\":\"\",\"wx_title\":\"\",\"subtitle\":\"\"}"
        % (block, src[:80], theme, json.dumps(base, ensure_ascii=False),
           " ".join(art.get("lead") or [])[:200])
    )
    for _ in range(tries):
        try:
            out = llm.chat_json([{"role": "user", "content": prompt}],
                                temperature=0.85, max_tokens=512, channel=channel)
        except Exception:
            continue
        ok = True
        for k in ("title", "wx_title", "subtitle"):
            if out.get(k):
                art[k] = out[k].strip()
        for field in ("wx_title", "title"):
            good, msg = title_ok(art.get(field) or "", src)
            if not good:
                ok = False
                break
        if ok and len(art.get("wx_title") or "") <= 30:
            return art
    return art


def record_own_hit(wx_title, theme, structure_note=""):
    """本号发布后手动或脚本登记「结构」供后续模仿（非他人标题）。"""
    pb = load()
    pb.setdefault("own_hits", []).append({
        "wx_title": wx_title[:30],
        "theme": theme,
        "structure": structure_note or wx_title[:30],
    })
    pb["own_hits"] = pb["own_hits"][-30:]
    save(pb)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--harvest", metavar="DATE", help="从 candidates_merged 归纳技法")
    ap.add_argument("--show", action="store_true", help="打印 prompt 块")
    ap.add_argument("--record", nargs=2, metavar=("WX_TITLE", "THEME"), help="登记本号爆款结构")
    args = ap.parse_args()
    if args.harvest:
        harvest(args.harvest)
    elif args.record:
        record_own_hit(args.record[0], args.record[1])
        print("已登记 own_hits")
    elif args.show:
        print(prompt_block())
    else:
        ap.print_help()
