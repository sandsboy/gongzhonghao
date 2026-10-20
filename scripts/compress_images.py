"""把 output/<日期>/images/ 下的 AI 配图 PNG 压缩为 JPEG(q88)，方便上传与 HTML 内嵌。

两级压缩策略（用户 2026-09-18 要求：图片尽量压缩方便上传）：
1. 本地压缩（兜底，永远执行）：Pillow PNG → JPEG q88 + optimize。
2. TinyPNG 二次压缩（可选）：config.json 的 tinypng_api_key 有值时，
   对本地 JPEG 结果再用 tinypng.com 的智能压缩挤掉 20-40% 体积。
   - 免费 API 档每月 500 张，每天 3 张 AI 配图绰绰有余（图卡不走去给额度留余地）
   - 无密钥 / 额度用尽 / 网络失败：自动退回本地结果，流水线不中断

- 原始 PNG 备份到图片同级的 src_png/（不参与发布）
- 同步把稿子（drafts/*.json）里 images[].src 改成 .jpg（build_html / build_stickers 直接吃新路径）

用法：
  & '<PYPILLOW>' '<ROOT>\\scripts\\compress_images.py' --date 2026-09-21
  & '<PYPILLOW>' '<ROOT>\\scripts\\compress_images.py' --date 2026-09-21 --drafts a.json,b.json

注意（2026-09-21 起）：同一天可能有两份稿——文章模式 drafts/<日期>.json 和
贴图模式 drafts/<日期>-stickers.json（两者选题必须不重复）。默认按 --date 前缀
把 drafts/<日期>*.json 全部扫一遍，保证两份稿的图片路径都被同步。
"""
import glob
import json
import os
import shutil
import sys

from PIL import Image

# 2026-10-19 起：ImageGen 出的图右下角带「AI生成」水印，转 JPEG 前先裁掉底部一条
# （strip_ai_watermark.crop_watermark），免得排版里露出水印。
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from strip_ai_watermark import crop_watermark
except Exception:  # 脚本被单独拷走时也不该炸，退化成不裁
    def crop_watermark(img, ratio=0.085, min_cut=40):
        return img

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_tinify_key():
    """密钥来源优先级：--key 参数 > 环境变量 TINIFY_API_KEY > config.json。"""
    if "--key" in sys.argv:
        return sys.argv[sys.argv.index("--key") + 1]
    env = os.environ.get("TINIFY_API_KEY")
    if env:
        return env
    cfg = os.path.join(ROOT, "config.json")
    if os.path.exists(cfg):
        with open(cfg, encoding="utf-8") as fh:
            return (json.load(fh).get("tinypng_api_key") or "").strip()
    return ""


def resolve_drafts(date):
    """--drafts 显式指定（逗号分隔）；否则按前缀匹配 drafts/<date>*.json。"""
    if "--drafts" in sys.argv:
        raw = sys.argv[sys.argv.index("--drafts") + 1]
        out = []
        for p in raw.split(","):
            p = p.strip()
            if not p:
                continue
            out.append(p if os.path.isabs(p) else os.path.join(ROOT, "drafts", p))
        return out
    return sorted(glob.glob(os.path.join(ROOT, "drafts", "%s*.json" % date)))


def tinify_file(path):
    """用 TinyPNG 压缩单个文件，返回 (成功?, 说明)。失败由调用方兜底。"""
    import tinify
    before = os.path.getsize(path)
    tinify.key = TINIFY_KEY
    tinify.from_file(path).to_file(path)
    after = os.path.getsize(path)
    return True, "tinypng %dKB -> %dKB" % (before // 1024, after // 1024)


TINIFY_KEY = ""


def main():
    global TINIFY_KEY
    if "--date" in sys.argv:
        date = sys.argv[sys.argv.index("--date") + 1]
    else:
        print("usage: compress_images.py --date YYYY-MM-DD [--drafts a.json,b.json] [--key API_KEY]")
        sys.exit(1)

    TINIFY_KEY = load_tinify_key()
    use_tinify = bool(TINIFY_KEY)

    drafts = resolve_drafts(date)
    if not drafts:
        print("no drafts matched: %s" % date)
        sys.exit(1)

    changed = []
    tinify_down = False  # 一旦报错就不再重试，避免拖慢流水线
    for draft in drafts:
        if not os.path.exists(draft):
            print("draft missing:", draft)
            continue
        with open(draft, encoding="utf-8") as fh:
            data = json.load(fh)
        touched = False
        for a in data.get("articles", []):
            # 2026-09-22 起：贴图稿还有 bg_images[]（每张卡的相关背景图），一并处理
            imgs = list(a.get("images", []) or []) + list(a.get("bg_images", []) or [])
            for im in imgs:
                src = im.get("src", "")
                if not src.lower().endswith(".png"):
                    continue
                p = os.path.join(ROOT, src.replace("/", os.sep))
                if not os.path.exists(p):
                    print("missing:", src)
                    continue
                bakdir = os.path.join(os.path.dirname(p), "src_png")
                os.makedirs(bakdir, exist_ok=True)
                jpg_path = os.path.splitext(p)[0] + ".jpg"
                img = Image.open(p)
                if img.mode != "RGB":
                    img = img.convert("RGB")
                img = crop_watermark(img)
                img.save(jpg_path, quality=88, optimize=True)
                before_kb = os.path.getsize(p) // 1024
                shutil.move(p, os.path.join(bakdir, os.path.basename(p)))
                note = "%s -> %s  本地 %dKB -> %dKB" % (
                    os.path.basename(p), os.path.basename(jpg_path),
                    before_kb, os.path.getsize(jpg_path) // 1024)
                if use_tinify and not tinify_down:
                    try:
                        ok, extra = tinify_file(jpg_path)
                        note += " | " + extra
                    except Exception as e:  # 密钥无效/超额/断网都退回本地结果
                        tinify_down = True
                        note += " | tinypng失败(%s)，保留本地压缩结果" % e.__class__.__name__
                changed.append(note)
                # 同步更新 drafts 里的 src 指向 .jpg（否则 build_stickers 找不到图，
                # 封面会回退纯黑底 —— 2026-09-21 修复）
                im["src"] = os.path.relpath(jpg_path, ROOT).replace(os.sep, "/")
                touched = True
        if touched:
            with open(draft, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
            changed.append("draft updated: %s" % os.path.basename(draft))

    print("\n".join(changed) if changed else "nothing to compress")
    if use_tinify:
        try:
            import tinify
            print("tinypng 本月已用: %s/500" % tinify.compression_count)
        except Exception:
            pass
    else:
        print("tinypng 未启用（config.json 的 tinypng_api_key 为空），仅本地 JPEG 压缩")
    print("OK drafts updated")


if __name__ == "__main__":
    main()
