#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""low_creation_review.py — 公众号「发布前语义复审」闸门（2026-12-04 新增）。

背景：check_creation_originality.py 只做机械自检（数字组数/字数/正则命中），
做不了「这篇哪句话网上搜不到」「有没有为命中正则造的别扭句子」等语义判断。
本脚本把语义复审固化为可验证流程：
  prepare  生成逐篇六问复审卡（含自动抓取的核验线索），status 默认 pending
  fill     写入复审结论（pass / adjusted / na；adjusted 必须写微调内容）
  check    校验全部填完且无 block，退出码 0 才允许推送

规则本体：~/.workbuddy/skills/wechat-low-creation-guard/SKILL.md §4.5
用法：
  python low_creation_review.py prepare --drafts drafts/D.json --date D
  python low_creation_review.py fill --date D --result review_result.json
  python low_creation_review.py check --date D
"""
import argparse
import json
import os
import re
import sys
from collections import Counter

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

QUESTIONS = [
    ("增量问", "这篇里哪一句话是网上搜不到、但可核验的？（写出原句 + 属于四型哪型：反向增量/二次计算/多源交叉/清单化）"),
    ("洗稿问", "与 source 有无连续 ≥15 字相同？有无保留原文核心逻辑只换语序近义词？"),
    ("数字问", "每个数字能否找到来源标注（据…发布）或自行折算？有无编造/疑似不存在的数据？"),
    ("正则痕迹问", "有无为命中 FIRST_HAND 正则而硬塞的别扭句子？（有就删掉改成人话）"),
    ("同质问", "同批次开头 3 句 / 小节结构 / 标题句式 / 跑道是否雷同？"),
    ("AI味问", "有无套话、夸饰、无源归属（研究表明/专家认为/数据显示）？读起来像不像人写的？"),
]
Q_KEYS = [q[0] for q in QUESTIONS]
VALID = {"pass", "adjusted", "na"}

FIRST_HAND = [
    r"作者按.{0,12}日现场核对", r"现场核对", r"实地.{0,6}(核|看|问|拍)",
    r"照着做了.{0,6}天", r"实测", r"我.{0,8}(试|买|吃|走|坐|逛)过",
    r"同一份.{0,10}(元|块).{0,6}(差|比)", r"人均.{0,4}(元|块)",
    r"地铁.{0,6}站.{0,8}(出口|直达)", r"周[一二三四五六日].{0,4}(去|到|排)",
]
SOURCE_MARK = [r"据.{0,12}(发布|数据|统计|报告|通报)", r"来源[^。；\n]{0,12}",
               r"官方.{0,6}(数据|公布)", r"媒体报道"]


def paras_of(art):
    out = []
    for s in art.get("sections", []) or []:
        for p in (s.get("p") or []):
            out.append(p)
    return out


def sentences(text):
    return [x.strip() for x in re.split(r"[。！？!?；;\n]", text) if len(x.strip()) >= 6]


def evidence_of(art):
    text = "".join(paras_of(art))
    return {
        "title": art.get("wx_title") or art.get("title") or "",
        "title_num_groups": len(re.findall(r"\d+(?:\.\d+)?%?", art.get("wx_title") or art.get("title") or "")),
        "char_count": len(text),
        "first_hand_candidates": [s for s in sentences(text) if any(re.search(p, s) for p in FIRST_HAND)][:6],
        "number_sentences": [s for s in sentences(text) if re.search(r"\d", s)][:12],
        "opening_3": sentences(text)[:3],
        "section_titles": [s.get("h", "") for s in (art.get("sections", []) or []) if s.get("h")],
        "source": art.get("source", {}),
    }


def review_path(date):
    return os.path.join("output", date, "low_creation_review.json")


def cmd_prepare(args):
    if not os.path.exists(args.drafts):
        print("稿件不存在:", args.drafts)
        return 1
    d = json.load(open(args.drafts, encoding="utf-8"))
    arts = d.get("articles", []) if isinstance(d, dict) else d
    cards = []
    for i, art in enumerate(arts, 1):
        cards.append({
            "idx": i,
            "evidence": evidence_of(art),
            "review": {q: {"status": "pending", "note": ""} for q in Q_KEYS},
        })
    result = {
        "date": args.date,
        "drafts": args.drafts,
        "questions": [{"key": k, "hint": h} for k, h in QUESTIONS],
        "articles": cards,
        "batch_review": {"status": "pending", "note": "",
                         "hint": "跨篇检查：开头3句/小节结构/标题句式/跑道是否雷同；同日多篇是否跨跑道+间隔≥30分钟"},
    }
    p = review_path(args.date)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(result, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"已生成复审卡：{p}（{len(cards)} 篇 × {len(Q_KEYS)} 问 + 批次 1 问）")
    print("下一步：逐篇阅读正文，用 fill 写入结论；有风险先微调 drafts，再重跑机械自检+质量闸门。")
    return 0


def cmd_fill(args):
    p = review_path(args.date)
    if not os.path.exists(p):
        print("复审卡不存在，先跑 prepare:", p)
        return 1
    data = json.load(open(p, encoding="utf-8"))
    res = json.load(open(args.result, encoding="utf-8")) if os.path.exists(args.result) else None
    if res is None:
        try:
            res = json.loads(args.result)
        except Exception as e:
            print("result 既不是文件也不是 JSON 字符串:", e)
            return 1
    # 结果格式：{"articles": [{"idx":1, "增量问":{"status":"pass","note":"..."}, ...}], "batch": {...}}
    by_idx = {c["idx"]: c for c in data["articles"]}
    for a in res.get("articles", []):
        c = by_idx.get(a.get("idx"))
        if not c:
            continue
        for q in Q_KEYS:
            if q not in a:
                continue
            v = a[q]
            status = v.get("status") if isinstance(v, dict) else v
            note = v.get("note", "") if isinstance(v, dict) else ""
            if status not in VALID:
                print(f"#{a['idx']} {q} 状态非法: {status}（应为 pass/adjusted/na）")
                return 1
            if status == "adjusted" and not note.strip():
                print(f"#{a['idx']} {q} 标 adjusted 但未写微调内容")
                return 1
            c["review"][q] = {"status": status, "note": note}
    if "batch" in res:
        b = res["batch"]
        status = b.get("status") if isinstance(b, dict) else b
        note = b.get("note", "") if isinstance(b, dict) else ""
        if status not in VALID:
            print("batch 状态非法:", status)
            return 1
        if status == "adjusted" and not note.strip():
            print("batch 标 adjusted 但未写微调内容")
            return 1
        data["batch_review"]["status"] = status
        data["batch_review"]["note"] = note
    json.dump(data, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"已写入复审结论：{p}")
    return 0


def cmd_check(args):
    p = review_path(args.date)
    if not os.path.exists(p):
        print("✗ 未找到复审卡，未做语义复审，不许推送。先跑 prepare。")
        return 1
    data = json.load(open(p, encoding="utf-8"))
    bad = []
    for c in data["articles"]:
        title = c["evidence"].get("title", "")[:20]
        for q in Q_KEYS:
            r = c["review"].get(q, {})
            if r.get("status") == "pending":
                bad.append(f"✗ #{c['idx']}《{title}》{q} 未复审（pending）")
        adj = [q for q in Q_KEYS if c["review"].get(q, {}).get("status") == "adjusted"]
        if adj:
            print(f"  注：#{c['idx']} 已微调 {len(adj)} 处：{'、'.join(adj)}（微调后必须重跑机械自检+质量闸门）")
    b = data["batch_review"]
    if b.get("status") == "pending":
        bad.append("✗ 批次跨篇同质检查未做（pending）")
    print("=" * 60)
    print(f"低创语义复审 | {len(data['articles'])} 篇 × {len(Q_KEYS)} 问 | 未完成 {len(bad)}")
    print("=" * 60)
    for x in bad:
        print(x)
    if not bad:
        print("✓ 语义复审完成：六问已逐篇作答并记录，允许进入推送环节")
        print("  提醒：adjusted 项是否已重跑 check_creation_originality.py + check_article_quality.py？")
    print("=" * 60)
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--drafts", required=True)
    p.add_argument("--date", required=True)
    p.set_defaults(func=cmd_prepare)
    p = sub.add_parser("fill")
    p.add_argument("--date", required=True)
    p.add_argument("--result", required=True, help="结论 JSON 文件或内联 JSON 字符串")
    p.set_defaults(func=cmd_fill)
    p = sub.add_parser("check")
    p.add_argument("--date", required=True)
    p.set_defaults(func=cmd_check)
    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
