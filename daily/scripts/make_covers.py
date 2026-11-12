# -*- coding: utf-8 -*-
"""为当日每一篇长图文生成「独立封面」（2026-11-11 新增，每日自动化固定环节）

规范来源：docs/写作与交付规范-V2.md + wechat-mp-pipeline/references/cover-design.md
  - 黑白灰 + 单一强调色（曜金 #D4AF37，与言序 blackgold 主题一致）
  - 照片出血 + 强排版；横版 900x383 用于言序 cover_img，方版 1080x1080 备用
  - 封面文字来自稿件本身，画面里的正文配图仍然「无任何文字」
  - 不用浏览器渲染，纯 PIL，保证无人值守时不依赖 playwright/chromium

用法：
  python scripts/make_covers.py --date 2026-11-11
  python scripts/make_covers.py --date 2026-11-11 --drafts drafts/xxx.json --out output/2026-11-11/covers

产物：output/<D>/covers/cover_1.jpg（横版）、square_1.jpg（方版）、manifest.json
"""
import argparse
import io
import json
import os
import re
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INK = (14, 14, 14)
PAPER = (255, 255, 255)
GOLD = (212, 175, 55)
# 2026-11-12 跨平台：别的电脑 clone 仓库后也能出中文封面。
# 找不到系统字体时可用 RMRB_FONT_BOLD / RMRB_FONT_REGULAR 指向任意中文 ttf/ttc。
FONTS = [
    os.environ.get("RMRB_FONT_BOLD", ""),
    os.environ.get("RMRB_FONT_REGULAR", ""),
    # Windows
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/simsun.ttc",
    # macOS
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
    # Linux
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
]

_FONT_WARNED = False


def font(size, bold=True):
    global _FONT_WARNED
    for p in FONTS:
        if p and os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    if not _FONT_WARNED:
        print("[warn] 未找到中文字体，封面文字可能显示为方块。"
              "请设置 RMRB_FONT_BOLD 指向一个中文 .ttf/.ttc，或安装 Noto Sans CJK。")
        _FONT_WARNED = True
    return ImageFont.load_default()


def fit_font(draw, text, max_w, size, min_size=24):
    """按可用宽度自动缩字号，返回 (font, 实际字号)。"""
    size = int(size)
    while size > min_size:
        f = font(size)
        box = draw.textbbox((0, 0), text, font=f)
        if box[2] - box[0] <= max_w:
            return f, size
        size -= 2
    return font(min_size), min_size


def split_title(title, per_line=11, max_lines=2):
    """按标点拆行，绝不产生「行首逗号」或「半截词」。

    封面位置有限，调用方会优先传 wx_title（≤30 字）；若只有长标题，
    按分句边界取前 max_lines 行，行内过长才硬折。
    """
    t = re.sub(r"\s+", "", title or "")
    t = re.sub(r"[《》「」\[\]（）()]", "", t)
    if not t:
        return ["今日精选"]
    parts = [x.strip() for x in re.split(r"[，,。；;：:！!？?、|—-]", t) if x.strip()]
    lines, cur = [], ""
    for p in parts:
        if not cur:
            cur = p
        elif len(cur) + len(p) + 1 <= per_line:
            cur += "，" + p
        else:
            lines.append(cur)
            cur = p
    if cur:
        lines.append(cur)
    # 单行过长才硬折；折行后不允许标点落在行首
    out = []
    for ln in lines:
        while len(ln) > per_line and len(out) < max_lines - 1:
            piece, ln = ln[:per_line], ln[per_line:]
            out.append(piece)
        out.append(ln)
    cleaned = []
    for ln in out[:max_lines]:
        ln = re.sub(r"^[，,。；;：:！!？?、|—-]+", "", ln).strip()
        if ln:
            cleaned.append(ln)
    return cleaned or ["今日精选"]


def short_sub(text, cap=28):
    """副标题按完整分句累加，不留下半截数字/量词。"""
    t = re.sub(r"\s+", "", text or "")
    out = ""
    for seg in re.split(r"([，,。；;：:])", t):
        if len(out) + len(seg) > cap:
            break
        out += seg
    out = re.sub(r"[，,。；;：:]+$", "", out).strip()
    if not out:
        out = t[:cap - 1] + "…"
    return out


def photo_crop(src, w, h):
    img = Image.open(src).convert("RGB")
    iw, ih = img.size
    target = w / h
    cur = iw / ih
    if cur > target:
        nw = int(ih * target)
        x = (iw - nw) // 2
        img = img.crop((x, 0, x + nw, ih))
    else:
        nh = int(iw / target)
        y = int((ih - nh) * 0.45)
        img = img.crop((0, y, iw, y + nh))
    return img.resize((w, h), Image.LANCZOS)


def shade_edge(base, width=90):
    """照片左缘做黑渐变，避免文字压在亮图上读不清。"""
    ov = Image.new("L", (width, 1))
    for x in range(width):
        ov.putpixel((x, 0), int(225 * (1 - x / width)))
    mask = ov.resize((width, base.height))
    black = Image.new("RGB", (width, base.height), INK)
    base.paste(black, (0, 0), mask)
    return base


