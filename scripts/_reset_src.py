"""把 drafts/<日期>*.json 里 images/bg_images 的 src 从 .jpg 还原成 .png。

用途：compress_images.py 靠 "src 以 .png 结尾" 判断是否需要压缩。
如果稿件已经指向 .jpg 但磁盘上仍是 PNG（例如上一次压缩中途失败），
需要先把 src 还原成 .png，压缩脚本才会重新处理。

用法：
  python scripts/_reset_src.py --date 2026-09-29
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    if "--date" not in sys.argv:
        print("usage: _reset_src.py --date YYYY-MM-DD")
        sys.exit(1)
    date = sys.argv[sys.argv.index("--date") + 1]
    files = sorted(glob.glob(os.path.join(ROOT, "drafts", "%s*.json" % date)))
    if not files:
        print("no drafts matched:", date)
        sys.exit(1)
    for f in files:
        with open(f, encoding="utf-8") as fh:
            data = json.load(fh)
        n = 0
        for a in data.get("articles", []):
            imgs = list(a.get("images", []) or []) + list(a.get("bg_images", []) or [])
            for im in imgs:
                src = im.get("src", "")
                if not src.lower().endswith(".jpg"):
                    continue
                png_rel = src[:-4] + ".png"
                disk = os.path.join(ROOT, png_rel.replace("/", os.sep))
                if os.path.exists(disk):
                    im["src"] = png_rel
                    n += 1
                else:
                    print("  png 不存在，保持不动:", png_rel)
        with open(f, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        print("%s  还原 %d 处" % (os.path.basename(f), n))
    print("OK")


if __name__ == "__main__":
    main()
