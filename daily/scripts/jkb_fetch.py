# -*- coding: utf-8 -*-
"""
健康中国（健康报网镜像）每日选题抓取 + 主题匹配

「健康中国」公众号与《健康报》同属健康报社，公众号无列表接口，
本脚本以健康报网 www.jkb.com.cn 为公开替代源。

用法:
  python jkb_fetch.py                      # 抓最近两天
  python jkb_fetch.py --date 2026-09-20

输出:
  raw_jkb/<date>.json         文章全文
  candidates_jkb/<date>.json  主题匹配候选（已剔除时政/政策类）
"""
import argparse
import datetime
import json
import os
import re
import ssl
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONF = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))

BASE = 'https://www.jkb.com.cn'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

# 健康报网栏目名
SECTION = {
    'depth': '深度', 'view': '观点', 'industryNews': '产业',
    'jkbactivists': '公告', 'news': '资讯', 'localnews': '各地',
    'horizon': '环球', 'TCM': '中医', 'hotTopics': '热点专题',
    'science': '科普', 'rkb': '人文',
}

# 健康科普特有关键词（健康报网内容以医健为主，对「知识大学」加权）
JKB_THEME_KW = {
    '知识大学': {
        '口腔': 8, '牙齿': 8, '刷牙': 8, '龋齿': 8, '近视': 8, '眼': 5,
        '睡眠': 6, '疫苗': 8, '体检': 6, '体检报告': 8, '血压': 6, '血糖': 6,
        '维生素': 8, '钙': 5, '营养': 6, '肥胖': 6, '减重': 6, '久坐': 6,
        '过敏': 6, '感冒': 6, '流感': 6, '发烧': 6, '颈椎': 6, '腰椎': 6,
        '心理': 5, '焦虑': 6, '情绪': 5, '记忆力': 6, '衰老': 6, '喝水': 6,
        '运动': 5, '跑步': 5, '按摩': 5, '穴位': 6, '中医': 4, '养生': 6,
        '食物': 5, '早餐': 6, '晚餐': 6, '零食': 6, '咖啡': 6, '茶': 5,
    },
}

# 健康报网特有的政策/行政类标题（这类是工作报道，不适合改成生活科普）
JKB_EXCLUDE_TITLE = re.compile(
    r'印发|工作方案|工作要点|实施方案|条例|征求意见|座谈|部署|调研|考察|会见|'
    r'公报|通报|表彰|任职|免职|任免|揭牌|启动会|签约|研讨会|论坛开幕|博览会|'
    r'招标|采购|公示|公报|年鉴')

FOOD_KW = CONF['themes'].get('美食教程', {}).get('keywords', []) if isinstance(
    CONF.get('themes'), dict) else []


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
                'Referer': BASE + '/',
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
    s = re.sub(r'</(p|div|strong)>', '\n', s, flags=re.I)
    s = re.sub(r'<[^>]+>', '', s)
    s = (s.replace('&nbsp;', ' ').replace('&emsp;', '')
          .replace('&amp;', '&').replace('&ldquo;', '“').replace('&rdquo;', '”')
          .replace('&mdash;', '—').replace('&hellip;', '…')
          .replace('&quot;', '"').replace('&#39;', "'"))
    s = re.sub(r'[ \t\u3000]+', ' ', s)
    s = re.sub(r'\n\s*\n+', '\n', s)
    return s.strip()


def extract_block(html, block_id):
    m = re.search(r'<(?:div|code)[^>]*id="%s"[^>]*>(.*?)</(?:div|code)>' % block_id,
                  html, re.S | re.I)
    return m.group(1) if m else ''


# ---------------------------------------------------------------- 文章链接
def collect_links():
    """合并 移动端列表接口(m_index.json) + 首页HTML链接。返回 {url: title}"""
    links = {}

    # 1) 移动端列表接口（约 100 条，含最新文章）
    try:
        data = json.loads(get(BASE + '/static/data/appjson/m_index.json'))
        for it in data:
            f = (it.get('file') or '').strip()
            t = (it.get('title') or '').strip()
            if f and t and f.endswith('.html'):
                links[BASE + '/' + f.lstrip('/')] = t
    except Exception as e:              # noqa: BLE001
        log('  [提示] m_index.json 获取失败: %s' % e)

    # 2) 首页 HTML 里的链接（深度/观点等）
    try:
        html = get(BASE + '/')
        for href, text in re.findall(
                r'<a[^>]+href="((?:https?://www\.jkb\.com\.cn)?/news/[A-Za-z]+/\d{4}/\d{4}/\d+\.html)"[^>]*>(.*?)</a>',
                html, re.S):
            text = clean(text)
            if not text or len(text) < 6:
                continue
            if not href.startswith('http'):
                href = BASE + href
            links.setdefault(href, text)
    except Exception as e:              # noqa: BLE001
        log('  [提示] 首页获取失败: %s' % e)

    return links


def url_date(url):
    """从 URL 提取 'YYYYMMDD'，取不到返回 None"""
    m = re.search(r'/(\d{4})/(\d{4})/\d+\.html', url)
    return (m.group(1) + m.group(2)) if m else None


def sec_name(url):
    m = re.search(r'\.cn/([a-zA-Z]+)(?:/([a-zA-Z_]+))?/', url)
    if not m:
        return '资讯'
    if m.group(1) == 'news':
        return SECTION.get(m.group(2), '资讯')
    if m.group(1) == 'hyfz':
        return '行业资讯'
    return m.group(1)


