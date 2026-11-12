# -*- coding: utf-8 -*-
"""把 ImageGen 原始输出按「目标名 → prompt 关键词」映射表批量重命名并归位。

用法（Bash）：
  python scripts/_rename_images.py --src output/2026-09-28/images_raw \
      --dst output/2026-09-28/images --map _imagemap_0928.json

说明：
  ImageGen 保存的文件名带 prompt 前缀 + 时间戳，人工逐张看图对名太费事。
  只要每个 prompt 开头写一个独一无二的关键词，就能按关键词自动映射（本次 21/21 全中）。
  映射表 JSON：{"01_jiangjin_huajiao": "重庆江津山乡农家院", ...}（值为文件名包含的片段）
  脚本会把 src 里已归位的原图删掉，剩余未匹配的文件会列出以便人工核对。
"""
import argparse
import io
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--dst", required=True)
    ap.add_argument("--map", dest="mapfile", required=True)
    ap.add_argument("--keep-src", action="store_true", help="保留原图（默认删除已归位的）")
    args = ap.parse_args()

    src = args.src if os.path.isabs(args.src) else os.path.join(ROOT, args.src)
    dst = args.dst if os.path.isabs(args.dst) else os.path.join(ROOT, args.dst)
    mapfile = args.mapfile if os.path.isabs(args.mapfile) else os.path.join(ROOT, args.mapfile)

    with io.open(mapfile, encoding="utf-8") as f:
        mapping = json.load(f)
    files = [f for f in os.listdir(src) if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]
    os.makedirs(dst, exist_ok=True)

    used, miss, ok = set(), [], 0
    for target, kw in mapping.items():
        hits = [f for f in files if kw in f and f not in used]
        if len(hits) != 1:
            miss.append("%s ← 关键词『%s』命中 %d 个" % (target, kw, len(hits)))
            continue
        srcfile = os.path.join(src, hits[0])
        ext = os.path.splitext(hits[0])[1].lower()
        outfile = os.path.join(dst, target + ext)
        shutil.copy2(srcfile, outfile)
        used.add(hits[0])
        ok += 1
        print("  %-28s ← %s" % (target + ext, hits[0]))

    left = [f for f in files if f not in used]
    print("\n归位 %d/%d 张 → %s" % (ok, len(mapping), dst))
    if miss:
        print("未命中：")
        for m in miss:
            print("  " + m)
    if left:
        print("源目录剩余 %d 个文件（未归位，需人工核对）：" % len(left))
        for f in left:
            print("  " + f)
    if not args.keep_src and not left and not miss:
        shutil.rmtree(src)
        print("已清理源目录 %s" % src)
    return 0 if (ok == len(mapping) and not left) else 1


if __name__ == "__main__":
    sys.exit(main())
