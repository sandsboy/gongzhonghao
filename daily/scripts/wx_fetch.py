# -*- coding: utf-8 -*-
"""
中国天气网（中国气象局公共气象服务中心）每日选题抓取 + 主题匹配

数据源：www.weather.com.cn / news.weather.com.cn。
列表页与正文页均为服务端渲染，正文在 class="articleBody" 容器内。

用法:
  python wx_fetch.py                      # 抓最近 3 天
  python wx_fetch.py --date 2026-09-23

输出:
  raw_wx/<date>.json         文章全文
  candidates_wx/<date>.json  主题匹配候选（已剔除纯预报/预警通报类）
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

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

# 列表页（生活 / 旅游 / 天气新闻）
LIST_PAGES = [
    ('http://www.weather.com.cn/life/', '生活'),
    ('http://www.weather.com.cn/trip/index.shtml', '旅游'),
    ('http://news.weather.com.cn/', '天气新闻'),
]

# 主题关键词
WX_THEME_KW = {
    '游玩攻略': {
        '赏秋': 8, '红叶': 8, '银杏': 8, '赏月': 7, '赏花': 7, '朝霞': 6,
        '晚霞': 6, '出游': 7, '旅游': 5, '景区': 6, '自驾': 6, '露营': 7,
        '徒步': 6, '登山': 6, '秋游': 8, '地图': 5, '观赏': 6, '日出': 5,
    },
    '知识大学': {
        '感冒': 6, '过敏': 6, '花粉': 7, '润燥': 7, '秋燥': 7, '养生': 6,
        '中暑': 6, '心脑血管': 7, '补水': 5, '湿气': 6, '穿衣': 6, '着凉': 6,
        '血压': 6, '呼吸道': 6, '干燥': 5, '保暖': 5, '秋冻': 7, '贴秋膘': 7,
    },
    '美食教程': {
        '秋菜': 8, '吃秋': 6, '食疗': 7, '润肺': 7, '食材': 6, '喝汤': 6,
        '贴膘': 7, '食补': 7, '进补': 7, '时令': 6, '丰收': 5, '柿': 5,
        '梨': 5, '藕': 5, '蟹': 6,
    },
}

# 纯通报类标题（天气公报、预警通知，不适合改成生活内容）
WX_EXCLUDE_TITLE = re.compile(
    r'未来三天|未来十天|航空天气预报|公路气象预报|森林火险|地质灾害气象|'
    r'发布\w*预警|预警信号|继续发布|雷达|云图|气候变化白皮书|公报$')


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
                'Referer': 'http://www.weather.com.cn/',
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
    s = re.sub(r'</(p|div|strong|h\d)>', '\n', s, flags=re.I)
    s = re.sub(r'<[^>]+>', '', s)
    s = (s.replace('&nbsp;', ' ').replace('&amp;', '&')
          .replace('&ldquo;', '“').replace('&rdquo;', '”')
          .replace('&mdash;', '—').replace('&hellip;', '…'))
    s = re.sub(r'[ \t\u3000]+', ' ', s)
    s = re.sub(r'\n\s*\n+', '\n', s)
    return s.strip()


def balanced_div(html, start):
    op = html.find('<div', start)
    if op < 0:
        return ''
    i, depth, n = op, 0, len(html)
    while i < n:
        mo = html.find('<div', i)
        mc = html.find('</div>', i)
        if mc < 0:
            break
        if 0 <= mo < mc:
            depth += 1
            i = mo + 4
        else:
            depth -= 1
            i = mc + 6
            if depth == 0:
                gt = html.find('>', op)
                return html[gt + 1:mc] if gt >= 0 else ''
    return html[op:op + 60000]


# ---------------------------------------------------------------- 文章链接
def collect_links():
    """返回 {url: channel}，仅收 weather.com.cn 生活/旅游/新闻详情页"""
    links = {}
    pat = re.compile(
        r'href="(https?://www\.weather\.com\.cn/(?:life|trip|news)/20\d{2}/\d{2}/\d+\.shtml'
        r'|https?://news\.weather\.com\.cn/20\d{2}/\d{2}/\d+\.shtml)'
        r'"[^>]*>(.*?)</a>', re.S)
    for list_url, name in LIST_PAGES:
        try:
            html = get(list_url)
        except Exception as e:          # noqa: BLE001
            log('  [提示] 列表 %s 获取失败: %s' % (name, e))
            continue
        n0 = len(links)
        for url, t in pat.findall(html):
            t = clean(t)
            if len(t) < 6:
                continue
            links.setdefault(url, name)
        log('  列表[%s] 新增 %d 条' % (name, len(links) - n0))
        time.sleep(0.8)
    return links


def url_date(url):
    m = re.search(r'/(20\d{2})/(\d{2})/\d+\.shtml', url)
    return (m.group(1) + m.group(2)) if m else None


# ---------------------------------------------------------------- 文章页
def fetch_article(url):
    html = get(url)
    m = re.search(r'<title>(.*?)(?:\s*-\s*[^-]*资讯)?\s*</title>', html, re.S)
    title = clean(m.group(1)) if m else ''
    # 发布时间
    txt = re.sub(r'<script.*?</script>', ' ', html, flags=re.S)
    tm = re.search(r'20\d{2}-\d{2}-\d{2} \d{2}:\d{2}', re.sub(r'<[^>]+>', ' ', txt))
    crtime = tm.group(0) if tm else ''
    # 正文（articleBody 容器，配平提取）
    idx = html.find('articleBody')
    body = balanced_div(html, idx - 200) if idx >= 0 else ''
    lead = ''
    return title.strip(), crtime, lead, clean(body)


# ---------------------------------------------------------------- 匹配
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
    title = art.get('title', '')
    if WX_EXCLUDE_TITLE.search(title):
        return True, ['notice-title']
    blob = ' '.join([title, art.get('lead', ''), art.get('body', '')[:1500]])
    hit = [p for p in CONF['exclude']['patterns'] if p in blob]
    return (len(hit) > 0), hit[:5]


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=datetime.date.today().strftime('%Y-%m-%d'))
    args = ap.parse_args()

    raw_dir = os.path.join(ROOT, 'raw_wx')
    cand_dir = os.path.join(ROOT, 'candidates_wx')
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(cand_dir, exist_ok=True)

    # 天气网生活类更新慢，放宽到近 7 天；URL 只含年月无日，靠文章页 crtime 过滤
    ok = set()
    today = datetime.date.today()
    for k in range(7):
        ok.add((today - datetime.timedelta(days=k)).strftime('%Y-%m-%d'))

    log('== 抓取中国天气网 %s ==' % args.date)
    links = collect_links()
    log('共获取链接 %d 条，取正文后按发布时间过滤近 7 日' % len(links))

    keep = links

    all_arts, excluded, candidates = [], [], []
    for i, (url, channel) in enumerate(sorted(keep.items()), 1):
        try:
            title, crtime, lead, body = fetch_article(url)
        except Exception as e:          # noqa: BLE001
            log('  [跳过] %s  %s' % (url[-25:], e))
            continue
        if not title:
            continue
        if (crtime or '')[:10] not in ok:
            continue  # 太旧，丢弃（不进 raw，避免反复重选旧文）
        art = {'title': title, 'url': url, 'page': '中国天气网·' + channel,
               'lead': lead[:300], 'body': body,
               'chars': len(body), 'crtime': crtime}
        all_arts.append(art)

        bad, why = is_excluded(art)
        if bad or art['chars'] < 300:
            excluded.append({'title': title, 'why': why or ['too-short']})
            continue
        scores = {}
        best_theme, best_score = None, 0
        for theme, kw in WX_THEME_KW.items():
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
        time.sleep(0.35)

    candidates.sort(key=lambda x: -x['best_score'])
    json.dump({'date': args.date, 'source': '中国天气网(中国气象局)',
               'articles': all_arts},
              open(os.path.join(raw_dir, args.date + '.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump({
        'date': args.date,
        'source': '中国天气网（中国气象局公共气象服务中心主办）',
        'threshold': CONF['account']['min_score_to_write'],
        'excluded_count': len(excluded),
        'candidates': [{
            'title': a['title'], 'page': a['page'], 'url': a['url'],
            'lead': a.get('lead', ''), 'chars': a.get('chars', 0),
            'crtime': a.get('crtime'),
            'best_theme': a.get('best_theme'),
            'best_score': a.get('best_score'),
            'scores': a.get('scores', {}),
            'body_head': (a.get('body', '') or '')[:1200],
        } for a in candidates
          if a.get('best_score', 0) >= CONF['account']['min_score_to_write']],
    }, open(os.path.join(cand_dir, args.date + '.json'), 'w',
            encoding='utf-8'), ensure_ascii=False, indent=1)

    log('\n== 主题匹配结果（剔除通报/过短类 %d 篇）==' % len(excluded))
    for a in candidates[:20]:
        if a['best_score'] <= 0:
            continue
        log('  [%2d分/%s] %s  <%s %s>' % (a['best_score'], a['best_theme'],
                                          a['title'][:38], a['page'], a['crtime']))
    log('\n输出: raw_wx/%s.json  candidates_wx/%s.json' % (args.date, args.date))


if __name__ == '__main__':
    main()
