# -*- coding: utf-8 -*-
"""
中国新闻网选题抓取 + 主题匹配（用户 2026-10-28 要求接入）

数据源：www.chinanews.com.cn。
- 生活频道 /life/：健康·生活类稿件为主（→ 知识大学/美食教程）
- 文娱频道 /wy/：文化·旅游·「寻味中华」美食系列（→ 美食探店/游玩攻略）
列表页与文章页均为静态 HTML；文章 URL 形如 /jk/2026/10-28/10721990.shtml，自带发布日期。
正文容器：<div class="left_zw"> 或 <div class="content_maincontent_more">（新版布局）。
注意：/sh/、/cj/ 等频道列表页有 WAF（403），但文章详情页可正常抓取。

用法:
  python cn_fetch.py                      # 抓运行当天
  python cn_fetch.py --date 2026-10-28    # 指定日期
  python cn_fetch.py --days 3             # 放宽到近 3 天

输出:
  raw_cn/<date>.json         文章全文
  candidates_cn/<date>.json  主题匹配候选（已剔除时政/行政/过短类）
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

# 列表页（/sh/ /cj/ 等频道列表有 WAF 403，勿加）
LIST_PAGES = [
    ('https://www.chinanews.com.cn/life/', '生活'),
    ('https://www.chinanews.com.cn/wy/', '文娱'),
]

# 主题关键词（与 ct_fetch 同一套四板块）
CN_THEME_KW = {
    '游玩攻略': {
        '景区': 7, '古镇': 8, '古村': 8, '民宿': 8, '自驾': 7, '露营': 8,
        '徒步': 7, '登山': 7, '温泉': 7, '滑雪': 7, '赏花': 8, '红叶': 8,
        '银杏': 8, '赏秋': 8, '旅游': 6, '文旅': 5, '打卡': 6, '夜游': 7,
        '度假区': 6, '乐园': 6, '研学': 6, '亲子': 7, '免票': 8, '门票': 6,
        '出境游': 6, '航线': 5,
    },
    '知识大学': {
        '文物': 8, '非遗': 8, '考古': 8, '博物馆': 7, '世界遗产': 8,
        '历史': 5, '古建筑': 7, '遗址': 7, '民俗': 6, '节气': 6, '展览': 6,
        '健康': 6, '营养': 8, '睡眠': 8, '维生素': 9, '细菌': 8, '病毒': 8,
        '大脑': 8, '心理学': 8, '科学': 6, '研究': 5, '疾控': 8, '疫苗': 8,
        '医生': 6, '降压': 8, '血糖': 8, '免疫': 8,
    },
    '美食探店': {
        '寻味': 9, '美食': 8, '小吃': 8, '老字号': 8, '夜市': 7, '特产': 7,
        '美食街': 8, '早茶': 7, '火锅': 6, '烧烤': 6, '面食': 6, '菜市场': 7,
        '餐厅': 7, '餐饮': 6, '米线': 8, '粉': 5, '鸭': 5, '鸡': 5, '茶饮': 7,
        '奶茶': 7, '咖啡': 7, '外卖': 7, '必吃': 8,
    },
    '美食教程': {
        '食材': 7, '时令': 8, '尝鲜': 7, '开渔': 7, '丰收': 6, '采摘': 8,
        '做法': 8, '食谱': 9, '烹饪': 8, '怎么吃': 9, '蒸': 6, '炖': 6,
        '果': 5, '茶': 5, '蟹': 6, '鱼': 5, '柿子': 8, '板栗': 8, '萝卜': 7,
    },
}

# 通报/行政/活动软文类标题
CN_EXCLUDE_TITLE = re.compile(
    r'^关于|的通知$|公告$|公示$|拟推荐|名单公示|招标|中标|采购|'
    r'座谈会|研讨会|培训班|工作会议|动员|部署|重要讲话|'
    r'指数报告|白皮书|排行榜发布|大赛$|征集$|报名启动|'
    r'峰会$|开机$|首发$|展演$|启幕$|上线$')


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
                'Referer': 'https://www.chinanews.com.cn/',
            })
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                return r.read().decode('utf-8', 'ignore')
        except Exception as e:          # noqa: BLE001
            last = e
            time.sleep(1.2 * (i + 1))
    raise last


def clean(s):
    s = re.sub(r'<video.*?</video>', ' ', s, flags=re.S | re.I)
    s = re.sub(r'<script.*?</script>', ' ', s, flags=re.S | re.I)
    s = re.sub(r'<style.*?</style>', ' ', s, flags=re.S | re.I)
    s = re.sub(r'<br\s*/?>', '\n', s, flags=re.I)
    s = re.sub(r'</(p|div|strong|h\d)>', '\n', s, flags=re.I)
    s = re.sub(r'<[^>]+>', '', s)
    s = (s.replace('&nbsp;', ' ').replace('&amp;', '&')
          .replace('&ldquo;', '“').replace('&rdquo;', '”')
          .replace('&mdash;', '—').replace('&hellip;', '…')
          .replace('&middot;', '·').replace('&lsquo;', '‘').replace('&rsquo;', '’'))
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
    """返回 {url: channel}，收生活/文娱两频道文章详情页"""
    links = {}
    pat = re.compile(
        r'href="((?:https?://www\.chinanews\.com\.cn)?/[a-z]{1,3}/'
        r'(20\d{2})/(\d{2})-(\d{2})/\d+\.shtml)"[^>]*>(.*?)</a>', re.S)
    for list_url, name in LIST_PAGES:
        try:
            html = get(list_url)
        except Exception as e:          # noqa: BLE001
            log('  [提示] 列表 %s 获取失败: %s' % (name, e))
            continue
        n0 = len(links)
        for url, y, mo, d, t in pat.findall(html):
            if not url.startswith('http'):
                url = 'https://www.chinanews.com.cn' + url
            t = clean(t).lstrip('-（(')
            if len(t) < 6:
                continue
            links.setdefault(url, (name, '%s-%s-%s' % (y, mo, d), t))
        log('  列表[%s] 新增 %d 条' % (name, len(links) - n0))
        time.sleep(0.8)
    return links


def url_date(url):
    m = re.search(r'/20\d{2}/(\d{2})-(\d{2})/\d+\.shtml', url)
    if not m:
        return None
    y = re.search(r'/(20\d{2})/', url)
    return '%s-%s-%s' % (y.group(1), m.group(1), m.group(2)) if y else None


# ---------------------------------------------------------------- 文章页
def fetch_article(url):
    html = get(url)
    m = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S)
    if not m:
        m = re.search(r'<title>(.*?)(?:\s*-\s*中新网)?\s*</title>', html, re.S)
    title = clean(m.group(1)) if m else ''
    dm = re.search(r'name="[Dd]escription"\s+content="([^"]+)"', html)
    lead = clean(dm.group(1)) if dm else ''
    txt = re.sub(r'<script.*?</script>', ' ', html, flags=re.S)
    tm = re.search(r'20\d{2}-\d{2}-\d{2} \d{2}:\d{2}', re.sub(r'<[^>]+>', ' ', txt))
    crtime = tm.group(0) if tm else ''
    body = ''
    # 正文容器：新版 content_maincontent_more / 旧版 left_zw / 兜底 content
    for marker in ('content_maincontent_more', 'left_zw'):
        ci = html.find(marker)
        if ci < 0:
            continue
        op = html.rfind('<div', 0, ci)
        if op >= 0:
            body = balanced_div(html, op)
        if len(clean(body)) > 200:
            break
    if len(clean(body)) <= 200:
        ci = html.find('class="content"')
        if ci >= 0:
            op = html.rfind('<div', 0, ci)
            if op >= 0:
                body = balanced_div(html, op)
    return title.strip(), crtime, lead, clean(body)


# ---------------------------------------------------------------- 匹配
def score_article(art, theme_kw):
    hits, score = [], 0
    fields = [(art.get('title', ''), 5), (art.get('lead', ''), 3),
              (art.get('body', '')[:3000], 1)]
    for kw, w in theme_kw.items():
        if w <= 0:
            continue
        for text, mult in fields:
            if kw in text:
                score += w * mult
                hits.append(kw)
                break
    return score, sorted(set(hits))


def is_excluded(art):
    title = art.get('title', '')
    if CN_EXCLUDE_TITLE.search(title):
        return True, ['notice-title']
    blob = ' '.join([title, art.get('lead', ''), art.get('body', '')[:1500]])
    hit = [p for p in CONF['exclude']['patterns'] if p in blob]
    return (len(hit) > 0), hit[:5]


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=datetime.date.today().strftime('%Y-%m-%d'))
    ap.add_argument('--days', type=int, default=1,
                    help='放宽天数窗口，默认 1 = 仅运行当天')
    args = ap.parse_args()

    raw_dir = os.path.join(ROOT, 'raw_cn')
    cand_dir = os.path.join(ROOT, 'candidates_cn')
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(cand_dir, exist_ok=True)

    ok = set()
    base = datetime.date.fromisoformat(args.date)
    for k in range(args.days):
        ok.add((base - datetime.timedelta(days=k)).strftime('%Y-%m-%d'))

    log('== 抓取中国新闻网 %s（窗口 %d 天）==' % (args.date, args.days))
    links = collect_links()
    log('共获取链接 %d 条，按 URL 日期过滤 %s' % (len(links), sorted(ok)))

    all_arts, excluded, candidates = [], [], []
    for i, (url, (channel, ld, ltitle)) in enumerate(sorted(links.items()), 1):
        d = url_date(url)
        if d and d not in ok:
            continue
        try:
            title, crtime, lead, body = fetch_article(url)
        except Exception as e:          # noqa: BLE001
            log('  [跳过] %s  %s' % (url[-25:], e))
            continue
        if not title:
            title = ltitle
        if not title:
            continue
        art = {'title': title, 'url': url, 'page': '中国新闻网·' + channel,
               'lead': lead[:300], 'body': body,
               'chars': len(body), 'crtime': crtime,
               'pub_date': d or ''}
        all_arts.append(art)

        bad, why = is_excluded(art)
        if bad or art['chars'] < 300:
            excluded.append({'title': title, 'why': why or ['too-short']})
            continue
        scores = {}
        best_theme, best_score = None, 0
        for theme, kw in CN_THEME_KW.items():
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
            log('  ...已抓 %d/%d' % (i, len(links)))
        time.sleep(0.35)

    candidates.sort(key=lambda x: -x['best_score'])
    json.dump({'date': args.date, 'source': '中国新闻网(中国新闻社主办)',
               'articles': all_arts},
              open(os.path.join(raw_dir, args.date + '.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump({
        'date': args.date,
        'source': '中国新闻网（中国新闻社主办）',
        'threshold': CONF['account']['min_score_to_write'],
        'excluded_count': len(excluded),
        'candidates': [{
            'title': a['title'], 'page': a['page'], 'url': a['url'],
            'lead': a.get('lead', ''), 'chars': a.get('chars', 0),
            'crtime': a.get('crtime'), 'pub_date': a.get('pub_date'),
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
                                          a['title'][:38], a['page'], a['pub_date']))
    log('\n输出: raw_cn/%s.json  candidates_cn/%s.json' % (args.date, args.date))


if __name__ == '__main__':
    main()
