# -*- coding: utf-8 -*-
"""改写稿与原文的连续重合自检（改写硬规则：不得出现与原文连续 15 字以上相同的片段）

用法（Bash）：
  python scripts/_overlap_check.py --date 2026-09-28
  python scripts/_overlap_check.py --date 2026-09-28 --minlen 15 --drafts a.json,b.json

逻辑：
  1. 读当天全部 drafts（默认 drafts/<date>*.json），把 lead / subtitle / sections(h,p) / tips / ending 拼成待检文本；
  2. 用每篇文章 source.url 在四个 raw 来源里反查原文（找不到就退回按来源全量比对）；
  3. 滑动窗口取待检文本的 N-gram，命中原文则记为一处重合；
  4. 输出报告到 stdout 与 <ROOT>/_overlap_<date>.txt，有重合时 exit code = 1。

（替代已丢失的旧版 _overlap_check.py；日期不再硬编码，直接 --date 传入）
"""
import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIRS = ["raw", "raw_jkb", "raw_kp", "raw_wx", "raw_ct", "raw_cn", "raw_ccdy"]

PUNCT = re.compile(
    r"[\s\u3000·,，.。!！?？;；:：\"'“”‘’()（）\[\]【】<>《》—\-…、~～|/\\*#]+"
)


def clean(s):
    """去掉空白与标点，只留实义字符（避免标点差异导致漏检/误检）"""
    return PUNCT.sub("", s or "")


def load_raw(date, days=1):
    """按日期窗口加载原文（周更素材跨 8 天，多篇稿件来源日期不同）。"""
    import datetime
    # 2026-11-12：同日追加批次目录是 2026-11-12-2 这类带后缀日期，
    # 素材窗口仍按前 10 位的自然日回溯。
    base = datetime.date.fromisoformat(date[:10])
    dates = [(base - datetime.timedelta(days=k)).strftime("%Y-%m-%d") for k in range(max(1, days))]
    arts = []
    for d in RAW_DIRS:
        for ds in dates:
            p = os.path.join(ROOT, d, "%s.json" % ds)
            if not os.path.exists(p):
                continue
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            items = data.get("articles", []) if isinstance(data, dict) else data
            for a in items:
                arts.append(a)
    return arts


def article_text(a):
    parts = []
    parts.extend(a.get("lead") or [])
    parts.append(a.get("subtitle") or "")
    for s in a.get("sections") or []:
        parts.append(s.get("h") or "")
        parts.extend(s.get("p") or [])
    parts.extend(a.get("tips") or [])
    parts.append(a.get("ending") or "")
    return clean("".join(parts))


def ngrams(text, n):
    return {text[i:i + n] for i in range(len(text) - n + 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--minlen", type=int, default=15)
    ap.add_argument("--days", type=int, default=8, help="原文回溯天数（周更窗口 8 天）")
    ap.add_argument("--drafts", default=None, help="逗号分隔；默认 drafts/<date>*.json")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    if args.drafts:
        files = [os.path.join(ROOT, "drafts", f.strip()) if not os.path.isabs(f.strip())
                 else f.strip() for f in args.drafts.split(",")]
    else:
        files = sorted(glob.glob(os.path.join(ROOT, "drafts", "%s*.json" % args.date)))
    if not files:
        print("没有找到 drafts 文件：%s" % args.date)
        return 2

    raws = load_raw(args.date, args.days)
    raw_by_url = {a.get("url"): clean(a.get("body", "")) for a in raws if a.get("url")}
    all_raw = "\n".join(clean(a.get("body", "")) for a in raws)

    report, total = [], 0
    for fp in files:
        with open(fp, encoding="utf-8") as f:
            d = json.load(f)
        report.append("=" * 70)
        report.append("稿件：%s" % os.path.basename(fp))
        for a in d.get("articles", []):
            url = (a.get("source") or {}).get("url")
            ref = raw_by_url.get(url) or ""
            refname = "按URL命中原文" if ref else "URL未命中，退回全量比对"
            if not ref:
                ref = all_raw
            grams = ngrams(ref, args.minlen)
            txt = article_text(a)
            hits, i = [], 0
            while i <= len(txt) - args.minlen:
                g = txt[i:i + args.minlen]
                if g in grams:
                    # 向右扩展成最长重合串
                    j = args.minlen
                    while i + j < len(txt) and txt[i:i + j + 1] in ref:
                        j += 1
                    hits.append(txt[i:i + j])
                    i += j
                else:
                    i += 1
            total += len(hits)
            report.append("-" * 70)
            report.append("  [%s] %s" % (a.get("theme"), a.get("title")))
            report.append("  参照：%s（原文 %d 字）" % (refname, len(ref)))
            if hits:
                report.append("  重合 %d 处：" % len(hits))
                for h in hits:
                    report.append("    · %s" % h)
            else:
                report.append("  PASS：无 %d 字以上连续重合" % args.minlen)

    report.append("=" * 70)
    verdict = "PASS（全部稿件无 %d 字以上重合）" % args.minlen if total == 0 else \
        "FAIL：共 %d 处重合，需逐处改写后再渲染" % total
    report.append(verdict)

    text = "\n".join(report)
    out = args.out or os.path.join(ROOT, "_overlap_%s.txt" % args.date)
    with open(out, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print(text)
    print("\n报告已写入 %s" % out)
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
