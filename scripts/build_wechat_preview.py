"""把 wechat_payload 渲染成「模拟公众号排版」的本地预览页。

用途：官方接口通道只推 HTML 正文，没法在推之前肉眼确认段落感/小标题层级。
本脚本直接复用 wechat_draft_push.build_html（同一套样式常量），所见即所得。

用法：
  & '<PY>' scripts/build_wechat_preview.py --payload-dir wechat_payload/<日期>
  & '<PY>' scripts/build_wechat_preview.py --payload wechat_payload/<日期>/xxx_article_1.json
输出：output/<日期>/wechat_preview.html
"""
import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wechat_draft_push as W  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>公众号排版预览 {date}</title>
<style>
 body{{margin:0;padding:24px 0;background:#ededed;font-family:-apple-system,
  "PingFang SC","Microsoft YaHei",sans-serif;}}
 .phone{{width:414px;margin:0 auto 32px;background:#fff;border-radius:14px;
  box-shadow:0 2px 16px rgba(0,0,0,.12);overflow:hidden;}}
 .hd{{padding:26px 20px 14px;border-bottom:1px solid #f0f0f0;}}
 .hd h1{{margin:0 0 12px;font-size:22px;line-height:1.4;color:#222;font-weight:bold;}}
 .hd .meta{{font-size:13px;color:#9a9a9a;}}
 .bd{{padding:20px 20px 32px;}}
 .bd img{{max-width:100%;height:auto;}}
 .split{{width:414px;margin:0 auto 24px;text-align:center;font-size:13px;color:#8a8a8a;}}
</style></head><body>
{body}
</body></html>"""


def render_one(payload_path):
    p = json.load(open(payload_path, encoding="utf-8"))
    cache = {}
    for ch in p.get("chapters", []):
        for b in ch.get("blocks", []):
            if b.get("type") == "image" and b.get("url"):
                cache[b["url"]] = b["url"]  # 预览直接用原直链，不上传微信
    return ('<div class="phone"><div class="hd"><h1>%s</h1>'
            '<div class="meta">%s</div></div><div class="bd">%s</div></div>'
            % (W.esc(p.get("title", "")),
               W.esc("吃喝玩乐GOO"),
               W.build_html(p, None, cache)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--payload", help="单个 payload json")
    ap.add_argument("--payload-dir", help="整个日期目录（只取 *_article_*）")
    ap.add_argument("--out", help="输出 html 路径，默认 output/<日期>/wechat_preview.html")
    a = ap.parse_args()

    if a.payload:
        files = [a.payload]
    elif a.payload_dir:
        files = sorted(glob.glob(os.path.join(a.payload_dir, "*_article_*.json")))
    else:
        print("需要 --payload 或 --payload-dir")
        return 1
    if not files:
        print("没找到 payload")
        return 1

    date = os.path.basename(os.path.dirname(os.path.abspath(files[0])))
    body = "".join(render_one(f) for f in files)
    out = a.out or os.path.join(ROOT, "output", date, "wechat_preview.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    html = PAGE.format(date=date, body=body)
    open(out, "w", encoding="utf-8").write(html)
    print("预览已生成：%s（%d 篇）" % (out, len(files)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
