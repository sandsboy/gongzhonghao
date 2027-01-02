# -*- coding: utf-8 -*-
"""排版二次优化(§8.17)：轻设计差异化封面(900x383)+正文插图裁切。

读取当日工作目录的 assets_plan.json：
  {"photos": "photos", "covers": [{"out":"cover_1.jpg","src":"03.jpg","focus":[0.5,0.25],
      "bright":0.92,"line":"bottom","tag":"美食探店","sign":"作者 / CC0","sign_pos":"right","sign_bg":"right"}],
   "inlines": [{"out":"1a.jpg","src":"05.jpg","focus":[0.5,0.55],"bright":1.0}]}
原则：真实摄影为底，不套统一渐变/圆角标签/大字标题/「权威数据原创」角标；各篇裁切焦点、极简线条与署名位置互异。
"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

BASE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(BASE, 'assets_plan.json'), encoding='utf-8'))
PH = os.path.join(BASE, CFG.get('photos', 'photos'))
COV = os.path.join(BASE, 'covers'); INL = os.path.join(BASE, 'inline')
os.makedirs(COV, exist_ok=True); os.makedirs(INL, exist_ok=True)
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
W, H = 900, 383


def crop_resize(img, tw, th, focus):
    iw, ih = img.size; tr = tw / th
    if iw / ih > tr:
        nw = int(ih * tr); left = int((iw - nw) * focus[0])
        img = img.crop((left, 0, left + nw, ih))
    else:
        nh = int(iw / tr); top = int((ih - nh) * focus[1])
        img = img.crop((0, top, iw, top + nh))
    return img.resize((tw, th), Image.LANCZOS)


def tiny_text(d, xy, text, size=11, fg=(255, 255, 255, 225), bg=None):
    f = ImageFont.truetype(FONT, size)
    if bg:
        tw = int(d.textlength(text, font=f)) + 10
        x, y = xy
        if bg == 'right':
            x -= tw
        d.rectangle([x, y - 3, x + tw, y + size + 5], fill=(10, 14, 12, 105))
        d.text((x + 5, y), text, font=f, fill=fg)
    else:
        d.text(xy, text, font=f, fill=fg)


for c in CFG['covers']:
    img = Image.open(os.path.join(PH, c['src'])).convert('RGB')
    img = crop_resize(img, W, H, c['focus'])
    if c.get('bright', 1.0) != 1.0:
        img = ImageEnhance.Brightness(img).enhance(c['bright'])
    d = ImageDraw.Draw(img, 'RGBA')
    line = c.get('line')
    if line in ('bottom', 'top'):
        y = H - 46 if line == 'bottom' else 42
        d.line([(46, y), (132, y)], fill=(255, 255, 255, 190), width=2)
        tiny_text(d, (46, y + 8), c.get('tag', ''), 12)
    if c.get('sign'):
        sx = W - 12 if c.get('sign_pos', 'right') == 'right' else 12
        tiny_text(d, (sx, H - 22), c['sign'], 10, bg=c.get('sign_bg'))
    img.save(os.path.join(COV, c['out']), 'JPEG', quality=90, optimize=True)
    print('cover', c['out'], '<-', c['src'])

for x in CFG['inlines']:
    img = Image.open(os.path.join(PH, x['src'])).convert('RGB')
    img = crop_resize(img, 900, 560, x['focus'])
    if x.get('bright', 1.0) != 1.0:
        img = ImageEnhance.Brightness(img).enhance(x['bright'])
    img.save(os.path.join(INL, x['out']), 'JPEG', quality=88, optimize=True)
    print('inline', x['out'], '<-', x['src'])
