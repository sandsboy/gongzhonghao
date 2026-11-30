"""把广告块自动插进文章模式的排版里（用户 2026-10-19：文章模式要方便广告自动穿插）。

前提：build_html.py 渲染时会在小节之间埋 `<!-- AD_SLOT_n -->` 注释锚点，
并把锚点清单写进 `output/<日期>/ad_slots.json`（含每篇的段落数/图数/字数/插入点）。

用法：
  # 1) 预览：把广告插进 HTML（可反复跑，跑前自动清掉上一次插入的块）
  python scripts/insert_ads.py --date 2026-10-19 --ads ads.json
  # 2) 连推送给公众号的 payload 一起插（章节末尾，广告随正文一起进草稿箱）
  python scripts/insert_ads.py --date 2026-10-19 --ads ads.json --payload-dir wechat_payload/2026-10-19
  # 3) 不给广告内容，只看锚点位置
  python scripts/insert_ads.py --date 2026-10-19

ads.json 支持两种写法：
  ["<section>广告A</section>", "<section>广告B</section>"]        # 按插入点顺序依次填
  [{"slot": 1, "html": "<section>广告A</section>"}, ...]            # 指定插到第几个插入点

说明：微信编辑器会忽略 HTML 注释，所以粘贴到后台时锚点不会显示；
广告块用 `<section data-ad-slot="n">…</section>` 包住，便于再次运行脚本时精确替换。
"""
import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_ads(path):
    if not path:
        return {}
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        return {int(k): v for k, v in data.items()}
    if isinstance(data, list):
        if data and isinstance(data[0], dict):
            return {int(d["slot"]): d.get("html", "") for d in data}
        return {i + 1: h for i, h in enumerate(data)}
    return {}


def clean_injected(html):
    """去掉上一次插入的广告块，保证脚本可重复执行。"""
    return re.sub(r'<section data-ad-slot="\d+"[^>]*>.*?</section>', "", html, flags=re.S)


def inject_html(path, slots, ads, dry_run=False):
    with open(path, encoding="utf-8") as fh:
        html = fh.read()
    html = clean_injected(html)
    hit = []
    for s in slots:
        n = s["n"]
        anchor = "<!-- AD_SLOT_%d -->" % n
        if anchor not in html:
            continue
        body = (ads.get(n) or "").strip()
        block = ('\n<section data-ad-slot="%d" style="margin:20px 0;">%s</section>\n' % (n, body)) if body else ""
        html = html.replace(anchor, anchor + block)
        hit.append((n, bool(body)))
    if not dry_run and hit:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(html)
    return hit


def inject_payload(payload_path, slots, ads, dry_run=False):
    with open(payload_path, encoding="utf-8") as fh:
        payload = json.load(fh)
    chapters = payload.get("chapters") or []
    blocks = payload.get("ad_blocks")
    if blocks:  # 清掉上次插入的
        for ch in chapters:
            ch["blocks"] = [b for b in ch.get("blocks", []) if not b.get("_ad")]
        payload.pop("ad_blocks", None)
    hit = []
    for s in slots:
        n = s["n"]
        body = (ads.get(n) or "").strip()
        if not body:
            continue
        idx = s["after_section"] - 1
        if 0 <= idx < len(chapters):
            chapters[idx].setdefault("blocks", []).append(
                {"type": "paragraph", "content": body, "_ad": n})
            hit.append(n)
    if not dry_run and hit:
        payload["ad_blocks"] = hit
        with open(payload_path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
    return hit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--ads", default="")
    ap.add_argument("--payload-dir", default="")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    slots_file = os.path.join(ROOT, "output", args.date, "ad_slots.json")
    if not os.path.exists(slots_file):
        print("找不到 %s，先跑 build_html.py 生成锚点" % slots_file)
        sys.exit(1)
    info = json.load(open(slots_file, encoding="utf-8"))
    ads = load_ads(args.ads)

    total = 0
    for art in info.get("articles", []):
        slots = art.get("slots") or []
        path = os.path.join(ROOT, "output", args.date, art["file"])
        hit = inject_html(path, slots, ads, args.dry_run)
        total += sum(1 for _, ok in hit if ok)
        print("%-28s 插入点 %d 个｜已填 %d｜%d 段 / %d 图 / %d 字"
              % (art["title"][:14], len(slots), sum(1 for _, ok in hit if ok),
                 art.get("paragraphs", 0), art.get("images", 0), art.get("chars", 0)))
        for n, ok in hit:
            print("    AD_SLOT_%d  %s（第 %d 节后：%s）"
                  % (n, "已插入广告" if ok else "空位", slots[n - 1]["after_section"],
                     slots[n - 1].get("heading", "")))

    if args.payload_dir:
        pdir = os.path.join(ROOT, args.payload_dir)
        for art in info.get("articles", []):
            cand = glob.glob(os.path.join(pdir, "*_article_*.json"))
            if not cand:
                break
            for cp in cand:
                pn = inject_payload(cp, art.get("slots") or [], ads, args.dry_run)
                print("payload %s → 插入 %s" % (os.path.basename(cp), pn or "无广告内容"))

    if not ads:
        print("（未提供 --ads，只做了锚点检查；把广告 HTML 写进 ads.json 再跑一次即可插入）")
    else:
        print("共插入 %d 处广告%s" % (total, "（dry-run 未落盘）" if args.dry_run else ""))


if __name__ == "__main__":
    main()
