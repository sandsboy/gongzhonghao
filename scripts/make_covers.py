# -*- coding: utf-8 -*-
"""为当日每一篇长图文生成「独立封面」——多风格随机版（2026-11-20 升级）

背景：旧版只有一套「黑底+金色知识大学角标+白字+右侧照片出血」模板，
所有文章长一个样，易被微信判定为 AI 批量模板。本版内置 8 种视觉风格，
每篇随机选风格 + 避开最近用过的 + 风格内部次级参数随机化，双封面（横+方）。
用户截图的旧「曜金黑金」风格保留为可选之一（id=gold_noir）。

规范：黑白灰 + 单一强调色（Wong 色板）、大字、照片出血/重新构图、主角锚定、
缩到 200px 主标仍可读。纯 PIL，无人值守不依赖浏览器。

用法：
  python scripts/make_covers.py --date 2026-11-20
  python scripts/make_covers.py --date 2026-11-20 --style ocean_blue   # 强制某风格
  python scripts/make_covers.py --date 2026-11-20 --seed 42            # 固定随机种子（复现）
  python scripts/make_covers.py --list                                # 列出全部风格

产物：output/<D>/covers/cover_1.jpg（横版）、square_1.jpg（方版）、manifest.json
防重历史：output/cover_style_history.json（跨日期全局，记录最近 12 次风格）
"""
import argparse
import io
import json
import os
import random
import re
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY = os.path.join(ROOT, "output", "cover_style_history.json")

# 跨平台中文字体（别的电脑 clone 仓库后也能出中文封面）
FONTS = [
    os.environ.get("RMRB_FONT_BOLD", ""),
    os.environ.get("RMRB_FONT_REGULAR", ""),
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/simsun.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
]
_FONT_WARNED = False

# ---------------------------------------------------------------- 风格库
# layout: right_bleed / bottom_bleed / split / center / full_mask
# dark:   True=深底浅字，False=浅底深字
STYLES = {
    "gold_noir": {
        "name": "曜金黑金（旧款·截图风格）", "layout": "right_bleed",
        "bg": (14, 14, 14), "accent": (212, 175, 55), "fg": (255, 255, 255),
        "fg2": (205, 205, 205), "photo_side": "right", "dark": True,
        "tag": "corner", "note": "黑底+金色角标+白字+右照片出血，用户截图原款，保留为可选",
    },
    "vermilion": {
        "name": "朱砂斜切", "layout": "split",
        "bg": (255, 248, 243), "accent": (213, 94, 0), "fg": (26, 20, 16),
        "fg2": (110, 96, 88), "dark": False,
        "tag": "bar", "note": "米白底+朱红斜切色块+墨黑大标题，编辑式硬切",
    },
    "ocean_blue": {
        "name": "海蓝横幅", "layout": "bottom_bleed",
        "bg": (248, 250, 252), "accent": (0, 114, 178), "fg": (17, 34, 48),
        "fg2": (100, 116, 130), "dark": False,
        "tag": "chip", "note": "浅灰底+蓝横幅+墨字，上方文字下方照片",
    },
    "forest": {
        "name": "苔绿镜像", "layout": "right_bleed",
        "bg": (244, 247, 242), "accent": (0, 158, 115), "fg": (22, 40, 32),
        "fg2": (96, 116, 106), "photo_side": "left", "dark": False,
        "tag": "dot", "note": "浅绿底+绿点缀+左照片出血+墨字（曜金黑的明暗镜像）",
    },
    "editorial": {
        "name": "极简白", "layout": "center",
        "bg": (255, 255, 255), "accent": (26, 26, 26), "fg": (17, 17, 17),
        "fg2": (110, 110, 110), "dark": False,
        "tag": "kicker", "note": "纯白极简+居中大标题+右侧细照片条+顶部细 kicker",
    },
    "magazine": {
        "name": "杂志拼贴", "layout": "right_bleed",
        "bg": (14, 14, 14), "accent": (230, 159, 0), "fg": (255, 255, 255),
        "fg2": (200, 200, 200), "photo_side": "right", "dark": True,
        "tag": "issue", "note": "黑底+橙色+大号期号角标+右照片出血（曜金黑的橙+期号变体）",
    },
    "ink_teal": {
        "name": "深墨青", "layout": "full_mask",
        "bg": (11, 43, 43), "accent": (125, 211, 192), "fg": (245, 250, 248),
        "fg2": (178, 205, 199), "dark": True,
        "tag": "kicker", "note": "照片全幅+深青半透明罩+暖白字+大号半透明序号",
    },
    "sunset": {
        "name": "落日橙", "layout": "bottom_bleed",
        "bg": (26, 20, 16), "accent": (230, 159, 0), "fg": (255, 246, 232),
        "fg2": (206, 186, 160), "dark": True,
        "tag": "block", "note": "深棕底+橙色块标+暖白字，上方文字下方照片",
    },
}


