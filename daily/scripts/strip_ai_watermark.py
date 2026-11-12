"""裁掉 AI 配图右下角的「AI生成 / WORKBUDDY>」水印（用户 2026-10-19 要求）。

ImageGen 出图时右下角固定带水印，实测占位：横向 0.92W~0.995W、纵向 0.93H~0.995H。
这里不做修复式涂抹（会糊一块假色），直接**裁掉底部一条**：
默认裁 8.5% 高度（1536x1024 → 裁 87px），干净、零痕迹，构图几乎无损。

- 幂等：原图备份到同目录 `_wm_orig/`，重跑时从备份重新裁，不会越裁越少。
- 目标：drafts/<日期>*.json 里 images[] + bg_images[] 引用的图，
  外加 output/<日期>/images/ 与 output/<日期>/images_raw/ 下的全部图。
- 裁完记得重渲染：build_html.py（图片是 base64 内嵌的）、build_stickers.py（图卡用背景图）。

用法：
  & '<PYPILLOW>' '<ROOT>\\scripts\\strip_ai_watermark.py' --date 2026-10-19
  & '<PYPILLOW>' '<ROOT>\\scripts\\strip_ai_watermark.py' --date 2026-10-19 --ratio 0.1
  & '<PYPILLOW>' '<ROOT>\\scripts\\strip_ai_watermark.py' --paths a.jpg,b.jpg
"""
import glob
import json
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKUP_DIRNAME = "_wm_orig"
DEFAULT_RATIO = 0.085
MIN_CUT_PX = 40


def crop_watermark(img, ratio=DEFAULT_RATIO, min_cut=MIN_CUT_PX):
    """裁掉底部水印条，返回新 Image（原图不动）。"""
    w, h = img.size
    cut = int(round(h * ratio))
    if cut < min_cut:
        cut = min(min_cut, int(h * 0.2))
    if cut <= 0 or h - cut < h * 0.5:
        return img
    return img.crop((0, 0, w, h - cut))


def strip_file(path, ratio=DEFAULT_RATIO, report=None):
    """裁单个文件；先从备份取原图，保证可重复执行。原图留底，jpg 重存 q88。"""
    if not os.path.exists(path):
        return None
    bakdir = os.path.join(os.path.dirname(path), BACKUP_DIRNAME)
    bak = os.path.join(bakdir, os.path.basename(path))
    if os.path.exists(bak):
        src_path = bak
    else:
        os.makedirs(bakdir, exist_ok=True)
        shutil_copy(path, bak)
        src_path = bak

    img = Image.open(src_path)
    if img.mode != "RGB":
        img = img.convert("RGB")
    before = img.size
    out = crop_watermark(img, ratio)
    is_jpg = path.lower().endswith((".jpg", ".jpeg"))
    if is_jpg:
        out.save(path, quality=88, optimize=True)
    else:
        out.save(path, optimize=True)
    note = "%s  %dx%d -> %dx%d  %dKB" % (
        os.path.basename(path), before[0], before[1], out.size[0], out.size[1],
        os.path.getsize(path) // 1024)
    if report is not None:
        report.append(note)
    return note


def shutil_copy(src, dst):
    import shutil
    shutil.copyfile(src, dst)


def collect_targets(date=""):
    """收集要裁的图：稿件引用 + 当天 images/ 与 images_raw/ 全量。"""
    targets = []
    seen = set()

    def add(p):
        ap = os.path.abspath(p)
        if ap not in seen and os.path.isfile(ap):
            seen.add(ap)
            targets.append(ap)

    if date:
        for draft in sorted(glob.glob(os.path.join(ROOT, "drafts", "%s*.json" % date))):
            try:
                data = json.load(open(draft, encoding="utf-8"))
            except Exception:
                continue
            for a in data.get("articles", []):
                for im in list(a.get("images", []) or []) + list(a.get("bg_images", []) or []):
                    src = (im or {}).get("src", "")
                    if src:
                        add(os.path.join(ROOT, src.replace("/", os.sep)))
        for pat in ("output/%s/images/*.jpg", "output/%s/images/*.png",
                    "output/%s/images_raw/*.png", "output/%s/images_raw/*.jpg"):
            for p in glob.glob(os.path.join(ROOT, pat % date)):
                add(p)
    return targets


def main():
    ratio = DEFAULT_RATIO
    if "--ratio" in sys.argv:
        ratio = float(sys.argv[sys.argv.index("--ratio") + 1])

    targets = []
    if "--paths" in sys.argv:
        raw = sys.argv[sys.argv.index("--paths") + 1]
        targets = [os.path.join(ROOT, p.strip().replace("/", os.sep))
                   for p in raw.split(",") if p.strip()]
    else:
        if "--date" not in sys.argv:
            print("usage: strip_ai_watermark.py --date YYYY-MM-DD [--ratio 0.085] | --paths a.jpg,b.jpg")
            sys.exit(1)
        date = sys.argv[sys.argv.index("--date") + 1]
        targets = collect_targets(date)
        if not targets:
            print("no images matched: %s" % date)
            sys.exit(0)

    report = []
    for p in targets:
        strip_file(p, ratio, report)
    print("\n".join(report) if report else "nothing to strip")
    print("已裁 %d 张（原图备份在各目录 %s/ 下）" % (len(report), BACKUP_DIRNAME))


if __name__ == "__main__":
    main()