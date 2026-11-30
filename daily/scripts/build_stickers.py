# -*- coding: utf-8 -*-
"""把 drafts JSON 渲染成公众号「图片消息(贴图)」模式的一组竖版图卡。
用法: python build_stickers.py --drafts <drafts.json> [--outdir <dir>]
输出: <outdir>/<序号>_<主题>/01.jpg ... + post_text.txt
"""
import argparse
import glob
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

W, H = 1080, 1440
MARGIN = 84
CW = W - MARGIN * 2  # content width

# 通用背景图池（assets/bg/bg_*.png）：light 用于正文类浅色卡，dark 用于金句/尾卡
BG_DIR = os.path.join(ROOT, "assets", "bg")
BG_LIGHT = [p for p in sorted(glob.glob(os.path.join(BG_DIR, "bg_*.png")))
            if any(k in os.path.basename(p) for k in ("steam", "paper", "bamboo"))]
BG_DARK = [p for p in sorted(glob.glob(os.path.join(BG_DIR, "bg_*.png")))
           if any(k in os.path.basename(p) for k in ("wood", "night"))]

BG = (250, 245, 238)        # 奶油底
INK = (58, 42, 32)          # 深棕正文
INK_SOFT = (138, 111, 92)   # 次级
WHITE = (255, 255, 255)
DARK_BG = (52, 33, 24)      # 尾卡深底
DARK_TEXT = (245, 233, 218)

THEME_COLOR = {
    "美食探店": (196, 69, 43),
    "美食教程": (47, 133, 90),
    "知识大学": (43, 108, 176),
    "游玩攻略": (183, 121, 32),
}
DEFAULT_COLOR = (196, 69, 43)

# ---- 贴图视觉规范常量（STICKER_SPEC，与 docs/贴图视觉规范.md 同步）----
# P2（2026-10-26 落地）：把散落在代码里的画布/安全区/配色/字号/占位比抽成单一真相源，
# 便于后续按真实点击/完读数据迭代，也让新批次天然带「套系感」。
SPEC = {
    "canvas": (1080, 1440),            # 3:4 竖版，信息流展示面积最大（横图会被压小）
    "margin": 84,                      # 安全边距（内容不进边角，避让头像/标题栏）
    "header_h": 92,                    # 顶栏（栏目胶囊 + 日期）预留高度
    "footer_h": 116,                   # 底栏（@账号 + 页码水印）预留高度
    "cover_band": (0.50, 0.895),       # 封面文案安全带（相对画面高度），避开顶部遮挡、底部留白
    "cover_text_ratio_max": 0.40,      # 封面文字块占位上限，留白才有高级感
    "fonts": {                         # 三级字号（P1-3 拉大层级）
        "title": 62, "subtitle": 34, "corner_tag": 27,
        "section": 40, "body": (28, 48), "tips": (30, 40), "hook": 37, "stamp": 24,
    },
    "watermark": {"page": 150, "pos": (W - 40, H - 200)},  # body 卡右下角大页码水印
}

# ---- 字体解析（跨平台）----
# 2026-09-29 云端化改造：原实现硬编码 C:\Windows\Fonts\msyh*.ttc（微软雅黑）。
# 云端沙箱是 Linux，既没有该路径，微软雅黑作为商业字体也不可随包分发，
# 原实现在云端会直接崩。改为按优先级解析，见 resolve_font()。
FONT_DIR = os.path.join(ROOT, "fonts")

# 随资产包分发的开源字体（优先于系统字体，保证云端可用）
_BUNDLED_BOLD = ["NotoSansSC-Bold.ttf", "NotoSansSC-Bold.otf",
                 "NotoSansCJKsc-Bold.otf", "SourceHanSansSC-Bold.otf"]
_BUNDLED_REG = ["NotoSansSC-Regular.ttf", "NotoSansSC-Regular.otf",
                "NotoSansCJKsc-Regular.otf", "SourceHanSansSC-Regular.otf"]

# 系统字体探测：Windows 微软雅黑 → Linux Noto/文泉驿 → macOS 苹方/黑体
_SYS_BOLD = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansSC-Bold.otf",
    "/usr/share/fonts/wqy-zenhei/wqy-zenhei.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/Library/Fonts/PingFang.ttc",
]
_SYS_REG = [
    r"C:\Windows\Fonts\msyh.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansSC-Regular.otf",
    "/usr/share/fonts/wqy-zenhei/wqy-zenhei.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/Library/Fonts/PingFang.ttc",
]


def _first_existing(paths):
    for p in paths:
        if p and os.path.exists(p):
            return p
    return None


def _glob_first(patterns):
    for pat in patterns:
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[0]
    return None


def resolve_font(kind):
    """解析中文字体路径，kind = 'bold' | 'regular'。

    优先级：环境变量 → 项目 fonts/ 随包字体 → 系统探测 → None。
    云端 Linux 沙箱推荐用前两种（自带开源字体或 STICKER_FONT_* 指定）。
    """
    env_key = "STICKER_FONT_BOLD" if kind == "bold" else "STICKER_FONT_REG"
    env_val = os.environ.get(env_key)
    if env_val and os.path.exists(env_val):
        return env_val

    bundled = _BUNDLED_BOLD if kind == "bold" else _BUNDLED_REG
    hit = _first_existing([os.path.join(FONT_DIR, n) for n in bundled])
    if hit:
        return hit

    return _glob_first(_SYS_BOLD if kind == "bold" else _SYS_REG)


