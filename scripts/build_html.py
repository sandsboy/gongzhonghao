# -*- coding: utf-8 -*-
"""
把改写稿渲染成可直接复制到微信公众号编辑器的 HTML

用法:
  python build_html.py --drafts drafts/2026-09-11.json

drafts/<date>.json 结构见 README。图片会自动 base64 内嵌（粘贴到公众号编辑器时可被子
孙编辑器一并上传），同时原始图片保留在 output/<date>/images/ 以便手动插入。
"""
import argparse
import base64
import html
import json
import os
import re
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

THEME_COLOR = {
    '知识大学': '#2E7D6B',
    '美食探店': '#D9542B',
    '美食教程': '#C8871B',
}
DEFAULT_COLOR = '#2E7D6B'


def esc(s):
    return html.escape(str(s), quote=False)


def img_tag(src, caption, color):
    """图片：优先 base64 内嵌；找不到文件就用占位框"""
    data_uri = None
    if src:
        p = src if os.path.isabs(src) else os.path.join(ROOT, src)
        if os.path.exists(p):
            ext = os.path.splitext(p)[1].lower().lstrip('.') or 'png'
            mime = 'image/jpeg' if ext in ('jpg', 'jpeg') else 'image/' + ext
            b64 = base64.b64encode(open(p, 'rb').read()).decode()
            data_uri = 'data:%s;base64,%s' % (mime, b64)

    if data_uri:
        img = ('<img src="%s" style="display:block;width:100%%;max-width:100%%;'
               'border-radius:6px;margin:0 auto;" />' % data_uri)
    else:
        img = ('<section style="border:1px dashed %s;border-radius:6px;padding:26px 12px;'
               'text-align:center;color:#9A9A9A;font-size:13px;">'
               '［此处插入配图：%s］</section>' % (color, esc(os.path.basename(src or '配图'))))

    cap = ''
    if caption:
        cap = ('<p style="font-size:12px;color:#9A9A9A;text-align:center;'
               'margin:8px 0 0 0;line-height:1.6;">%s</p>' % esc(caption))
    return '<section style="margin:22px 0;">%s%s</section>' % (img, cap)


def render_article(a, date, meta):
    theme = a.get('theme', '')
    color = THEME_COLOR.get(theme, DEFAULT_COLOR)
    parts = []

    # ---- 栏目标签
    if theme:
        parts.append(
            '<p style="margin:0 0 10px 0;"><span style="display:inline-block;'
            'background:%s;color:#FFFFFF;font-size:12px;letter-spacing:1px;'
            'padding:3px 12px;border-radius:2px;">%s</span></p>' % (color, esc(theme)))

    # ---- 标题
    parts.append('<h1 style="font-size:22px;line-height:1.5;font-weight:bold;'
                 'color:#1A1A1A;margin:0 0 12px 0;letter-spacing:.5px;">%s</h1>'
                 % esc(a.get('title', '')))

    if a.get('subtitle'):
        parts.append('<p style="font-size:15px;color:#8A8A8A;margin:0 0 18px 0;'
                     'line-height:1.7;">%s</p>' % esc(a['subtitle']))

    parts.append('<section style="height:1px;background:#EFEFEF;margin:0 0 20px 0;">'
                 '</section>')

    # ---- 导语
    if a.get('lead'):
        paras = ''.join(
            '<p style="font-size:16px;line-height:1.9;color:#3F3F3F;margin:0 0 10px 0;'
            'letter-spacing:.5px;">%s</p>' % esc(p) for p in a['lead'])
        parts.append('<section style="background:#F7F7F7;border-left:3px solid %s;'
                     'padding:14px 16px;margin:0 0 24px 0;border-radius:2px;">%s</section>'
                     % (color, paras))

    # ---- 配图 1
    imgs = a.get('images') or []
    if imgs:
        parts.append(img_tag(imgs[0].get('src'), imgs[0].get('caption'), color))

    # ---- 正文分节
    for idx, sec in enumerate(a.get('sections', []), 1):
        h = sec.get('h')
        if h:
            parts.append(
                '<p style="font-size:17px;font-weight:bold;color:#1A1A1A;'
                'margin:26px 0 12px 0;line-height:1.6;letter-spacing:.5px;">'
                '<span style="display:inline-block;width:6px;height:6px;background:%s;'
                'border-radius:50%%;margin-right:8px;vertical-align:middle;"></span>%s</p>'
                % (color, esc(h)))
        for p in sec.get('p', []):
            if p.strip().startswith('- '):
                parts.append('<p style="font-size:16px;line-height:1.9;color:#3F3F3F;'
                             'margin:6px 0 6px 4px;letter-spacing:.5px;">· %s</p>'
                             % esc(p.strip()[2:]))
            else:
                parts.append('<p style="font-size:16px;line-height:1.9;color:#3F3F3F;'
                             'margin:0 0 14px 0;letter-spacing:.5px;">%s</p>' % esc(p))

    # ---- 干货清单
    tips = a.get('tips') or []
    if tips:
        items = ''.join(
            '<p style="font-size:15px;line-height:1.85;color:#3F3F3F;margin:0 0 8px 0;">'
            '<span style="color:%s;font-weight:bold;">%02d</span>&nbsp;&nbsp;%s</p>'
            % (color, i, esc(t)) for i, t in enumerate(tips, 1))
        parts.append('<section style="background:#FBF7F2;border:1px solid #F0E6DA;'
                     'border-radius:6px;padding:16px 16px 8px 16px;margin:24px 0;">'
                     '<p style="font-size:14px;font-weight:bold;color:%s;margin:0 0 12px 0;'
                     'letter-spacing:1px;">📌 划 重 点</p>%s</section>' % (color, items))

    # ---- 配图 2
    if len(imgs) > 1:
        parts.append(img_tag(imgs[1].get('src'), imgs[1].get('caption'), color))

    # ---- 结尾
    if a.get('ending'):
        parts.append('<p style="font-size:16px;line-height:1.9;color:#3F3F3F;'
                     'margin:20px 0 14px 0;letter-spacing:.5px;">%s</p>'
                     % esc(a['ending']))

    # 用户要求（2026-09-29，长期有效）：成稿里一律不出现「选题灵感来自…」这类来源说明，
    # 避免被平台判定为 AI 采集/洗稿内容。source / source_note 仅留在 drafts 里做内部溯源，
    # 不进入任何面向用户的产出（长图文、图卡、post_text、公众号 payload）。
    # 原实现会把 source_note 渲染成文末小字，已停用；如需恢复，改回下面注释块。
    # src = a.get('source') or {}
    # if src.get('title'):
    #     note = (a.get('source_note')
    #             or meta.get('source_note')
    #             or '选题灵感来自{page}当日《人民日报》公开报道，内容为本号原创改写。')
    #     parts.append(...)

    # ---- 今日还有这些精彩内容
    related = meta.get('related') or []
    if related:
        rows = ''.join(
            '<p style="font-size:14px;line-height:1.9;color:#3F3F3F;margin:0 0 8px 0;">%s</p>'
            % esc(r) for r in related)
        parts.append('<section style="background:#F7F7F7;border-radius:6px;'
                     'padding:14px 16px 6px 16px;margin:22px 0 0 0;">'
                     '<p style="font-size:14px;font-weight:bold;color:#1A1A1A;'
                     'margin:0 0 10px 0;">📌 今日还有这些精彩内容：</p>%s</section>' % rows)

    if a.get('tags'):
        parts.append('<p style="font-size:13px;color:%s;margin:14px 0 0 0;'
                     'letter-spacing:.5px;">%s</p>'
                     % (color, esc(' '.join(a['tags']))))

    if meta.get('disclaimer'):
        parts.append('<p style="font-size:12px;color:#B0B0B0;line-height:1.8;'
                     'margin:14px 0 0 0;">%s</p>' % esc(meta['disclaimer']))

    body = ''.join(parts)

    page = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>%s</title>
