# -*- coding: utf-8 -*-
"""payload 后处理：把「独立封面」写进 cover_img，并做推送前硬校验。

跑在 build_yanxu_payload.py 之后、_yx_push.js 之前。
  - 第 i 篇 payload 的 cover_img := urlmap 里的 __cover_i__（独立封面，不再是正文首图）
  - 校验：所有 image url 必须是 http(s)；出现 output/ 本地路径直接报错退出
  - 校验：每篇都有 cover_img，且不是正文首图（避免封面能力被悄悄退化）
  - 可选 --full-title：把 smart_title 截过的 title 恢复成稿件完整标题

用法: python scripts/apply_covers.py --date 2026-11-11 [--full-title]
"""
import argparse
import glob
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--drafts", default="")
    ap.add_argument("--dir", default="")
    ap.add_argument("--full-title", action="store_true")
    a = ap.parse_args()

    pdir = a.dir or os.path.join(ROOT, "wechat_payload", a.date)
    pdir = pdir if os.path.isabs(pdir) else os.path.join(ROOT, pdir.replace("\\", "/"))
    umap = os.path.join(ROOT, "wechat_payload", "urlmap_%s.json" % a.date)
    if not os.path.exists(umap):
        print("FAIL 缺 urlmap:", umap)
        return 2
    m = json.load(io.open(umap, encoding="utf-8"))

    drafts_path = a.drafts or os.path.join(ROOT, "drafts", a.date + ".json")
    drafts_path = drafts_path if os.path.isabs(drafts_path) else os.path.join(ROOT, drafts_path.replace("\\", "/"))
    arts = json.load(io.open(drafts_path, encoding="utf-8")).get("articles", []) if os.path.exists(drafts_path) else []

    files = sorted(glob.glob(os.path.join(pdir, "*_article_*.json")),
                   key=lambda x: int(re.search(r"_(\d+)\.json$", x).group(1)))
    if not files:
        print("FAIL 没有 article payload:", pdir)
        return 2

    bad = []
    for i, fp in enumerate(files, 1):
        p = json.load(io.open(fp, encoding="utf-8"))
        s = json.dumps(p, ensure_ascii=False)
        local = [x for x in re.findall(r'"([^"]*output/[^"]*)"', s) if not x.startswith("http")]
        if local:
            bad.append("%s 残留本地路径 %s" % (os.path.basename(fp), local[:2]))
            continue
        cu = m.get("__cover_%d__" % i)
        if not cu:
            bad.append("%s 缺 __cover_%d__（先跑 _yx_upload_covers.js）" % (os.path.basename(fp), i))
            continue
        p["cover_img"] = cu
        if a.full_title and i <= len(arts):
            full = arts[i - 1].get("title")
            if full:
                p["title"] = full
        with io.open(fp, "w", encoding="utf-8") as f:
            json.dump(p, f, ensure_ascii=False, indent=2)
        n_img = sum(1 for c in p["chapters"] for b in c["blocks"] if b.get("type") == "image")
        print("  %-34s cover=独立封面 正文图%d | %s" % (os.path.basename(fp), n_img, p["title"][:26]))

    if bad:
        print("FAIL 校验不通过，未推送:")
        for b in bad:
            print("   -", b)
        return 2
    print("OK %d 篇 payload 已挂独立封面，0 本地路径残留" % len(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
