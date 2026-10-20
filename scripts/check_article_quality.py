"""文章模式质量闸门：确保每篇是「图文并茂的图文消息」，而不是长图拼接（用户2026-10-19）。

为什么要有这道闸门：**公众号流量主的广告是微信自动插入正文的**，它只在图文消息
（article_type=news、有真实文字段落）里有机会出现；整篇图片拼接（文字烤进图里、
或用 newspic 图片消息）没有文字节点，广告插不进去。所以文章模式必须满足：

  段数 ≥ 12、单段 ≤ 120 字、字数 ≥ 1200、图片 ≤ 3 张、小节 ≥ 4、插入点 ≥ 1

用法：
  & '<PY>' '<ROOT>\\scripts\\check_article_quality.py' --date 2026-10-19
  & '<PY>' '<ROOT>\\scripts\\check_article_quality.py' --date 2026-10-19 --json

退出码 0 = 全部 PASS；1 = 有 FAIL（必须回炉重写/重渲染，不许带着 FAIL 去推送）。
"""
import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RULES = {"min_paragraphs": 12, "max_paragraph_len": 120, "min_chars": 1200,
         "max_images": 3, "min_sections": 4, "min_slots": 1}


def strip_tags(html):
    h = re.sub(r'<img[^>]*>', '', html, flags=re.S)
    h = re.sub(r'<style.*?</style>', '', h, flags=re.S)
    h = re.sub(r'<[^>]+>', '', h)
    return re.sub(r'\s', '', h)


def paragraphs_of(article):
    return [p for s in article.get('sections', []) for p in (s.get('p') or s.get('paras') or [])]


def check_drafts(drafts_path, slots_map=None):
    data = json.load(open(drafts_path, encoding='utf-8'))
    out = []
    for i, a in enumerate(data.get('articles', []), 1):
        paras = paragraphs_of(a)
        lens = [len(re.sub(r'\s', '', p)) for p in paras]
        title = a.get('title', '')
        images = a.get('images') or []
        secs = a.get('sections', [])
        # 字数口径与渲染产物一致：导语 + 正文 + 划重点 + 结尾 + 相关阅读 + 标签
        chunks = list(paras)
        chunks += list(a.get('lead') or [])
        chunks += list(a.get('tips') or [])
        chunks += [a.get('ending') or '']
        chunks += list(a.get('related') or [])
        chunks += [' '.join(a.get('tags') or [])]
        chars = len(re.sub(r'\s', '', ''.join(chunks)))
        slots = len((slots_map or {}).get(title, []))
        rows = [
            ('段数 %d ≥ %d' % (len(paras), RULES['min_paragraphs']), len(paras) >= RULES['min_paragraphs']),
            ('单段最长 %d ≤ %d' % (max(lens or [0]), RULES['max_paragraph_len']),
             (max(lens or [0]) <= RULES['max_paragraph_len'])),
            ('字数 %d ≥ %d' % (chars, RULES['min_chars']), chars >= RULES['min_chars']),
            ('图片 %d ≤ %d' % (len(images), RULES['max_images']), len(images) <= RULES['max_images']),
            ('小节 %d ≥ %d' % (len(secs), RULES['min_sections']), len(secs) >= RULES['min_sections']),
            ('广告插入点 %d ≥ %d' % (slots, RULES['min_slots']), slots >= RULES['min_slots']),
        ]
        out.append({'idx': i, 'title': title, 'theme': a.get('theme', ''),
                    'chars': chars, 'paragraphs': len(paras), 'images': len(images),
                    'sections': len(secs), 'slots': slots,
                    'checks': rows, 'pass': all(ok for _, ok in rows)})
    return out


def check_rendered(date, results):
    """再扫一遍渲染产物：HTML 里的正文不能是「几乎没字的图片流」，payload 必须是图文消息。"""
    extra = []
    for f in sorted(glob.glob(os.path.join(ROOT, 'output', date, '*.html'))):
        if f.endswith('index.html'):
            continue
        html = open(f, encoding='utf-8', errors='ignore').read()
        body = html.split('<div class="wx">', 1)[-1]
        chars = len(strip_tags(body))
        imgs = body.count('<img')
        ok = chars >= RULES['min_chars'] and imgs <= RULES['max_images'] * 2
        extra.append({'file': os.path.basename(f), 'chars': chars, 'imgs': imgs, 'pass': ok})
    pdir = os.path.join(ROOT, 'wechat_payload', date)
    payloads = []
    for f in sorted(glob.glob(os.path.join(pdir, '*_article_*.json'))):
        p = json.load(open(f, encoding='utf-8'))
        at = p.get('article_type', 'news')
        payloads.append({'file': os.path.basename(f), 'article_type': at,
                         'pass': at != 'newspic'})
    return extra, payloads


def load_slots(date):
    p = os.path.join(ROOT, 'output', date, 'ad_slots.json')
    if not os.path.exists(p):
        return {}
    try:
        info = json.load(open(p, encoding='utf-8'))
        return {a.get('title', ''): a.get('slots') or [] for a in info.get('articles', [])}
    except Exception:
        return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True)
    ap.add_argument('--drafts', default='')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    drafts_path = args.drafts or os.path.join(ROOT, 'drafts', args.date + '.json')
    if not os.path.exists(drafts_path):
        print('找不到稿件：%s' % drafts_path)
        sys.exit(1)

    results = check_drafts(drafts_path, load_slots(args.date))
    rendered, payloads = check_rendered(args.date, results)

    if args.json:
        print(json.dumps({'date': args.date, 'rules': RULES, 'articles': results,
                          'rendered': rendered, 'payloads': payloads},
                         ensure_ascii=False, indent=2))
    else:
        print('== 文章模式质量闸门 %s（规则：段≥%d、单段≤%d 字、字数≥%d、图≤%d、小节≥%d、插入点≥%d）'
              % (args.date, RULES['min_paragraphs'], RULES['max_paragraph_len'],
                 RULES['min_chars'], RULES['max_images'], RULES['min_sections'],
                 RULES['min_slots']))
        for r in results:
            print('%s %s [%s]' % ('PASS' if r['pass'] else 'FAIL', r['title'][:22], r['theme']))
            for label, ok in r['checks']:
                print('    %s %s' % ('OK ' if ok else 'NG ', label))
        for r in rendered:
            print('%s 渲染 %s：正文 %d 字 / %d 图' % ('OK ' if r['pass'] else 'NG ', r['file'][:30],
                                                    r['chars'], r['imgs']))
        for p in payloads:
            print('%s payload %s：article_type=%s（图文消息才能被微信自动插广告）'
                  % ('OK ' if p['pass'] else 'NG ', p['file'], p['article_type']))

    bad = ([r for r in results if not r['pass']]
           + [r for r in rendered if not r['pass']]
           + [p for p in payloads if not p['pass']])
    if bad:
        print('\n共 %d 项不达标：文章模式必须是「文字为主的图文消息」，'
              '图片拼接/图片消息插不进广告，先回炉再推送。' % len(bad))
        sys.exit(1)
    print('\n全部 PASS：%d 篇均为图文并茂的图文消息，微信自动插广告有机会生效。' % len(results))


if __name__ == '__main__':
    main()