def wide(article, photo, idx, date):
    W, H = 900, 383
    im = Image.new("RGB", (W, H), INK)
    if photo:
        PW = 400
        p = shade_edge(photo_crop(photo, PW, H), 120)
        im.paste(p, (W - PW, 0))
        # 左侧纯黑压住照片边界
        d0 = ImageDraw.Draw(im)
        d0.rectangle([W - PW, 0, W - PW + 2, H], fill=INK)
    d = ImageDraw.Draw(im)

    theme = article.get("theme") or "今日精选"
    f_tag, _ = fit_font(d, theme, 300, 20, 15)
    d.text((52, 40), theme, font=f_tag, fill=GOLD)
    d.rectangle([52, 76, 108, 80], fill=GOLD)

    lines = split_title(article.get("wx_title") or article.get("title") or "", 11, 2)
    max_w = 430
    sizes = [56] if len(lines) == 1 else [50, 50]
    y = 112
    for ln, sz in zip(lines, sizes):
        f, real = fit_font(d, ln, max_w, sz, 30)
        d.text((50, y), ln, font=f, fill=PAPER)
        y += real + 16

    sub = short_sub(article.get("subtitle") or (article.get("lead") or [""])[0] or "")
    if sub:
        f_sub, _ = fit_font(d, sub, 430, 21, 15)
        d.text((52, min(y + 6, 296)), sub, font=f_sub, fill=(205, 205, 205))
    d.line([(52, 344), (430, 344)], fill=(70, 70, 70), width=1)
    f_ft, _ = fit_font(d, "吃喝玩乐GOO · " + date, 380, 16, 12)
    d.text((52, 352), "吃喝玩乐GOO · " + date, font=f_ft, fill=(130, 130, 130))
    return im


def square(article, photo, idx, date):
    W, H = 1080, 1080
    im = Image.new("RGB", (W, H), INK)
    if photo:
        p = photo_crop(photo, W, 480)
        # 上下渐变衔接
        ov = Image.new("L", (1, 120))
        for y in range(120):
            ov.putpixel((0, y), int(255 * y / 120))
        mask = ov.resize((W, 120))
        im.paste(p, (0, H - 480))
        black = Image.new("RGB", (W, 120), INK)
        im.paste(black, (0, H - 480), mask)
    d = ImageDraw.Draw(im)

    theme = article.get("theme") or "今日精选"
    f_tag, _ = fit_font(d, theme, 500, 30, 20)
    d.text((76, 92), theme, font=f_tag, fill=GOLD)
    d.rectangle([76, 146, 158, 152], fill=GOLD)

    lines = split_title(article.get("wx_title") or article.get("title") or "", 9, 2)
    y = 214
    for ln in lines:
        f, real = fit_font(d, ln, 930, 78, 40)
        d.text((72, y), ln, font=f, fill=PAPER)
        y += real + 24

    sub = short_sub(article.get("subtitle") or (article.get("lead") or [""])[0] or "")
    if sub:
        f_sub, _ = fit_font(d, sub, 880, 32, 20)
        d.text((76, min(y + 20, 500)), sub, font=f_sub, fill=(205, 205, 205))
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--drafts", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    drafts = a.drafts or os.path.join(ROOT, "drafts", a.date + ".json")
    drafts = drafts if os.path.isabs(drafts) else os.path.join(ROOT, drafts.replace("\\", "/"))
    out = a.out or os.path.join(ROOT, "output", a.date, "covers")
    out = out if os.path.isabs(out) else os.path.join(ROOT, out.replace("\\", "/"))
    os.makedirs(out, exist_ok=True)

    d = json.load(io.open(drafts, encoding="utf-8"))
    arts = d.get("articles") or []
    manifest = []
    for i, art in enumerate(arts, 1):
        imgs = art.get("images") or []
        src = ""
        for im in imgs:
            p = im.get("src") if isinstance(im, dict) else str(im)
            if not p:
                continue
            fp = p if os.path.isabs(p) else os.path.join(ROOT, p.replace("\\", "/"))
            if os.path.exists(fp):
                src = fp
                break
        w = wide(art, src, i, a.date)
        s = square(art, src, i, a.date)
        wp = os.path.join(out, "cover_%d.jpg" % i)
        sp = os.path.join(out, "square_%d.jpg" % i)
        w.save(wp, quality=90, subsampling=0)
        s.save(sp, quality=90, subsampling=0)
        manifest.append({"index": i, "title": art.get("title"), "theme": art.get("theme"),
                         "wide": wp, "square": sp, "photo": bool(src)})
        print("[%d/%d] %s | 封面 %s | 照片底 %s" % (i, len(arts), (art.get("title") or "")[:26], os.path.basename(wp), "有" if src else "无（纯色兜底）"))

    with io.open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"date": a.date, "covers": manifest}, f, ensure_ascii=False, indent=1)
    print("封面目录:", out, "| 共", len(manifest), "篇")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