<style>
  body { margin:0; padding:24px 16px 60px; background:#FFFFFF;
         font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Helvetica Neue","Microsoft YaHei",sans-serif; }
  .wx { max-width:677px; margin:0 auto; }
  .hint { max-width:677px; margin:0 auto 18px; padding:10px 14px; background:#FFF8E6;
          border:1px solid #F5E1A8; border-radius:6px; font-size:12px; color:#8A6D1F; line-height:1.7; }
</style>
</head>
<body>
<div class="hint">排版预览 · 全选（Ctrl+A）复制 → 粘贴进公众号编辑器即可。若图片没带上，请到 <b>images/</b> 目录手动插入到对应位置。</div>
<div class="wx">
%s
</div>
</body>
</html>''' % (esc(a.get('title', '未命名')), body)

    return page, body


def slugify(s):
    s = re.sub(r'[\\/:*?"<>|\s]+', '_', s)
    return s[:40] or 'article'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--drafts', required=True)
    args = ap.parse_args()

    drafts = json.load(open(args.drafts, encoding='utf-8'))
    date = drafts.get('date') or datetime.now().strftime('%Y-%m-%d')
    meta = {k: drafts.get(k) for k in ('account', 'disclaimer', 'related', 'source_note')}
    meta['account'] = meta.get('account') or ''

    out_dir = os.path.join(ROOT, 'output', date)
    os.makedirs(out_dir, exist_ok=True)

    made = []
    for i, a in enumerate(drafts.get('articles', []), 1):
        page, _ = render_article(a, date, meta)
        fn = '%d_%s_%s.html' % (i, a.get('theme', 'article'), slugify(a.get('title', '')))
        open(os.path.join(out_dir, fn), 'w', encoding='utf-8').write(page)
        made.append({'file': fn, 'title': a.get('title'), 'theme': a.get('theme'),
                     'source': (a.get('source') or {}).get('title')})

    idx = ['<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"/>',
           '<title>%s 选题稿 · %s</title>' % (meta.get('account') or '', date),
           '<style>body{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;'
           'max-width:760px;margin:0 auto;padding:32px 20px 60px;color:#333;line-height:1.8;'
           'background:#fff}h1{font-size:20px}li{margin:10px 0;font-size:15px}'
           'a{color:#2E7D6B;text-decoration:none}small{color:#999}</style></head><body>']
    idx.append('<h1>%s · %s 选题稿</h1>' % (esc(meta['account']), date))
    idx.append('<p><small>共 %d 篇 ｜ 点击进入排版预览页，再全选复制到公众号编辑器</small></p><ol>' % len(made))
    for m in made:
        idx.append('<li><b>[%s]</b> <a href="%s">%s</a><br><small>来源：%s</small></li>'
                   % (esc(m['theme']), m['file'], esc(m['title']), esc(m['source'])))
    idx.append('</ol></body></html>')
    open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8').write(''.join(idx))

    print('生成 %d 篇 -> %s' % (len(made), out_dir))
    for m in made:
        print('  ' + m['file'])


if __name__ == '__main__':
    main()