# 缺 bold 字重时回退到 regular，避免整体失败
F_BOLD = resolve_font("bold") or resolve_font("regular")
F_REG = resolve_font("regular") or F_BOLD

_font_cache = {}


def font(path, size):
    if not path:
        raise RuntimeError(
            "未找到可用的中文字体，无法渲染图卡。请任选一种解决：\n"
            "  1) 设置环境变量 STICKER_FONT_REG 指向一个中文字体文件(.ttf/.otf/.ttc)；\n"
            "  2) 把开源中文字体放进项目 fonts/ 目录（推荐 Noto Sans SC）；\n"
            "  3) Linux 安装系统字体：apt-get install -y fonts-noto-cjk\n"
            "     （或 pip install 后用 fc-cache -f 刷新字体缓存）。"
        )
    key = (path, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, size, index=0)
    return _font_cache[key]


def source_ref(article):
    """拼「媒体《标题》」引用。

    2026-09-29 修复：drafts 的 source.page 常写成「媒体《标题》」全串，
    再拼一次《title》会出现《x》《x》连排（尾卡与 post_text 都受影响）。
    page 里已含完整标题（或其前缀，如「（服务窗）」后缀差异）时先剥掉，
    再统一拼成「媒体《标题》」。
    """
    src = article.get("source", {}) or {}
    page = (src.get("page", "") or "").strip()
    title = (src.get("title", "") or "").strip()
    book = "《%s》" % title
    if title:
        m = re.search(r"(《[^》]+》)\s*$", page)
        if m:
            inner = m.group(1)[1:-1]
            if title == inner or title.startswith(inner):
                page = page[: m.start()].strip()
    if title and page.endswith(book):
        page = page[: -len(book)].strip()
    elif title and book in page:
        page = page.replace(book, "").strip()
    return page + book if title else page


# ---------- 富文本：数字高亮 + 自动换行 ----------

UNIT = "万亿美元元吨斤年头家天亩米个张步层条处座件项份碗杯辆人次站村月日时分秒代期级多余百千cCA"
HILITE_RE = re.compile(r"[\d０-９][\d０-９.,，]*[℃%°]?(?:摄氏度|[" + UNIT + r"]{1,3})?")

NO_LINE_START = "，。！？；：、）」』%…—,.!?;:]”"

TOKEN_NUM = 1
TOKEN_TXT = 0


def tokenize(text):
    """返回 [(char, is_number)] 序列。"""
    out = []
    pos = 0
    for m in HILITE_RE.finditer(text):
        if m.start() > pos:
            for ch in text[pos:m.start()]:
                out.append((ch, False))
        for ch in m.group():
            out.append((ch, True))
        pos = m.end()
    if pos < len(text):
        for ch in text[pos:]:
            out.append((ch, False))
    return out


def layout(text, f, max_w):
    """自动换行，返回 [ [ (ch, is_num), ... ], ... ]，行首避头尾标点。"""
    tokens = tokenize(text)
    lines = []
    line = []
    w = 0.0
    for ch, is_num in tokens:
        if ch == "\n":
            lines.append(line)
            line, w = [], 0.0
            continue
        cw = f.getlength(ch)
        if line and w + cw > max_w:
            # 禁则处理：行首标点回挂
            if ch in NO_LINE_START:
                line.append((ch, is_num))
                w += cw
                lines.append(line)
                line, w = [], 0.0
                continue
            lines.append(line)
            line, w = [], 0.0
        line.append((ch, is_num))
        w += cw
    if line:
        lines.append(line)
    return lines


def draw_rich(d, x, y, lines, f, line_h, ink, hilite):
    """绘制富文本，返回结束 y。"""
    for ln in lines:
        cx = x
        for ch, is_num in ln:
            d.text((cx, y), ch, font=f, fill=hilite if is_num else ink)
            cx += f.getlength(ch)
        y += line_h
    return y


def est_height(text, f, line_h, max_w):
    return len(layout(text, f, max_w)) * line_h


# ---------- 基础绘制 ----------

def vgrad(size, top, bottom):
    w, h = size
    img = Image.new("RGB", (1, h))
    px = img.load()
    for y in range(h):
        t = y / max(h - 1, 1)
        px[0, y] = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
    return img.resize((w, h))


def cover_crop(src, size, align="center"):
    """裁剪铺满目标尺寸。align=top 保留上部（去掉 AI 水印所在的底部）。"""
    img = Image.open(src).convert("RGB")
    tw, th = size
    sw, sh = img.size
    scale = max(tw / sw, th / sh)
    nw, nh = int(sw * scale + 0.5), int(sh * scale + 0.5)
    img = img.resize((nw, nh), Image.LANCZOS)
    left = (nw - tw) // 2
    if align == "top":
        top = 0
    elif align == "center":
        top = int((nh - th) * 0.42)
    else:
        top = (nh - th) // 2
    return img.crop((left, top, left + tw, top + th))


