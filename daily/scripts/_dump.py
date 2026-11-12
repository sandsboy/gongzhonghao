# -*- coding: utf-8 -*-
"""按标题关键词 dump 当天四源原文全文，输出到 <ROOT>/_pickbody.txt

用法（Bash）：
  python scripts/_dump.py --date 2026-09-28 --kw "千年古渡,玉出红山,品蟹"
可选：
  --src rmrb,jkb,kp,wx,ct（默认全部；ct=中国旅游报，2026-10-09 补入）
  --out 自定义输出文件
说明：标题用「包含匹配」，一个关键词可命中多篇；命中的全部正文按来源顺序输出。
（替代已丢失的旧版 _dump.py + _pick.json 方案，关键词直接命令行传，不再依赖外部 json）
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIRS = {"rmrb": "raw", "jkb": "raw_jkb", "kp": "raw_kp", "wx": "raw_wx",
            "ct": "raw_ct", "cn": "raw_cn", "ccdy": "raw_ccdy"}


def load(src, date):
    path = os.path.join(ROOT, SRC_DIRS[src], "%s.json" % date)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        return data.get("articles", [])
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True, help="YYYY-MM-DD")
    ap.add_argument("--kw", required=True, help="标题关键词，逗号分隔，包含匹配")
    ap.add_argument("--src", default="rmrb,jkb,kp,wx,ct,cn,ccdy")
    ap.add_argument("--out", default=os.path.join(ROOT, "_pickbody.txt"))
    args = ap.parse_args()

    kws = [k.strip() for k in args.kw.split(",") if k.strip()]
    srcs = [s.strip() for s in args.src.split(",") if s.strip() in SRC_DIRS]

    lines, n = [], 0
    for src in srcs:
        for a in load(src, args.date):
            title = a.get("title", "")
            if not any(k in title for k in kws):
                continue
            n += 1
            lines.append("=" * 78)
            lines.append("[%s] %s" % (src, title))
            lines.append("版面/来源: %s | 字数: %s | URL: %s" % (a.get("page", ""), a.get("chars", ""), a.get("url", "")))
            if a.get("lead"):
                lines.append("【导语】" + str(a["lead"]))
            lines.append("-" * 78)
            lines.append(a.get("body", "") or "(正文为空)")
            lines.append("")

    text = "\n".join(lines) if lines else "没有命中任何文章，检查关键词。\n"
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(text)
    print("命中 %d 篇 → %s" % (n, args.out))
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main())
