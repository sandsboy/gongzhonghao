# -*- coding: utf-8 -*-
"""生成仓库根目录 LATEST.md：指向最新一期、按序号排列、可直接打开 HTML 复制排版。"""
import argparse
import glob
import json
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pick_latest_date(explicit):
    if explicit:
        return explicit
    dates = []
    for p in glob.glob(os.path.join(ROOT, "output", "*", "manifest.json")):
        d = os.path.basename(os.path.dirname(p))
        if len(d) == 10 and d[4] == "-":
            dates.append(d)
    return max(dates) if dates else ""


def load_selection(date):
    p = os.path.join(ROOT, "output", date, "selection.json")
    if not os.path.exists(p):
        return [], []
    try:
        sel = json.load(open(p, encoding="utf-8"))
    except Exception:
        return [], []
    return sel.get("articles") or [], sel.get("stickers") or []


def list_html_articles(date):
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, "output", date, "[0-9]*_*.html"))):
        if os.path.basename(p) == "index.html":
            continue
        out.append(os.path.relpath(p, ROOT).replace("\\", "/"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="", help="YYYY-MM-DD，默认取 output 下最新一期")
    args = ap.parse_args()

    date = pick_latest_date(args.date.strip())
    if not date:
        print("无 output/<日期>/ 产物，跳过 LATEST.md")
        return 0

    manifest_path = os.path.join(ROOT, "output", date, "manifest.json")
    manifest = {}
    if os.path.exists(manifest_path):
        try:
            manifest = json.load(open(manifest_path, encoding="utf-8"))
        except Exception:
            pass

    art_sel, stk_sel = load_selection(date)
    html_files = list_html_articles(date)
    stickers_index = "output/%s/stickers/index.html" % date
    has_stickers = os.path.exists(os.path.join(ROOT, stickers_index))

    lines = [
        "# 最新一期成稿（复制用）",
        "",
        "| 项 | 值 |",
        "|---|---|",
        "| 日期 | `%s` |" % date,
        "| 生成时间 | %s |" % (manifest.get("generated_at") or "—"),
        "| 长图文 | %s 篇 |" % manifest.get("articles", len(html_files)),
        "| 贴图 | %s 篇 |" % manifest.get("stickers", len(stk_sel)),
        "",
        "## 怎么用",
        "",
        "1. 打开下面某一篇的 **HTML 链接**（在 GitHub 上点文件 → Raw 或 Clone 到本地用浏览器打开）。",
        "2. 页面内 **Ctrl+A 全选 → Ctrl+C**，粘贴到公众号编辑器。",
        "3. 总目录页：[output/%s/index.html](output/%s/index.html)" % (date, date),
        "",
        "## 长图文（按序号，高分选题优先）",
        "",
    ]

    for i, path in enumerate(html_files, 1):
        title = os.path.basename(path)
        score = ""
        if i - 1 < len(art_sel):
            sc = art_sel[i - 1].get("best_score")
            theme = art_sel[i - 1].get("best_theme", "")
            if sc is not None:
                score = " · 选题分 %s · %s" % (sc, theme)
        lines.append("%d. [%s](%s)%s" % (i, title, path, score))

    if not html_files:
        lines.append("_（本期无长图文 HTML，可能改写未产出）_")

    lines.extend(["", "## 贴图（图卡 + 配套文案）", ""])
    if has_stickers:
        lines.append("1. [图卡目录 index](%s)" % stickers_index)
        for j, c in enumerate(stk_sel, 2):
            sc = c.get("best_score")
            extra = (" · 选题分 %s" % sc) if sc is not None else ""
            lines.append("%d. %s%s" % (j, (c.get("title") or "")[:60], extra))
    else:
        lines.append("_（未生成贴图图卡，检查 workflow 是否安装 fonts-noto-cjk）_")

    degraded = manifest.get("degraded") or []
    if degraded:
        lines.extend(["", "## 备注", ""])
        for d in degraded:
            lines.append("- %s" % d)

    lines.extend([
        "",
        "---",
        "_由 `scripts/update_latest_index.py` 在 Actions 流水线末尾自动更新。_",
        "",
    ])

    out_path = os.path.join(ROOT, "LATEST.md")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print("LATEST.md → %s（日期 %s）" % (out_path, date))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
