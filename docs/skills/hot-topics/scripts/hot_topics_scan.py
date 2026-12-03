#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
热门选题去重器（wechat-hot-topics skill）。

权威去重库 = <root>/data/pushed_articles.json 的 items[].title
兜底并集   = <root>/wechat_payload/*/_push_result*.json 的 title

用法：
  python hot_topics_scan.py --titles "标题1|标题2|标题3" --root "<人民日报日报绝对路径>"
  python hot_topics_scan.py --titles-file candidates.txt --root "<...>" --out result.json
"""
import argparse
import glob
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PUNCT = re.compile(r"[\s，。！？、：；『』「」“”‘’“”·\-—…（）()《》\[\]【】,.!?:;'\"|/\\]+")


def norm(title: str) -> str:
    """归一化：去标点空白、全角转半角、小写，用于宽松比对。"""
    t = str(title or "")
    # 常见全角数字/字母转半角
    t = t.translate(str.maketrans("０１２３４５６７８９ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ",
                                 "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"))
    return PUNCT.sub("", t).lower()


def load_pushed(root: str) -> set:
    titles = set()
    main = os.path.join(root, "data", "pushed_articles.json")
    if os.path.exists(main):
        try:
            d = json.load(open(main, encoding="utf-8"))
            for it in d.get("items", []):
                for key in ("title", "wx_title"):
                    if it.get(key):
                        titles.add(norm(it[key]))
        except Exception as e:
            print(f"[warn] 读 {main} 失败: {e}", file=sys.stderr)
    for p in glob.glob(os.path.join(root, "wechat_payload", "*", "_push_result*.json")):
        try:
            arr = json.load(open(p, encoding="utf-8"))
            if isinstance(arr, list):
                for r in arr:
                    for key in ("title", "wx_title"):
                        if isinstance(r, dict) and r.get(key):
                            titles.add(norm(r[key]))
        except Exception:
            pass
    return titles


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--titles", help="用 | 分隔的候选标题")
    ap.add_argument("--titles-file", help="每行一个候选标题的文件")
    ap.add_argument("--root", required=True, help="人民日报日报目录绝对路径")
    ap.add_argument("--out", help="结果 JSON 输出路径（可选）")
    args = ap.parse_args()

    raw = []
    if args.titles:
        raw.extend(args.titles.split("|"))
    if args.titles_file and os.path.exists(args.titles_file):
        with open(args.titles_file, encoding="utf-8") as f:
            raw.extend(line.strip() for line in f if line.strip())
    raw = [r.strip() for r in raw if r and r.strip()]
    if not raw:
        print("[error] 没有候选标题，用 --titles 或 --titles-file 提供")
        sys.exit(2)

    pushed = load_pushed(args.root)
    fresh, dup = [], []
    for t in raw:
        (dup if norm(t) in pushed else fresh).append(t)

    print(f"权威去重库标题数: {len(pushed)}")
    print(f"候选 {len(raw)} | 全新 {len(fresh)} | 已推重复 {len(dup)}")
    print("\n[全新 可进选题池]")
    for t in fresh:
        print("  +", t)
    if dup:
        print("\n[已推 淘汰]")
        for t in dup:
            print("  -", t)

    if args.out:
        json.dump({"fresh": fresh, "duplicate": dup, "pushed_count": len(pushed)},
                  open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(f"\n结果已写: {args.out}")


if __name__ == "__main__":
    main()