def font(size, bold=True):
    global _FONT_WARNED
    for p in FONTS:
        if p and os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    if not _FONT_WARNED:
        print("[warn] 未找到中文字体，封面文字可能显示为方块。请设置 RMRB_FONT_BOLD。")
        _FONT_WARNED = True
    return ImageFont.load_default()


def fit_font(draw, text, max_w, size, min_size=22):
    size = int(size)
    while size > min_size:
        f = font(size)
        box = draw.textbbox((0, 0), text, font=f)
        if box[2] - box[0] <= max_w:
            return f, size
        size -= 2
    return font(min_size), min_size


def split_title(title, per_line=11, max_lines=2):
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


def photo_crop(src, w, h, focus=0.45):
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
        y = int((ih - nh) * focus)
        img = img.crop((0, y, iw, y + nh))
    return img.resize((w, h), Image.LANCZOS)


def gradient_mask(width, height, side, color, max_alpha=230):
    """在 side 边做同色渐变遮罩（color 为背景色），返回 RGBA layer。"""
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    steps = min(width, height) if side in ("left", "right") else height
    for i in range(steps):
        a = int(max_alpha * (1 - i / steps) ** 1.4)
        if a <= 0:
            continue
        if side == "left":
            d.line([(i, 0), (i, height)], fill=(*color, a))
        elif side == "right":
            d.line([(width - 1 - i, 0), (width - 1 - i, height)], fill=(*color, a))
        elif side == "top":
            d.line([(0, i), (width, i)], fill=(*color, a))
        else:
            d.line([(0, height - 1 - i), (width, height - 1 - i)], fill=(*color, a))
    return layer


def tint(img, color, alpha):
    ov = Image.new("RGBA", img.size, (*color, alpha))
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


def pill(d, x, y, text, f, fg, bg, pad=14, radius=None):
    box = d.textbbox((0, 0), text, font=f)
    tw, th = box[2] - box[0], box[3] - box[1]
    rect = [x, y, x + tw + pad * 2, y + th + pad * 2]
    r = radius if radius is not None else (th + pad * 2) // 2
    try:
        d.rounded_rectangle(rect, radius=r, fill=bg)
    except Exception:
        d.rectangle(rect, fill=bg)
    d.text((x + pad, y + pad - box[1]), text, font=f, fill=fg)
    return rect[2] - rect[0]


def photo_masked(canvas, photo, poly):
    w, h = canvas.size
    ph = photo_crop(photo, w, h)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(poly, fill=255)
    canvas.paste(ph, (0, 0), mask)


# ---------------------------------------------------------------- 风格与防重
def load_history():
    if os.path.exists(HISTORY):
        try:
            return json.load(io.open(HISTORY, encoding="utf-8"))
        except Exception:
            pass
    return []