# ---------------------------------------------------------------- 文章页
def fetch_article(url):
    html = get(url)
    info = extract_block(html, 'ttde_info')
    meta = {}
    m = re.search(r'\{.*\}', info, re.S)
    if m:
        try:
            meta = json.loads(m.group(0))
        except Exception:               # noqa: BLE001
            meta = {}
    title = (meta.get('title') or '').strip()
    crtime = (meta.get('crtime') or '').strip()[:10]
    lead = clean(extract_block(html, 'ttde_remark'))
    body = clean(extract_block(html, 'ttde_con'))
    return title, crtime, lead, body


# ---------------------------------------------------------------- 匹配
def score_article(art, theme_kw):
    hits, score = [], 0
    fields = [(art.get('title', ''), 5), (art.get('lead', ''), 3),
              (art.get('body', '')[:3000], 1)]
    merged = dict(theme_kw)
    for kw in FOOD_KW:
        merged.setdefault(kw, 4)
    for kw, w in merged.items():
        for text, mult in fields:
            if kw in text:
                score += w * mult
                hits.append(kw)
                break
    return score, sorted(set(hits))


def is_excluded(art):
    title = art.get('title', '')
    if JKB_EXCLUDE_TITLE.search(title):
        return True, ['policy-title']
    blob = ' '.join([title, art.get('lead', ''), art.get('body', '')[:1500]])
    hit = [p for p in CONF['exclude']['patterns'] if p in blob]
    return (len(hit) > 0), hit[:5]


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=datetime.date.today().strftime('%Y-%m-%d'))
    ap.add_argument('--no-body', action='store_true')
    args = ap.parse_args()

    y, m, d = args.date.split('-')
    date_path = '%s%s%s' % (y, m, d)
    prev = (datetime.date(int(y), int(m), int(d))
            - datetime.timedelta(days=1)).strftime('%Y%m%d')

    raw_dir = os.path.join(ROOT, 'raw_jkb')
    cand_dir = os.path.join(ROOT, 'candidates_jkb')
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(cand_dir, exist_ok=True)

    log('== 抓取健康报网（健康中国替代源）%s ==' % args.date)
    links = collect_links()
    log('共获取链接 %d 条' % len(links))

    keep = {u: t for u, t in links.items()
            if url_date(u) in (date_path, prev)}
    log('近两日文章 %d 篇' % len(keep))

    all_arts, excluded, candidates = [], [], []
    for i, (url, t) in enumerate(sorted(keep.items()), 1):
        page = '健康报网·' + sec_name(url)
        try:
            if args.no_body:
                title, crtime, lead, body = t, '', '', ''
            else:
                title, crtime, lead, body = fetch_article(url)
            title = title or t
        except Exception as e:          # noqa: BLE001
            log('  [跳过] %s  %s' % (t[:30], e))
            continue
        art = {'title': title, 'url': url, 'page': page,
               'lead': lead[:300], 'body': body,
               'chars': len(body), 'crtime': crtime}
        all_arts.append(art)

        bad, why = is_excluded(art)
        if bad:
            excluded.append({'title': title, 'why': why})
            continue
        scores = {}
        best_theme, best_score = None, 0
        for theme, kw in JKB_THEME_KW.items():
            s, hits = score_article(art, kw)
            scores[theme] = {'score': s, 'hits': hits}
            if s > best_score:
                best_theme, best_score = theme, s
        art['scores'] = scores
        art['best_theme'] = best_theme
        art['best_score'] = best_score
        if best_score > 0:
            candidates.append(art)
        if i % 10 == 0:
            log('  ...已抓 %d/%d' % (i, len(keep)))
        time.sleep(0.4)

    candidates.sort(key=lambda x: -x['best_score'])
    json.dump({'date': args.date, 'source': '健康报网(健康中国替代源)',
               'articles': all_arts},
              open(os.path.join(raw_dir, args.date + '.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump({
        'date': args.date,
        'source': '健康中国公众号替代源（健康报网，同属健康报社）',
        'threshold': CONF['account']['min_score_to_write'],
        'excluded_count': len(excluded),
        'candidates': [{
            'title': a['title'], 'page': a['page'], 'url': a['url'],
            'lead': a.get('lead', ''), 'chars': a.get('chars', 0),
            'best_theme': a.get('best_theme'),
            'best_score': a.get('best_score'),
            'scores': a.get('scores', {}),
            'body_head': (a.get('body', '') or '')[:1200],
        } for a in candidates
          if a.get('best_score', 0) >= CONF['account']['min_score_to_write']],
    }, open(os.path.join(cand_dir, args.date + '.json'), 'w',
            encoding='utf-8'), ensure_ascii=False, indent=1)

    log('\n== 主题匹配结果（剔除时政/政策类 %d 篇）==' % len(excluded))
    for a in candidates[:20]:
        if a['best_score'] <= 0:
            continue
        log('  [%2d分/%s] %s  <%s>' % (a['best_score'], a['best_theme'],
                                       a['title'][:38], a['page']))
    log('\n输出: raw_jkb/%s.json  candidates_jkb/%s.json' % (args.date, args.date))


if __name__ == '__main__':
    main()
