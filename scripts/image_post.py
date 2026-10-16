# -*- coding: utf-8 -*-
"""配图后处理：居中裁剪到目标比例 + 缩放到公众号常用宽度。"""
import os

from PIL import Image, ImageOps

ARTICLE_SIZE = (1200, 900)
STICKER_BG_SIZE = (1080, 1440)


def _fit_crop(img, target_w, target_h):
    tw, th = target_w, target_h
    iw, ih = img.size
    scale = max(tw / iw, th / ih)
    nw, nh = int(iw * scale + 0.5), int(ih * scale + 0.5)
    img = img.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - tw) // 2
    top = (nh - th) // 2
    return img.crop((left, top, left + tw, top + th))


def process_file(path, kind="cover"):
    img = Image.open(path)
    img = ImageOps.exif_transpose(img)
    if img.mode != "RGB":
        img = img.convert("RGB")
    tw, th = STICKER_BG_SIZE if kind == "sticker_bg" else ARTICLE_SIZE
    img = _fit_crop(img, tw, th)
    base, _ext = os.path.splitext(path)
    jpg = base + ".jpg"
    img.save(jpg, quality=88, optimize=True)
    if jpg != path and os.path.exists(path):
        os.remove(path)
    return jpg
