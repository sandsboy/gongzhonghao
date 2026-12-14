#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 12-14 的 MCP blocks payload 转成 wechat_draft_push.py 期望的旧版结构。
MCP:  {title, abstract, cover_img, blocks:[{type,content|data.url|data.items}]}
直连: {title, abstract, cover_img, author, chapters:[{title, blocks:[{type,content|url}]}]}
图片保持公网 URL（read_image 会 http 下载再 uploadimg 换微信 URL）。
"""
import json, os, sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

SRC = "wechat_payload/mcp_2026-12-14"
DST = "wechat_payload/direct_2026-12-14"
AUTHOR = "吃喝玩乐GOO"


def convert(p):
    chapters = []
    cur = {"title": "", "blocks": []}
    for b in p["blocks"]:
        t = b["type"]
        if t == "heading":
            # 新章节
            if cur["blocks"]:
                chapters.append(cur)
            cur = {"title": b.get("content", ""), "blocks": []}
        elif t == "image":
            cur["blocks"].append({"type": "image", "url": b["data"]["url"]})
        elif t == "list":
            cur["blocks"].append({"type": "list", "style": b["data"].get("style", "unordered"),
                                  "items": b["data"]["items"]})
        elif t in ("lead", "paragraph", "quote"):
            cur["blocks"].append({"type": t, "content": b.get("content", "")})
        # end 忽略
    if cur["blocks"]:
        chapters.append(cur)
    return {
        "title": p["title"],
        "abstract": p["abstract"],
        "cover_img": p["cover_img"],
        "author": AUTHOR,
        "chapters": chapters,
    }


def main():
    os.makedirs(DST, exist_ok=True)
    for i in range(1, 6):
        p = json.load(open(f"{SRC}/article_{i}.json", encoding="utf-8"))
        d = convert(p)
        json.dump(d, open(f"{DST}/article_{i}.json", "w", encoding="utf-8"),
                  ensure_ascii=False, indent=2)
        n_img = sum(1 for c in d["chapters"] for b in c["blocks"] if b["type"] == "image")
        n_para = sum(1 for c in d["chapters"] for b in c["blocks"] if b["type"] in ("lead", "paragraph", "quote"))
        print(f"篇{i} {d['title'][:30]} | 章{len(d['chapters'])} 段{n_para} 图{n_img} | 作者{AUTHOR}")


if __name__ == "__main__":
    main()
