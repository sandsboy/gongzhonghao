# -*- coding: utf-8 -*-
"""
人民日报每日选题抓取 + 主题匹配

用法:
  python rmrb_fetch.py                      # 抓今天
  python rmrb_fetch.py --date 2026-09-11    # 抓指定日期
  python rmrb_fetch.py --date 2026-09-11 --no-body   # 只抓标题，不抓正文（快）

输出:
  raw/<date>.json         当日全部版面文章（含正文）
  candidates/<date>.json  三个主题的匹配候选（已剔除时政类）
"""
import argparse
import datetime
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONF = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def log(msg):
    sys.stdout.write(str(msg) + '\n')
    sys.stdout.flush()


def get(url, tries=3, timeout=25):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': UA,
                'Accept-Language': 'zh-CN,zh;q=0.9',
                'Referer': 'http://paper.people.com.cn/rmrb/',
            })
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                return r.read().decode('utf-8', 'ignore')
        except Exception as e:          # noqa: BLE001
            last = e
            time.sleep(1.2 * (i + 1))
    raise last


def clean(s):
    s = re.sub(r'<script.*?</script>', ' ', s, flags=re.S | re.I)
    s = re.sub(r'<style.*?</style>', ' ', s, flags=re.S | re.I)
    s = re.sub(r'<br\s*/?>', '\n', s, flags=re.I)
    s = re.sub(r'</p>', '\n', s, flags=re.I)
    s = re.sub(r'<[^>]+>', '', s)
    s = (s.replace('&nbsp;', ' ').replace('&amp;', '&')
          .replace('&ldquo;', '“').replace('&rdquo;', '”')
          .replace('&mdash;', '—').replace('&hellip;', '…')
          .replace('&quot;', '"').replace('&#39;', "'"))
    s = re.sub(r'[ \t\u3000]+', ' ', s)
    s = re.sub(r'\n\s*\n+', '\n', s)
    return s.strip()


# ---------------------------------------------------------------- 版面抓取
def fetch_page(date_path, node):
    """返回 (版面名, [文章...]) 或 None"""
    base = CONF['source']['base']
    url = '%s/layout/%s/node_%02d.html' % (base, date_path, node)
    try:
        html = get(url)
    except Exception:
        return None
    if len(html) < 1500:
        return None

    m = re.search(r'第\s*\d+\s*版[：:]\s*([^<\n]{1,20})', html)
    page_name = ('第%02d版：%s' % (node, m.group(1).strip())) if m else ('第%02d版' % node)

    seen, arts = set(), []
    for href, title in re.findall(r'<a\s+href="([^"]*content_\d+\.html)"[^>]*>(.*?)</a>', html, re.S):
        t = clean(title)
        if not t or href in seen:
            continue
        seen.add(href)
        arts.append({
            'title': t,
            'url': urllib.request.urljoin(url, href),
        })
    if not arts:
        return None
    return page_name, arts


def fetch_body(url):
    """抓正文：引题 h3 / 主标题 h1 / 副题 h2 / 署名 / 正文 ozoom"""
    try:
        html = get(url)
    except Exception:
        return None
    block = re.search(r'<div class="article">(.*?)<div id="ozoom">(.*?)</div>',
                      html, re.S)
    if not block:
        return None
    head, body = block.group(1), block.group(2)

    def first(tag):
        m = re.search(r'<%s[^>]*>(.*?)</%s>' % (tag, tag), head, re.S)
        return clean(m.group(1)) if m else ''

    byline = ''
    m = re.search(r'<p class="sec">(.*?)</p>', head, re.S)
    if m:
        byline = clean(m.group(1))

    paras = [clean(p) for p in re.findall(r'<p[^>]*>(.*?)</p>', body, re.S)]
    text = '\n'.join([p for p in paras if p])
    return {'lead': first('h3'), 'headline': first('h1'), 'sub': first('h2'),
            'byline': byline, 'body': text, 'chars': len(text)}