def save_history(hist):
    hist = hist[-12:]
    os.makedirs(os.path.dirname(HISTORY), exist_ok=True)
    with io.open(HISTORY, "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, indent=1)


def pick_styles(n, forced=None, seed=None, exclude_recent=3):
    """为 n 篇选风格：强制优先；否则排除最近用过的，再随机且批内尽量不重复。"""
    keys = list(STYLES)
    if forced:
        if forced not in STYLES:
            raise SystemExit("未知风格 %s，可选：%s" % (forced, ", ".join(keys)))
        styles = [forced] * n
    else:
        hist = load_history()
        recent = [h.get("style") for h in hist[-exclude_recent:]]
        pool = [k for k in keys if k not in recent] or keys
        rng = random.Random(seed) if seed is not None else random.SystemRandom()
        rng.shuffle(pool)
        styles = [(pool * ((n // len(pool)) + 1))[i] for i in range(n)]
    base = seed if seed is not None else random.SystemRandom().randrange(1, 10 ** 9)
    seeds = [base + i for i in range(n)]
    return styles, seeds


# ---------------------------------------------------------------- 渲染器
class Renderer:
    def __init__(self, article, photo, date, style_id, seed):
        self.a = article
        self.photo = photo
        self.date = date
        self.sid = style_id
        self.s = STYLES[style_id]
        self.rnd = random.Random(seed)
        self.title = article.get("wx_title") or article.get("title") or ""
        self.sub = short_sub(article.get("subtitle") or (article.get("lead") or [""])[0] or "")
        self.theme = article.get("theme") or "今日精选"
        # 次级随机：标题分行密度、照片焦点、装饰开关、副标开关
        self.per_line = self.rnd.choice([9, 10, 11, 12])
        self.focus = self.rnd.choice([0.35, 0.45, 0.55])
        self.show_sub = bool(self.sub) and self.rnd.random() > 0.15
        self.decor = self.rnd.random() > 0.3
        self.tag_shift = self.rnd.choice([0, 4, 8])

    def _bg(self, w, h):
        return Image.new("RGB", (w, h), self.s["bg"])

    def _tag(self, d, x, y, scale=1.0):
        s, a = self.s, self.s["accent"]
        kind, tag = s["tag"], self.theme[:12]
        x += self.tag_shift
        if kind == "corner":
            f, _ = fit_font(d, tag, 300 * scale, 20 * scale, 14)
            d.text((x, y), tag, font=f, fill=a)
            d.rectangle([x, y + 36 * scale, x + 56 * scale, y + 40 * scale], fill=a)
        elif kind == "bar":
            f, _ = fit_font(d, tag, 300 * scale, 22 * scale, 14)
            d.rectangle([x, y - 4 * scale, x + 8 * scale, y + 38 * scale], fill=a)
            d.text((x + 20 * scale, y), tag, font=f, fill=a)
        elif kind == "chip":
            f, _ = fit_font(d, tag, 300 * scale, 19 * scale, 13)
            fg = (255, 255, 255) if s["dark"] else (255, 255, 255)
            pill(d, x, y, tag, f, fg, a, pad=10 * scale)
        elif kind == "dot":
            f, _ = fit_font(d, tag, 300 * scale, 21 * scale, 14)
            d.ellipse([x, y + 8 * scale, x + 14 * scale, y + 22 * scale], fill=a)
            d.text((x + 26 * scale, y), tag, font=f, fill=a)
        elif kind == "issue":
            f, _ = fit_font(d, tag, 300 * scale, 24 * scale, 15)
            d.text((x, y), "No." + self.date[-2:], font=font(30 * scale), fill=a)
            d.text((x, y + 40 * scale), tag, font=f, fill=s["fg"])
        elif kind == "kicker":
            f, _ = fit_font(d, tag, 400 * scale, 18 * scale, 13)
            d.text((x, y), tag.upper() + "  ·  " + self.date, font=f, fill=a)
        elif kind == "block":
            f, _ = fit_font(d, tag, 300 * scale, 20 * scale, 14)
            pill(d, x, y, tag, f, (26, 20, 16), a, pad=12 * scale)

    def _lines(self, per=None):
        return split_title(self.title, per or self.per_line, 2)

    def _footer(self, d, x, y, max_w, scale=1.0):
        txt = "吃喝玩乐GOO · " + self.date
        f, _ = fit_font(d, txt, max_w, 15 * scale, 11)
        d.text((x, y), txt, font=f, fill=self.s["fg2"])

    # ---- 布局 1：一侧照片出血 + 另一侧文字（曜金黑/苔绿/杂志拼贴）
    def right_bleed(self, square):
        s = self.s
        if square:
            W, H = 1080, 1080
            im = self._bg(W, H)
            ph_h = 470
            ph = photo_crop(self.photo, W, ph_h, self.focus)
            if s.get("photo_side", "right") == "left":
                # 方版镜像：图放上方
                im.paste(ph, (0, 0))
                im = Image.alpha_composite(im.convert("RGBA"), gradient_mask(W, H, "bottom", s["bg"], 220)).convert("RGB")
                d = ImageDraw.Draw(im)
                self._tag(d, 76, 540, 1.4)
                y = 620
                for ln in self._lines(8):
                    f, real = fit_font(d, ln, 940, 92, 46)
                    d.text((70, y), ln, font=f, fill=s["fg"]); y += real + 18
                if self.show_sub and y < 950:
                    f, _ = fit_font(d, self.sub, 900, 34, 20)
                    d.text((76, min(y + 8, 950)), self.sub, font=f, fill=s["fg2"])
            else:
                im.paste(ph, (0, H - ph_h))
                im = Image.alpha_composite(im.convert("RGBA"), gradient_mask(W, H, "top", s["bg"], 220)).convert("RGB")
                d = ImageDraw.Draw(im)
                self._tag(d, 76, 92, 1.4)
                y = 200
                for ln in self._lines(8):
                    f, real = fit_font(d, ln, 940, 92, 46)
                    d.text((70, y), ln, font=f, fill=s["fg"]); y += real + 18
                if self.show_sub and y < 830:
                    f, _ = fit_font(d, self.sub, 900, 34, 20)
                    d.text((76, min(y + 8, 820)), self.sub, font=f, fill=s["fg2"])
            return im

        W, H = 900, 383
        im = self._bg(W, H)
        PW = 400
        left = s.get("photo_side", "right") == "left"
        ph = photo_crop(self.photo, PW, H, self.focus)
        im.paste(ph, (0 if left else W - PW, 0))
        im = Image.alpha_composite(im.convert("RGBA"), gradient_mask(W, H, "right" if left else "left", s["bg"], 230)).convert("RGB")
        d = ImageDraw.Draw(im)
        tx = 50 if not left else PW + 46
        self._tag(d, tx, 40)
        y = 112
        for ln in self._lines(11):
            f, real = fit_font(d, ln, 420, 54, 30)
            d.text((tx, y), ln, font=f, fill=s["fg"]); y += real + 14
        if self.show_sub and y < 296:
            f, _ = fit_font(d, self.sub, 420, 20, 14)
            d.text((tx, y + 6), self.sub, font=f, fill=s["fg2"])
        self._footer(d, tx, 350, 380)
        return im

    # ---- 布局 2：上方文字 + 下方照片横幅（海蓝/落日橙）
    def bottom_bleed(self, square):
        s = self.s
        W, H = (1080, 1080) if square else (900, 383)
        im = self._bg(W, H)
        if square:
            ph_h, ty = 520, 90
            im.paste(photo_crop(self.photo, W, ph_h, self.focus), (0, H - ph_h))
            im = Image.alpha_composite(im.convert("RGBA"), gradient_mask(W, H, "top", s["bg"], 210)).convert("RGB")
        else:
            ph_h, ty = 168, 34
            im.paste(photo_crop(self.photo, W, ph_h, self.focus), (0, H - ph_h))
            im = Image.alpha_composite(im.convert("RGBA"), gradient_mask(W, H, "top", s["bg"], 200)).convert("RGB")
        d = ImageDraw.Draw(im)
        pad = 76 if square else 52
        self._tag(d, pad, ty, 1.35 if square else 1.0)
        y = ty + (110 if square else 62)
        per = 8 if square else 12
        for ln in self._lines(per):
            f, real = fit_font(d, ln, W - pad * 2, 84 if square else 46, 40 if square else 26)
            d.text((pad, y), ln, font=f, fill=s["fg"]); y += real + (16 if square else 8)
        if self.show_sub and y < (H - ph_h - 30):
            f, _ = fit_font(d, self.sub, W - pad * 2, 32 if square else 19, 18 if square else 13)
            d.text((pad, y + 6), self.sub, font=f, fill=s["fg2"])
        return im

    # ---- 布局 3：斜切色块 + 照片嵌色块（朱砂）
    def split(self, square):
        s = self.s
        if square:
            W, H = 1080, 1080
            im = self._bg(W, H)
            poly = [(0, 560), (1080, 420), (1080, 1080), (0, 1080)]
            photo_masked(im, self.photo, poly)
            d = ImageDraw.Draw(im)
            self._tag(d, 76, 96, 1.3)
            y = 210
            for ln in self._lines(8):
                f, real = fit_font(d, ln, 940, 90, 46)
                d.text((70, y), ln, font=f, fill=s["fg"]); y += real + 16
            if self.show_sub and y < 400:
                f, _ = fit_font(d, self.sub, 900, 32, 20)
                d.text((76, y + 6), self.sub, font=f, fill=s["fg2"])
            d.polygon(poly, outline=s["accent"], width=8)
            return im
        W, H = 900, 383
        im = self._bg(W, H)
        poly = [(560, 0), (900, 0), (900, 383), (430, 383)]
        photo_masked(im, self.photo, poly)
        d = ImageDraw.Draw(im)
        d.polygon(poly, outline=s["accent"], width=5)
        self._tag(d, 50, 46)
        y = 122
        for ln in self._lines(10):
            f, real = fit_font(d, ln, 400, 52, 30)
            d.text((48, y), ln, font=f, fill=s["fg"]); y += real + 12
        if self.show_sub and y < 300:
            f, _ = fit_font(d, self.sub, 395, 19, 13)
            d.text((50, y + 6), self.sub, font=f, fill=s["fg2"])
        self._footer(d, 50, 350, 360)
        return im

    # ---- 布局 4：纯白极简 + 居中大标题 + 细照片条（极简白）
    def center(self, square):
        s = self.s
        W, H = (1080, 1080) if square else (900, 383)
        im = self._bg(W, H)
        if square:
            strip = 300
            im.paste(photo_crop(self.photo, strip, H, self.focus), (W - strip, 0))
            d = ImageDraw.Draw(im)
            d.line([(W - strip, 0), (W - strip, H)], fill=(225, 225, 225), width=4)
            self._tag(d, 72, 96, 1.2)
            y = 300
            for ln in self._lines(7):
                f, real = fit_font(d, ln, W - strip - 140, 96, 48)
                d.text((68, y), ln, font=f, fill=s["fg"]); y += real + 20
            if self.decor:
                d.rectangle([72, y + 10, 180, y + 18], fill=s["accent"])
            if self.show_sub:
                f, _ = fit_font(d, self.sub, W - strip - 140, 32, 18)
                d.text((72, min(y + 40, 860)), self.sub, font=f, fill=s["fg2"])
            self._footer(d, 72, 990, W - strip - 140)
        else:
            strip = 190
            im.paste(photo_crop(self.photo, strip, H, self.focus), (W - strip, 0))
            d = ImageDraw.Draw(im)
            d.line([(W - strip, 0), (W - strip, H)], fill=(230, 230, 230), width=2)
            self._tag(d, 50, 40)
            y = 118
            for ln in self._lines(9):
                f, real = fit_font(d, ln, W - strip - 90, 52, 28)
                d.text((48, y), ln, font=f, fill=s["fg"]); y += real + 12
            if self.decor:
                d.rectangle([50, y + 8, 128, y + 14], fill=s["accent"])
            if self.show_sub and y < 300:
                f, _ = fit_font(d, self.sub, W - strip - 90, 19, 13)
                d.text((50, y + 26), self.sub, font=f, fill=s["fg2"])
            self._footer(d, 50, 350, 300)
        return im

    # ---- 布局 5：照片全幅 + 深色罩 + 大号序号（深墨青）
    def full_mask(self, square):
        s = self.s
        W, H = (1080, 1080) if square else (900, 383)
        im = photo_crop(self.photo, W, H, self.focus)
        im = tint(im, s["bg"], 190)
        d = ImageDraw.Draw(im)
        if self.decor:
            fbig = font(220 if square else 150)
            d.text((W - (300 if square else 210), 40 if square else 20), self.date[-2:],
                   font=fbig, fill=s["accent"])
        pad = 76 if square else 52
        self._tag(d, pad, 80 if square else 40, 1.2 if square else 1.0)
        y = 250 if square else 118
        for ln in self._lines(7 if square else 10):
            f, real = fit_font(d, ln, W - pad * 2, 92 if square else 50, 44 if square else 26)
            d.text((pad, y), ln, font=f, fill=s["fg"]); y += real + 18
        if self.show_sub and y < H - 120:
            f, _ = fit_font(d, self.sub, W - pad * 2, 32 if square else 19, 18 if square else 13)
            d.text((pad, y + 8), self.sub, font=f, fill=s["fg2"])
        return im

    def render(self, square=False):
        fn = {
            "right_bleed": self.right_bleed,
            "bottom_bleed": self.bottom_bleed,
            "split": self.split,
            "center": self.center,
            "full_mask": self.full_mask,
        }[self.s["layout"]]
        return fn(square)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="")
    ap.add_argument("--drafts", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--style", default="", help="强制全部用某风格（默认随机）")
    ap.add_argument("--seed", type=int, default=None, help="固定随机种子（复现）")
    ap.add_argument("--list", action="store_true", help="列出全部风格")
    a = ap.parse_args()

    if a.list:
        print("可用封面风格（--style <id>）：")
        for k, v in STYLES.items():
            print("  %-12s %-16s %s" % (k, v["name"], v["note"]))
        return 0
    if not a.date:
        raise SystemExit("need --date（或 --list）")

    drafts = a.drafts or os.path.join(ROOT, "drafts", a.date + ".json")
    drafts = drafts if os.path.isabs(drafts) else os.path.join(ROOT, drafts.replace("\\", "/"))
    out = a.out or os.path.join(ROOT, "output", a.date, "covers")
    out = out if os.path.isabs(out) else os.path.join(ROOT, out.replace("\\", "/"))
    os.makedirs(out, exist_ok=True)

    d = json.load(io.open(drafts, encoding="utf-8"))
    arts = d.get("articles") or []
    styles, seeds = pick_styles(len(arts), forced=a.style or None, seed=a.seed)

    manifest, hist = [], load_history()
    for i, (art, sid, sd) in enumerate(zip(arts, styles, seeds), 1):
        src = ""
        for im in (art.get("images") or []):
            p = im.get("src") if isinstance(im, dict) else str(im)
            if not p:
                continue
            fp = p if os.path.isabs(p) else os.path.join(ROOT, p.replace("\\", "/"))
            if os.path.exists(fp):
                src = fp
                break
        r = Renderer(art, src or None, a.date, sid, sd)
        w = r.render(square=False)
        s = r.render(square=True)
        wp = os.path.join(out, "cover_%d.jpg" % i)
        sp = os.path.join(out, "square_%d.jpg" % i)
        w.save(wp, quality=90, subsampling=0)
        s.save(sp, quality=90, subsampling=0)
        manifest.append({"index": i, "title": art.get("title"), "theme": art.get("theme"),
                         "style": sid, "style_name": STYLES[sid]["name"], "seed": sd,
                         "wide": wp, "square": sp, "photo": bool(src)})
        hist.append({"date": a.date, "title": (art.get("title") or "")[:26], "style": sid, "seed": sd})
        print("[%d/%d] %-24s 风格=%-12s seed=%d | %s" %
              (i, len(arts), (art.get("title") or "")[:24], sid, sd, STYLES[sid]["name"]))

    save_history(hist)
    with io.open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"date": a.date, "styles_used": styles, "seed": a.seed, "covers": manifest},
                  f, ensure_ascii=False, indent=1)
    print("封面目录:", out, "| 共", len(manifest), "篇 | 风格:", ", ".join(styles))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