def bg_card(path, mode="light"):
    """背景图铺底 + 蒙版。light: 奶白蒙版(正文卡)；dark: 深棕蒙版(金句/尾卡)。"""
    base = cover_crop(path, (W, H), align="top")
    if mode == "light":
        overlay = Image.new("RGB", (W, H), BG)
        alpha = 168
    else:
        overlay = vgrad((W, H), (62, 40, 28), (38, 24, 16))
        alpha = 172
    mask = Image.new("L", (W, H), alpha)
    return Image.composite(overlay, base, mask)


def header(d, theme, color, date_cn, dark=False):
    # 栏目胶囊
    f = font(F_BOLD, 27)
    pad_x, pad_y = 22, 10
    tw = f.getlength(theme)
    d.rounded_rectangle([MARGIN, MARGIN, MARGIN + tw + pad_x * 2, MARGIN + 27 + pad_y * 2],
                        radius=22, fill=color)
    d.text((MARGIN + pad_x, MARGIN + pad_y - 2), theme, font=f, fill=WHITE)
    # 日期
    d.text((W - MARGIN, MARGIN + 6), date_cn, font=font(F_REG, 25),
           fill=(210, 190, 175) if dark else INK_SOFT, anchor="ra")


def stamp(card, idx, total, account, dark=False, watermark=False):
    """统一盖章：大页码水印 + 底部账号与页码。"""
    d = ImageDraw.Draw(card)
    if watermark:
        d.text((W - 40, H - 200), "%02d" % idx, font=font(F_BOLD, 150),
               fill=(243, 232, 219), anchor="rd")
    soft = (214, 178, 150) if dark else INK_SOFT
    y = H - 74
    d.text((MARGIN, y), "@" + account, font=font(F_BOLD, 24), fill=soft)
    d.text((W - MARGIN, y), "%02d / %02d" % (idx, total), font=font(F_REG, 24),
           fill=soft, anchor="ra")


def section_head(d, y, title, color, badge=None):
    # 竖条
    d.rounded_rectangle([MARGIN, y + 4, MARGIN + 8, y + 52], radius=4, fill=color)
    x = MARGIN + 26
    # P1-1：序号徽标（主题色圆 + 中文圈号①，明确"第几节"，替代模糊页码水印）
    if badge:
        r = 22
        d.ellipse([x, y + 2, x + 2 * r, y + 2 + 2 * r], fill=color)
        d.text((x + r, y + 2 + r), badge, font=font(F_BOLD, 28), fill=WHITE, anchor="mm")
        x += 2 * r + 16
    # P1-2：主题色几何符号路标（替代彩色 emoji，PIL 渲染稳定，起同款视觉引导）
    d.text((x, y), "◆", font=font(F_BOLD, 40), fill=color)
    x += 50
    # P1-3：小标题字号 38→40，与正文/角标拉开三级层级
    d.text((x, y), title, font=font(F_BOLD, 40), fill=INK)
    y += 66
    d.line([MARGIN, y, W - MARGIN, y], fill=(232, 220, 206), width=2)
    return y + 30


# ---------- 卡片 ----------