# ---------------------------------------------------------------- 主题匹配
def score_article(art, theme_kw):
    hits, score = [], 0
    fields = [(art.get('title', ''), 5), (art.get('lead', ''), 3),
              (art.get('body', '')[:3000], 1)]
    for kw, w in theme_kw.items():
        for text, mult in fields:
            if kw in text:
                score += w * mult
                hits.append(kw)
                break
    return score, sorted(set(hits))


def is_excluded(art):
    blob = ' '.join([art.get('title', ''), art.get('lead', ''), art.get('sub', ''),
                     art.get('byline', ''), art.get('body', '')[:1500]])
    hit = [p for p in CONF['exclude']['patterns'] if p in blob]
    return (len(hit) > 0), hit[:5]


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=datetime.date.today().strftime('%Y-%m-%d'))
    ap.add_argument('--no-body', action='store_true', help='只抓标题不抓正文')
    args = ap.parse_args()

    y, m, d = args.date.split('-')
    date_path = '%s%s/%s' % (y, m, d)

    raw_dir = os.path.join(ROOT, 'raw')
    cand_dir = os.path.join(ROOT, 'candidates')
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(cand_dir, exist_ok=True)

    log('== 抓取《人民日报》%s ==' % args.date)
    pages, all_arts = [], []
    for node in range(1, CONF['source']['max_pages'] + 1):
        r = fetch_page(date_path, node)
        if not r:
            log('  第%02d版: 无内容，停止翻版' % node)
            break
        page_name, arts = r
        log('  %s  文章 %d 篇' % (page_name, len(arts)))
        pages.append(page_name)
        for a in arts:
            a['page'] = page_name
            all_arts.append(a)

    log('共 %d 个版面 / %d 篇文章' % (len(pages), len(all_arts)))

    excluded, candidates = [], []
    if not args.no_body:
        for i, a in enumerate(all_arts, 1):
            b = fetch_body(a['url'])
            if b:
                a.update(b)
            # 标题以正文页 h1 为准（版面页标题偶有省略号）
            if b and b.get('headline') and len(b['headline']) > len(a['title']):
                a['title'] = b['headline']
            blob = ' '.join([a.get('title', ''), a.get('lead', ''), a.get('sub', '')])
            ex, why = is_excluded(a)
            if ex:
                a['exclude_reason'] = why
                excluded.append(a)
            else:
                scores = {}
                for theme, kw in CONF['themes'].items():
                    s, h = score_article(a, kw['weight_keywords'])
                    scores[theme] = {'score': s, 'hits': h}
                a['scores'] = scores
                a['best_theme'] = max(scores, key=lambda k: scores[k]['score'])
                a['best_score'] = scores[a['best_theme']]['score']
                candidates.append(a)
            if i % 10 == 0:
                log('  ...正文已抓 %d/%d' % (i, len(all_arts)))

    candidates.sort(key=lambda x: -x['best_score'])

    json.dump({'date': args.date, 'pages': pages, 'articles': all_arts},
              open(os.path.join(raw_dir, args.date + '.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    json.dump({
        'date': args.date,
        'threshold': CONF['account']['min_score_to_write'],
        'excluded_count': len(excluded),
        'candidates': [{
            'title': a['title'], 'page': a['page'], 'url': a['url'],
            'lead': a.get('lead', ''), 'sub': a.get('sub', ''),
            'byline': a.get('byline', ''), 'chars': a.get('chars', 0),
            'best_theme': a.get('best_theme'), 'best_score': a.get('best_score'),
            'scores': a.get('scores', {}),
            'body_head': (a.get('body', '') or '')[:1200],
        } for a in candidates if a.get('best_score', 0) >= CONF['account']['min_score_to_write']],
    }, open(os.path.join(cand_dir, args.date + '.json'), 'w', encoding='utf-8'),
        ensure_ascii=False, indent=1)

    log('\n== 主题匹配结果（已自动剔除时政类 %d 篇）==' % len(excluded))
    for a in candidates[:20]:
        if a['best_score'] <= 0:
            continue
        log('  [%2d分/%s] %s  <%s>' % (a['best_score'], a['best_theme'],
                                       a['title'][:38], a['page']))
    log('\n输出: raw/%s.json  candidates/%s.json' % (args.date, args.date))


if __name__ == '__main__':
    main()
