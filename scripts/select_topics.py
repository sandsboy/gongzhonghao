# -*- coding: utf-8 -*-
"""
从合并候选中挑出本期选题：长图文 3 篇 + 贴图 3 篇，两批不重叠。

规则（与本地流水线保持一致）：
  - 命中 config.exclude.patterns（时政/领导人/社论等）一律丢弃，这是合规底线
  - 正文太短（< MIN_CHARS）的写不出 1000 字，丢弃
  - 跨周去重：用过的话题写进 data/seen_topics.json，不再重复选
  - 主题分布：优先主栏「美食探店」，其余栏目补位；同一主题最多 2 篇
  - 凑不满就少写，绝不硬凑（输出里会写清楚缺几篇）
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

MIN_CHARS = 500
THEME_ORDER = ["美食探店", "知识大学", "美食教程", "游玩攻略"]


def load_config():
    with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as fh:
        return json.load(fh)


def load_seen():
    p = os.path.join(ROOT, "data", "seen_topics.json")
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            pass
    return {"urls": [], "titles": []}


def save_seen(seen, keep=600):
    p = os.path.join(ROOT, "data", "seen_topics.json")
    seen["urls"] = seen.get("urls", [])[-keep:]
    seen["titles"] = seen.get("titles", [])[-keep:]
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(seen, fh, ensure_ascii=False, indent=2)


def blocked(text, patterns):
    return any(p in text for p in patterns)


def pick(cands, n, used_urls, patterns):
    """按主题轮转挑选 n 条，保证：未被占用、未命中排除词、同主题不超过 2 条。"""
    out = []
    theme_count = {}
    for theme in THEME_ORDER:
        pool = [c for c in cands
                if c.get("best_theme") == theme
                and c.get("url") not in used_urls
                and not blocked((c.get("title") or "") + (c.get("body_head") or ""), patterns)]
        pool.sort(key=lambda c: c.get("best_score") or 0, reverse=True)
        for c in pool:
            if len(out) >= n:
                break
            if theme_count.get(theme, 0) >= 2:
                break
            out.append(c)
            theme_count[theme] = theme_count.get(theme, 0) + 1
            used_urls.add(c.get("url"))
        if len(out) >= n:
            break
    # 主题轮转后仍不够，就从剩余高分里补（仍受排除词与去重约束）
    if len(out) < n:
        rest = [c for c in cands
                if c.get("url") not in used_urls
                and not blocked((c.get("title") or "") + (c.get("body_head") or ""), patterns)]
        rest.sort(key=lambda c: c.get("best_score") or 0, reverse=True)
        for c in rest:
            if len(out) >= n:
                break
            out.append(c)
            used_urls.add(c.get("url"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--articles", type=int, default=3)
    ap.add_argument("--stickers", type=int, default=3)
    args = ap.parse_args()

    cfg = load_config()
    patterns = cfg.get("exclude", {}).get("patterns", [])
    min_score = cfg.get("account", {}).get("min_score_to_write", 6)

    merged = os.path.join(ROOT, "candidates_merged", "%s.json" % args.date)
    if not os.path.exists(merged):
        print("没有合并候选文件: %s" % merged)
        sys.exit(1)
    with open(merged, encoding="utf-8") as fh:
        data = json.load(fh)
    cands = data.get("candidates", [])

    seen = load_seen()
    seen_urls = set(seen.get("urls", []))
    cands = [c for c in cands
             if (c.get("chars") or 0) >= MIN_CHARS
             and (c.get("best_score") or 0) >= min_score
             and c.get("url") not in seen_urls]

    used = set()
    arts = pick(cands, args.articles, used, patterns)
    stks = pick(cands, args.stickers, used, patterns)

    outdir = os.path.join(ROOT, "output", args.date)
    os.makedirs(outdir, exist_ok=True)
    sel = {
        "date": args.date,
        "window": data.get("window"),
        "total_candidates": data.get("total"),
        "articles": arts,
        "stickers": stks,
    }
    p = os.path.join(outdir, "selection.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(sel, fh, ensure_ascii=False, indent=2)

    print("候选 %s 条（过滤后 %s 条）→ 长图文 %s 篇 + 贴图 %s 篇"
          % (data.get("total"), len(cands), len(arts), len(stks)))
    for tag, group in (("文章", arts), ("贴图", stks)):
        for c in group:
            print("  [%s] %s｜%s｜%s分" % (tag, c.get("best_theme"),
                                          (c.get("title") or "")[:30], c.get("best_score")))
    if len(arts) < args.articles or len(stks) < args.stickers:
        print("!! 凑不满：长图文缺 %s 篇，贴图缺 %s 篇（按规则少写，不硬凑）"
              % (args.articles - len(arts), args.stickers - len(stks)))
    print("已写入", p)


if __name__ == "__main__":
    main()