def card_cover(article, account, date_cn, img_src=None):
    color = THEME_COLOR.get(article.get("theme", ""), DEFAULT_COLOR)
    if not img_src:
        for im in article.get("images", []):
            p = os.path.join(ROOT, im.get("src", ""))
            if os.path.exists(p):
                img_src = p
                break
    # 用户要求（2026-09-21，长期有效）：封面必须有背景图，不能黑底；
    # 文章配图缺失时回退到通用背景图池，并压一层暗色渐变保证白字可读。
    if img_src:
        card = cover_crop(img_src, (W, H))
    elif BG_LIGHT:
        card = cover_crop(BG_LIGHT[0], (W, H), align="top")
    else:
        card = Image.new("RGB", (W, H), (30, 18, 12))
    # 底部渐变遮罩（有配图时压住下半部突出标题；回退图时同样保证文字可读）
    grad = vgrad((W, H), (0, 0, 0), (18, 10, 6))
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    start = int(H * 0.42)
    for y in range(start, H):
        t = (y - start) / (H - start)
        md.line([(0, y), (W, y)], fill=int(240 * (t ** 1.5)))
    if not img_src:
        # 回退背景图上再压一层整体暗化，确保标题白字可读
        dark2 = Image.new("RGB", (W, H), (18, 10, 6))
        card = Image.composite(dark2, card, Image.new("L", (W, H), 90))
    card = Image.composite(grad, card, mask)
    d = ImageDraw.Draw(card)
    # 顶部胶囊 + 日期
    f = font(F_BOLD, 27)
    tw = f.getlength(article.get("theme", ""))
    d.rounded_rectangle([MARGIN, MARGIN, MARGIN + tw + 44, MARGIN + 49], radius=22, fill=color)
    d.text((MARGIN + 22, MARGIN + 8), article.get("theme", ""), font=f, fill=WHITE)
    d.text((W - MARGIN, MARGIN + 12), date_cn, font=font(F_REG, 25),
           fill=(255, 255, 255), anchor="ra")
    # P0：主题色角标胶囊（小红书最高点击元素之一，封面点击钩子）
    ct = (article.get("corner_tag") or "").strip()
    if ct:
        fct = font(F_BOLD, 26)
        ctw = fct.getlength(ct)
        cty = MARGIN + 58
        d.rounded_rectangle([MARGIN, cty, MARGIN + ctw + 44, cty + 46], radius=23, fill=WHITE)
        d.text((MARGIN + 22, cty + 7), ct, font=fct, fill=color)
    # ---------- P2：封面占位比控制 ----------
    # 文案带一律落在下半部「安全带」内（顶部渐变压住、避让头像/标题栏），
    # 并与底部账号行保持留白；长标题自动降字号，保证文字块占封面 ≤40%，留白充足。
    title = (article.get("title", "") or "").strip()
    hook = (article.get("cover_hook") or "").strip()
    sub = (article.get("subtitle", "") or "").strip()

    bt, bb = SPEC["cover_band"]
    COVER_BAND_TOP = int(H * bt)        # 文案带起点（渐变足够深，白字可读）
    COVER_BAND_BOTTOM = int(H * bb)     # 账号行之上留白
    avail = COVER_BAND_BOTTOM - COVER_BAND_TOP

    # 逐档选字号：先 62，放不下再降；同时保证标题最多 3 行、整块（钩子+标题+副+账号）不溢出
    chosen = None
    for size, lh in ((62, 78), (56, 72), (50, 66), (46, 60), (42, 56)):
        ft = font(F_BOLD, size)
        tlines = layout(title, ft, CW)
        if len(tlines) > 3:
            continue                    # 超过 3 行，继续降档
        fsub = font(F_REG, 34)
        sublines = layout(sub, fsub, CW) if sub else []
        sub_h = (len(sublines) * 46 + 26) if sub else 0
        hook_h = 58 if hook else 0
        acc_h = 46
        block = hook_h + len(tlines) * lh + 10 + sub_h + acc_h
        if block <= avail:
            chosen = (ft, lh, tlines, len(tlines))
            break
    if chosen is None:                  # 极端长标题兜底：最小档、标题截断到 3 行
        size, lh = 42, 56
        ft = font(F_BOLD, size)
        tlines = layout(title, ft, CW)[:3]
        chosen = (ft, lh, tlines, len(tlines))
    ft, lh, tlines, ntitle = chosen

    # 文案带在安全带内垂直居中 → 短标题天然留白，长标题不顶到底
    fsub = font(F_REG, 34)
    sublines = layout(sub, fsub, CW) if sub else []
    sub_h = (len(sublines) * 46 + 26) if sub else 0
    hook_h = 58 if hook else 0
    acc_h = 46
    block = hook_h + ntitle * lh + 10 + sub_h + acc_h
    y = COVER_BAND_TOP + max(0, (avail - block) // 2)

    # P0：封面数字/结果钩子行（标题上方高亮短句，3秒抓眼球）
    if hook:
        fh = font(F_BOLD, 37)
        hy = y
        hlw = fh.getlength(hook)
        d.rounded_rectangle([MARGIN - 4, hy - 8, MARGIN + hlw + 22, hy + 50],
                            radius=10, fill=(255, 214, 130))
        d.text((MARGIN + 6, hy + 2), hook, font=fh, fill=(74, 44, 24))
        y += 58
    # P1-3：主标题（62 起，三级层级）
    for ln in tlines:
        cx = MARGIN
        for ch, _ in ln:
            d.text((cx, y), ch, font=ft, fill=WHITE)
            cx += ft.getlength(ch)
        y += lh
    y += 10
    # 副标题（P1-3：字号 30→34）
    y = draw_rich(d, MARGIN, y, layout(sub, fsub, CW), fsub, 46,
                  (238, 220, 205), (255, 200, 120)) + 26
    # 账号行
    d.ellipse([MARGIN, y + 8, MARGIN + 14, y + 22], fill=color)
    d.text((MARGIN + 26, y), account + " · " + date_cn,
           font=font(F_BOLD, 26), fill=(240, 228, 214))
    # P2：占位比自检（仅打印告警，不阻断渲染，供后续按数据迭代）
    ratio = block / H
    if ratio > SPEC["cover_text_ratio_max"]:
        sys.stderr.write(
            "[cover-ratio] 封面文案占 %.0f%% > %.0f%%（%s），建议缩短钩子/标题\n"
            % (ratio * 100, SPEC["cover_text_ratio_max"] * 100, title[:20]))
    return card


def fit_text(paras, max_w, avail_h, sizes, gap_min, gap_max):
    """自适应选字号 + 段间距，让内容在 avail_h 内尽量填满。
    返回 (font, line_h, blocks, gap, total_h)。"""
    chosen = None
    for size, lh in sizes:
        f = font(F_REG, size)
        blocks = [layout(p, f, max_w) for p in paras]
        nl = sum(len(b) for b in blocks)
        n_gap = max(len(blocks) - 1, 0)
        if nl * lh + gap_min * n_gap <= avail_h:
            chosen = (f, lh, blocks)
            break
    if chosen is None:
        size, lh = sizes[-1]
        f = font(F_REG, size)
        blocks = [layout(p, f, max_w) for p in paras]
        chosen = (f, lh, blocks)
    f, lh, blocks = chosen
    h_text = sum(len(b) for b in blocks) * lh
    n_gap = max(len(blocks) - 1, 0)
    if n_gap:
        gap = int((avail_h - h_text) / n_gap)
        gap = max(gap_min, min(gap_max, gap))
    else:
        gap = 0
    return f, lh, blocks, gap, h_text + gap * n_gap


def card_body(article, title, paras, account, date_cn, bg_path=None, badge=None):
    color = THEME_COLOR.get(article.get("theme", ""), DEFAULT_COLOR)
    card = bg_card(bg_path, "light") if bg_path else Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(card)
    header(d, article.get("theme", ""), color, date_cn)
    top = MARGIN + 92
    bottom = H - 116
    HEAD_H = 94
    avail = bottom - top - HEAD_H
    f, lh, blocks, gap, h_total = fit_text(
        paras, CW, avail,
        ((48, 82), (44, 74), (40, 67), (36, 61), (32, 54), (28, 48)),
        gap_min=26, gap_max=96)
    y = top + max(0, (avail - h_total) // 2)
    y = section_head(d, y, title, color, badge=badge)
    for i, b in enumerate(blocks):
        y = draw_rich(d, MARGIN, y, b, f, lh, INK, color)
        if i < len(blocks) - 1:
            y += gap
    return card


def card_tips(article, account, date_cn, bg_path=None):
    color = THEME_COLOR.get(article.get("theme", ""), DEFAULT_COLOR)
    card = bg_card(bg_path, "light") if bg_path else Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(card)
    header(d, article.get("theme", ""), color, date_cn)
    top = MARGIN + 92
    bottom = H - 116
    TITLE_H = 92
    avail = bottom - top - TITLE_H
    tips = article.get("tips", [])
    chosen = None
    for size, lh in ((40, 66), (36, 60), (33, 55), (30, 50)):
        f = font(F_REG, size)
        blocks = [layout(t, f, CW - 74) for t in tips]
        h = sum(len(b) for b in blocks) * lh
        if h + 40 * len(tips) <= avail:
            chosen = (f, lh, blocks)
            break
    if chosen is None:
        f = font(F_REG, 30)
        lh = 50
        blocks = [layout(t, f, CW - 74) for t in tips]
        chosen = (f, lh, blocks)
    f, lh, blocks = chosen
    h_text = sum(len(b) for b in blocks) * lh
    n = max(len(tips), 1)
    step = int((avail - h_text) / n)
    step = max(64, min(120, step))
    h_total = h_text + step * n
    y = top + TITLE_H + max(0, (avail - h_total) // 2)
    # P0：升级为「可截图收藏清单卡」：大字号 + 主题色方框对勾 + 行距拉大
    d.rounded_rectangle([MARGIN, top + 8, MARGIN + 10, top + 52], radius=3, fill=color)
    d.text((MARGIN + 26, top), "◆", font=font(F_BOLD, 44), fill=color)
    d.text((MARGIN + 26 + 50, top), "收藏清单", font=font(F_BOLD, 44), fill=INK)
    for _i, b in enumerate(blocks, 1):
        cy = y + 2
        d.rounded_rectangle([MARGIN, cy, MARGIN + 46, cy + 46], radius=12, fill=color)
        d.line([(MARGIN + 13, cy + 25), (MARGIN + 21, cy + 33)], fill=WHITE, width=5)
        d.line([(MARGIN + 21, cy + 33), (MARGIN + 34, cy + 15)], fill=WHITE, width=5)
        draw_rich(d, MARGIN + 64, y, b, f, lh, INK, color)
        y += len(b) * lh + step
    return card


def card_quote(article, account, date_cn, bg_path=None):
    # 用户要求（2026-09-21，长期有效）：金句卡也不用深色底，改浅色有图背景
    color = THEME_COLOR.get(article.get("theme", ""), DEFAULT_COLOR)
    card = bg_card(bg_path, "light") if bg_path else Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(card)
    header(d, article.get("theme", ""), color, date_cn)
    top = MARGIN + 92
    bottom = H - 116
    fq = font(F_BOLD, 40)
    lines = layout(article.get("ending", ""), fq, CW)
    h_total = 170 + len(lines) * 66 + 44 + 5 + 30 + 34
    y0 = top + max(0, (bottom - top - h_total) // 2)
    d.text((MARGIN - 8, y0), "“", font=font(F_BOLD, 170), fill=(122, 78, 56))
    y = y0 + 170
    y = draw_rich(d, MARGIN, y, lines, fq, 66, INK, color)
    y += 44
    d.line([MARGIN, y, MARGIN + 64, y], fill=color, width=5)
    y += 30
    d.text((MARGIN, y), account + " · " + date_cn,
           font=font(F_REG, 27), fill=INK_SOFT)
    return card


def card_end(article, account, date_cn, related, bg_path=None):
    # 用户要求（2026-09-21，长期有效）：尾卡也不用深色底，改浅色有图背景
    color = THEME_COLOR.get(article.get("theme", ""), DEFAULT_COLOR)
    card = bg_card(bg_path, "light") if bg_path else Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(card)
    header(d, article.get("theme", ""), color, date_cn)
    top = MARGIN + 92
    bottom = H - 116

    ftag = font(F_REG, 26)
    fsmall = font(F_REG, 22)
    f_rel = font(F_REG, 27)
    f_small_hi = color

    # ---- 高度预算：三组内容在页面里均匀铺开 ----
    h1 = 92 + 42
    rel_blocks = [layout("· " + r, f_rel, CW) for r in related[:3]]
    h2 = (48 + sum(len(b) * 42 + 14 for b in rel_blocks) + 16) if rel_blocks else 0
    rows, x = 1, MARGIN
    for t in article.get("tags", []):
        tw = ftag.getlength(t)
        if x + tw + 36 > W - MARGIN:
            rows += 1
            x = MARGIN
        x += tw + 48
    tag_h = rows * 54
    # 用户要求（2026-09-18，长期有效）：卡面不出现「本文图片由AI生成」字样。
    # 用户要求（2026-09-29，长期有效）：卡面**也不再出现**「选题灵感来自…」来源说明，
    # 避免被平台判定为 AI 采集/洗稿内容。尾卡只保留话题标签（+ 今日还有）。
    # source / source_note 只留在 drafts 里做内部溯源，不进任何面向用户的产出。
    h3 = tag_h + 70

    n_gap = 2 if h2 else 1
    free = (bottom - top) - (h1 + h2 + h3)
    gap = max(46, min(190, int(free / n_gap)))
    y = top + max(0, (free - gap * n_gap) // 2)

    d.text((MARGIN, y), "关注 @" + account, font=font(F_BOLD, 52), fill=INK)
    y += 92
    d.text((MARGIN, y), "每天早上 8 点，好吃好玩的接着见", font=font(F_REG, 28),
           fill=INK_SOFT)
    y += 42 + gap
    if rel_blocks:
        d.rounded_rectangle([MARGIN, y + 4, MARGIN + 10, y + 38], radius=3,
                            fill=color)
        d.text((MARGIN + 26, y), "今日还有这些精彩内容", font=font(F_BOLD, 32),
               fill=color)
        y += 48
        for b in rel_blocks:
            y = draw_rich(d, MARGIN, y, b, f_rel, 42, (90, 72, 56), f_small_hi) + 14
        y += 16
        y += gap
    # 话题标签胶囊
    x = MARGIN
    for t in article.get("tags", []):
        tw = ftag.getlength(t)
        if x + tw + 36 > W - MARGIN:
            x = MARGIN
            y += 54
        d.rounded_rectangle([x, y, x + tw + 32, y + 44], radius=22,
                            outline=color, width=2)
        d.text((x + 16, y + 8), t, font=ftag, fill=(122, 82, 58))
        x += tw + 48
    y += 70
    # 用户要求（2026-09-29）：尾卡不再渲染来源说明，只到话题标签为止。
    return card


# ---------- 组装 ----------

MAX_CARD_CHARS = 175

POST_TITLE_MAX = 20  # 图片消息标题长度有限，post_text 首行压缩到此字数内


def short_title(title, limit=POST_TITLE_MAX):
    """把长标题压缩成短句：按标点切分后贪心拼接，仍超长才硬截。"""
    t = (title or "").strip()
    if len(t) <= limit:
        return t
    segs = [s for s in re.split(r"(?<=[！？，：；、])", t) if s]
    out = ""
    for s in segs:
        if out and len(out) + len(s) > limit:
            break
        out += s
    out = out.rstrip("，。！？；：、,.!")
    if len(out) > limit:  # 首段就超长，硬截补省略号
        out = out[:limit].rstrip("，。！？；：、,.!") + "…"
    return out


def split_paragraph(p, limit=MAX_CARD_CHARS):
    """段落超长时按句子边界拆分。"""
    if len(p) <= limit:
        return [p]
    parts = re.split(r"(?<=[。！？；])", p)
    out, cur = [], ""
    for s in parts:
        if cur and len(cur) + len(s) > limit:
            out.append(cur)
            cur = s
        else:
            cur += s
    if cur:
        out.append(cur)
    return out


def build_article(article, account, date, date_cn, outdir, related, with_tail=False):
    cards = []  # (kind, img)

    # 用户要求（2026-09-22 起，长期有效）：全部卡片都要用「与文章相关的图片」当背景
    # （跟封面一样），不许再默认铺通用纹理背景。相关图池 = images[] + bg_images[]；
    # 池子不够卡数时允许复用，但轮换保证不相邻重复；池子完全为空才回退通用背景池。
    pool = []
    for key in ("images", "bg_images"):
        for im in article.get(key, []) or []:
            p = im.get("src", "") if isinstance(im, dict) else str(im)
            fp = os.path.join(ROOT, p)
            if p and os.path.exists(fp) and fp not in pool:
                pool.append(fp)
    pi = [1 if len(pool) > 1 else 0]  # 封面吃掉 pool[0]，从下标 1 开始轮

    def next_relevant():
        if not pool:
            return None
        p = pool[pi[0] % len(pool)]
        pi[0] += 1
        return p

    cards.append(("cover", card_cover(article, account, date_cn,
                                      pool[0] if pool else None)))
    li = [0]  # light 背景轮换指针（仅无相关图时兜底用）

    def next_light():
        p = BG_LIGHT[li[0] % len(BG_LIGHT)] if BG_LIGHT else None
        li[0] += 1
        return p

    # 导语
    if article.get("lead"):
        cards.append(("body", card_body(article, "开 唠", article["lead"],
                                        account, date_cn, next_relevant())))
    # extra_cards（2026-10-28）：整图特制卡（如「猪的部位地图」标注图），
    # 插在导语之后；kind=extra → 盖章但不加大页码水印（特制卡自己排版避让）。
    for ec in article.get("extra_cards", []) or []:
        ep = os.path.join(ROOT, ec.get("src", "") if isinstance(ec, dict) else str(ec))
        if ep and os.path.exists(ep):
            img = Image.open(ep).convert("RGB")
            if img.size != (W, H):
                img = img.resize((W, H), Image.LANCZOS)
            cards.append(("extra", img))
    # 正文：每节拆卡（P1-1：按小节序号生成序号徽标 ①②③…）
    sec_idx = 0
    for sec in article.get("sections", []):
        sec_idx += 1
        badge = ("①②③④⑤⑥⑦⑧⑨"[sec_idx - 1]
                 if sec_idx <= 9 else str(sec_idx))
        chunks = []
        for p in sec.get("p", []):
            chunks.extend(split_paragraph(p))
        first = True
        buf = []
        buf_len = 0
        for c in chunks:
            if buf and buf_len + len(c) > MAX_CARD_CHARS:
                t = sec["h"] + ("（续）" if not first else "")
                cards.append(("body", card_body(article, t, buf,
                                                account, date_cn, next_relevant(), badge)))
                first = False
                buf, buf_len = [], 0
            buf.append(c)
            buf_len += len(c)
        if buf:
            t = sec["h"] + ("（续）" if not first else "")
            cards.append(("body", card_body(article, t, buf,
                                            account, date_cn, next_relevant(), badge)))
    if article.get("tips"):
        cards.append(("tips", card_tips(article, account, date_cn, next_relevant())))
    # 用户要求（2026-09-28，长期有效）：贴图不单独出金句卡——一张卡只放一句话、
    # 无新增信息；收束金句保留在长图文文末。
    # 用户要求（2026-09-30，长期有效）：**尾卡默认不再生成**。尾卡上的 @账号 和
    # 「#话题标签」画在图片里**没有流量推荐效果**（只有文案里的 #标签 才被平台识别），
    # 所以标签改为直接写进 post_text / payload 文案，图卡序列到「划重点」为止。
    # 需要旧行为时用 --with-tail-card 打开。
    if with_tail:
        cards.append(("end", card_end(article, account, date_cn, related,
                                      next_relevant())))

    total = len(cards)
    os.makedirs(outdir, exist_ok=True)
    # 自清理：删掉历史运行留下的旧 PNG 卡（2026-09-18 起改存 JPG，避免新旧混放）
    for old in glob.glob(os.path.join(outdir, "[0-9][0-9].png")):
        try:
            os.remove(old)
        except OSError:
            pass
    paths = []
    for i, (kind, img) in enumerate(cards, 1):
        if kind != "cover":
            stamp(img, i, total, account,
                  dark=False, watermark=kind == "body")        # 用户要求（2026-09-18，长期有效）：图卡存 JPEG（q88+optimize）压缩体积，方便上传公众号；
        # PNG 一张 1.2MB+，JPEG 约 200-400KB。
        if img.mode != "RGB":
            img = img.convert("RGB")
        p = os.path.join(outdir, "%02d.jpg" % i)
        img.save(p, quality=88, optimize=True)
        paths.append(p)
    return paths


def make_post_text(article, account, related):
    tags = " ".join(article.get("tags", []))
    lines = []
    # 用户要求（2026-09-18，长期有效）：公众号图片消息标题有长度限制，
    # post_text 首行用压缩后的短标题（20 字内），完整长标题留给长图文。
    lines.append(short_title(article.get("title", "")) + " 🔥")
    if article.get("subtitle"):
        lines.append(article["subtitle"])
    lines.append("")
    lead = article.get("lead", [])
    if lead:
        lines.append(lead[0])
    if article.get("tips"):
        lines.append("")
        lines.append("💡 " + article["tips"][-1])
    lines.append("")
    if related:
        lines.append("📌 今日还有：" + related[0])
    lines.append(tags)
    lines.append("")
    # 用户要求（2026-09-18，长期有效）：不出现任何「AI生成」相关文案（避免平台限流）。
    # 用户要求（2026-09-29，长期有效）：**也不出现**「选题灵感来自…」来源说明，
    # 避免被判定为 AI 采集内容。post_text 只保留正文摘录 + 今日还有 + 话题标签。
    return "\n".join(lines)


INDEX_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>贴图模式 · {date_cn} · {account}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: "PingFang SC", "Microsoft YaHei", sans-serif;
    background: #F5EFE6; color: #3A2A20; padding: 40px 20px 80px;
  }}
  .wrap {{ max-width: 1200px; margin: 0 auto; }}
  h1 {{ font-size: 26px; margin-bottom: 6px; }}
  .sub {{ color: #8A6F5C; font-size: 14px; margin-bottom: 36px; line-height: 1.8; }}
  .howto {{
    background: #FFF; border: 1px solid #EBDFD0; border-radius: 12px;
    padding: 18px 22px; margin-bottom: 40px; font-size: 14px; line-height: 2;
    color: #6B5442;
  }}
  .howto b {{ color: #C4452B; }}
  .group {{ margin-bottom: 56px; }}
  .group h2 {{ font-size: 20px; margin-bottom: 4px; }}
  .group .meta {{ color: #8A6F5C; font-size: 13px; margin-bottom: 18px; }}
  .cards {{ display: flex; flex-wrap: wrap; gap: 18px; }}
  .card {{ width: 264px; }}
  .card img {{
    width: 100%; display: block; border-radius: 10px;
    box-shadow: 0 4px 18px rgba(90, 60, 40, .14);
  }}
  .card .no {{ text-align: center; color: #B09A87; font-size: 12px; margin-top: 8px; }}
  .posttext {{
    margin-top: 22px; background: #FFF; border: 1px dashed #D8C4AC;
    border-radius: 10px; padding: 16px 20px; font-size: 13.5px;
    line-height: 1.9; white-space: pre-wrap; color: #55402F;
  }}
  .posttext .label {{ font-weight: bold; color: #C4452B; display: block; margin-bottom: 6px; font-size: 13px; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>📌 贴图模式（图片消息）· {date_cn}</h1>
  <p class="sub">{account} · 每篇一组 3:4 竖版图卡 + 一段发布文案 · 全卡片带背景图</p>

  <div class="howto">
    <b>发布步骤：</b>公众号后台 → 新建「<b>图片消息</b>」→ 按顺序上传下面一组卡片（01 为封面）→
    把该组下方的「发布文案」粘贴到正文 → 群发即可。<br>
    图片在 <b>output\\{date}\\stickers\\</b> 对应文件夹里，右键卡片可另存原图。
  </div>
{groups}
</div>
</body>
</html>
"""

GROUP_TEMPLATE = """
  <div class="group">
    <h2>{no} {theme}</h2>
    <p class="meta">{title} · 共 {n} 张</p>
    <div class="cards">
{cards}
    </div>
    <div class="posttext"><span class="label">📋 发布文案（粘贴到图片消息正文）</span>{post}</div>
  </div>
"""


def esc_html(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def write_index(base, date, date_cn, account, groups):
    """生成总预览页 index.html（图卡 + 内嵌发布文案）。"""
    blocks = []
    circles = "①②③④⑤⑥⑦⑧⑨"
    for i, g in enumerate(groups):
        cards = "\n".join(
            '      <div class="card"><img src="%s/%02d.jpg" loading="lazy">'
            '<div class="no">%s · %02d.jpg</div></div>'
            % (g["folder"], k, "封面" if k == 1 else "第%d张" % k, k)
            for k in range(1, g["n"] + 1)
        )
        blocks.append(GROUP_TEMPLATE.format(
            no=circles[i] if i < len(circles) else "%d." % (i + 1),
            theme=esc_html(g["theme"]),
            title=esc_html(g["title"]),
            n=g["n"],
            cards=cards,
            post=esc_html(g["post"]),
        ))
    html = INDEX_TEMPLATE.format(date=date, date_cn=date_cn, account=esc_html(account),
                                 groups="".join(blocks))
    p = os.path.join(base, "index.html")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(html)
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--drafts", required=True)
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--no-index", action="store_true",
                    help="不生成总预览页 index.html")
    ap.add_argument("--with-tail-card", action="store_true",
                    help="生成尾卡（含 @账号 与 #标签）；默认不生成——图里的 #标签"
                         "没有流量推荐，标签一律走文案")
    args = ap.parse_args()

    data = json.load(open(args.drafts, encoding="utf-8"))
    date = data.get("date", "")
    account = data.get("account", "吃喝玩乐GOO")
    parts = date.split("-")
    y, m, dd = parts[0], parts[1], parts[2]
    date_cn = "%d月%d日" % (int(m), int(dd))

    base = args.outdir or os.path.join(ROOT, "output", date, "stickers")
    articles = data.get("articles", [])
    groups = []

    for i, a0 in enumerate(articles, 1):
        a = dict(a0)
        # 顶层的声明/来源说明合并进每篇文章
        a.setdefault("disclaimer", data.get("disclaimer", ""))
        a.setdefault("source_note", data.get("source_note", ""))
        others = [x.get("title", "") for j, x in enumerate(articles, 1) if j != i]
        folder = "%d_%s" % (i, a.get("theme", "文章"))
        sub = os.path.join(base, folder)
        paths = build_article(a, account, date, date_cn, sub, others,
                              with_tail=args.with_tail_card)
        post = make_post_text(a, account, others)
        with open(os.path.join(sub, "post_text.txt"), "w", encoding="utf-8") as fh:
            fh.write(post)
        groups.append({"theme": a.get("theme", "文章"), "title": a.get("title", ""),
                       "n": len(paths), "folder": folder, "post": post})
        print("OK %s -> %d cards" % (sub, len(paths)))

    if groups and not args.no_index:
        p = write_index(base, date, date_cn, account, groups)
        print("OK index -> %s" % p)


if __name__ == "__main__":
    main()
