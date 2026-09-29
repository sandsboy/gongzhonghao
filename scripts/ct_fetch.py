# -*- coding: utf-8 -*-
"""
中国旅游报（中国旅游新闻网，文化和旅游部主管）选题抓取 + 主题匹配

数据源：www.ctnews.com.cn。
频道列表页形如 https://www.ctnews.com.cn/<栏目>/node_NNNN.html，
正文页形如 .../<栏目>/content/2026-09/24/content_192395.html（URL 自带发布日期）。
正文容器：<div class="article"> → <div class="article-info"> → <div class="content">。

用法:
  python ct_fetch.py                      # 抓运行当天
  python ct_fetch.py --date 2026-09-29    # 指定日期（按 URL 日期过滤）
  python ct_fetch.py --days 2             # 放宽到近 2 天（默认仅当天）

输出:
  raw_ct/<date>.json         文章全文
  candidates_ct/<date>.json  主题匹配候选（已剔除时政/产业报告/监管通报类）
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

# 频道列表页（跳过 时政/产业/监管/报告 等不适合改写的频道）
LIST_PAGES = [
    ('https://www.ctnews.com.cn/jujiao/node_1823.html', '聚焦'),
    ('https://www.ctnews.com.cn/dongtai/node_1824.html', '动态'),
    ('https://www.ctnews.com.cn/wenhua/node_1827.html', '文化'),
    ('https://www.ctnews.com.cn/hongse/node_1828.html', '红色'),
    ('https://www.ctnews.com.cn/xiangcun/node_1829.html', '乡村'),
    ('https://www.ctnews.com.cn/huanqiu/node_1833.html', '环球'),
    ('https://www.ctnews.com.cn/renwu/node_1832.html', '人物'),
]

# 主题关键词
CT_THEME_KW = {
    '游玩攻略': {
        '景区': 7, '古镇': 8, '古村': 8, '民宿': 8, '自驾': 7, '露营': 8,
        '徒步': 7, '登山': 7, '温泉': 7, '滑雪': 7, '赏花': 8, '红叶': 8,
        '银杏': 8, '赏秋': 8, '旅游线路': 8, '打卡': 6, '夜游': 7, '夜市': 7,
        '度假区': 6, '乐园': 6,         '研学': 6, '亲子': 7, '免票': 8, '半价': 7, '门票': 6, '乡村游': 8, '微度假': 8, '周边游': 8,
    },
    '知识大学': {
        '文物': 8, '非遗': 8, '考古': 8, '博物馆': 7, '世界遗产': 8,
        '历史': 5, '古建筑': 7, '石窟': 7, '遗址': 7, '民俗': 6, '节气': 6,
        '文化遗产': 8, '传统村落': 8, '地质': 6, '自然': 4,
    },
    '美食探店': {
        '美食': 8, '小吃': 8, '老字号': 8, '夜市': 7, '特产': 7, '美食街': 8,
        '早茶': 7, '火锅': 6, '烧烤': 6, '面食': 6, '非遗美食': 9, '菜市场': 7,
    },
    '美食教程': {
        '食材': 6, '时令': 7, '尝鲜': 7, '开渔': 7, '丰收': 6, '采摘': 8,
        '果': 5, '茶': 5, '蟹': 6, '鱼': 5,
    },
}

# 通报/行政/软文类标题（不适合改成生活内容）
CT_EXCLUDE_TITLE = re.compile(
    r'^关于|的通知$|公告$|公示$|拟推荐|名单公示|招标|中标|采购|'
    r'座谈会|研讨会|培训班|工作会议|动员|部署|重要讲话|'
    r'指数报告|白皮书|排行榜发布|大赛$|征集$|报名启动')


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
                'Referer': 'https://www.ctnews.com.cn/',
            })
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                return r.read().decode('utf-8', 'ignore')
        except Exception as e:          # noqa: BLE001
            last = e
            time.sleep(1.2 * (i + 1))
    raise last


def clean(s):
    s = re.sub(r'<video.*?</video>', ' ', s, flags=re.S | re.I)  # 去 video 兜底文字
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
    """返回 {url: channel}，仅收 ctnews 各频道 content 详情页"""
    links = {}
    pat = re.compile(
        r'href="((?:https?://www\.ctnews\.com\.cn)?/[a-z]+/content/'
        r'20\d{2}-\d{2}/\d{2}/content_\d+\.html)"[^>]*>(.*?)</a>', re.S)
    for list_url, name in LIST_PAGES:
        try:
            html = get(list_url)
        except Exception as e:          # noqa: BLE001
            log('  [提示] 列表 %s 获取失败: %s' % (name, e))
            continue
        n0 = len(links)
        for url, t in pat.findall(html):
            if not url.startswith('http'):
                url = 'https://www.ctnews.com.cn' + url
            t = clean(t)
            if len(t) < 6:
                continue
            links.setdefault(url, name)
        log('  列表[%s] 新增 %d 条' % (name, len(links) - n0))
        time.sleep(0.8)
    return links


def url_date(url):
    """正文 URL 自带日期：/content/2026-09/24/content_xxx.html"""
    m = re.search(r'/content/(20\d{2})-(\d{2})/(\d{2})/content_', url)
    return ('%s-%s-%s' % (m.group(1), m.group(2), m.group(3))) if m else None


# ---------------------------------------------------------------- 文章页
def fetch_article(url):
    html = get(url)
    m = re.search(r'<title>(.*?)(?:\s*-\s*中国旅游新闻网)?\s*</title>', html, re.S)
    title = clean(m.group(1)) if m else ''
    dm = re.search(r'name="[Dd]escription"\s+content="([^"]+)"', html)
    lead = clean(dm.group(1)) if dm else ''
    txt = re.sub(r'<script.*?</script>', ' ', html, flags=re.S)
    tm = re.search(r'20\d{2}-\d{2}-\d{2} \d{2}:\d{2}', re.sub(r'<[^>]+>', ' ', txt))
    crtime = tm.group(0) if tm else ''
    # 正文：article-info 容器内的 class="content"。
    # 注意 class 属性在 <div 开标签之后，必须先 rfind 回找开标签位置，
    # 再从开标签做配平提取（2026-09-29 实测：直接 find('<div') 会跳进内层
    # 空 div，全文只剩 3 个字符）。
    idx = html.find('article-info')
    body = ''
    if idx >= 0:
        ci = html.find('class="content"', idx)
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
    if CT_EXCLUDE_TITLE.search(title):
        return True, ['notice-title']
    blob = ' '.join([title, art.get('lead', ''), art.get('body', '')[:1500]])
    hit = [p for p in CONF['exclude']['patterns'] if p in blob]
    return (len(hit) > 0), hit[:5]


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=datetime.date.today().strftime('%Y-%m-%d'))
    ap.add_argument('--days', type=int, default=1,
                    help='放宽天数窗口，默认 1 = 仅运行当天（与周更「只用当天素材」规则一致）')
    args = ap.parse_args()

    raw_dir = os.path.join(ROOT, 'raw_ct')
    cand_dir = os.path.join(ROOT, 'candidates_ct')
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(cand_dir, exist_ok=True)

    # 按正文 URL 自带日期过滤；默认仅当天
    ok = set()
    base = datetime.date.fromisoformat(args.date)
    for k in range(args.days):
        ok.add((base - datetime.timedelta(days=k)).strftime('%Y-%m-%d'))

    log('== 抓取中国旅游报 %s（窗口 %d 天）==' % (args.date, args.days))
    links = collect_links()
    log('共获取链接 %d 条，按 URL 日期过滤 %s' % (len(links), sorted(ok)))

    all_arts, excluded, candidates = [], [], []
    for i, (url, channel) in enumerate(sorted(links.items()), 1):
        d = url_date(url)
        if d and d not in ok:
            continue  # 太旧，丢弃（不进 raw，避免反复重选旧文）
        try:
            title, crtime, lead, body = fetch_article(url)
        except Exception as e:          # noqa: BLE001
            log('  [跳过] %s  %s' % (url[-25:], e))
            continue
        if not title:
            continue
        art = {'title': title, 'url': url, 'page': '中国旅游报·' + channel,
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
        for theme, kw in CT_THEME_KW.items():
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
    json.dump({'date': args.date, 'source': '中国旅游报(文化和旅游部主管)',
               'articles': all_arts},
              open(os.path.join(raw_dir, args.date + '.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump({
        'date': args.date,
        'source': '中国旅游报·中国旅游新闻网（文化和旅游部主管）',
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
    log('\n输出: raw_ct/%s.json  candidates_ct/%s.json' % (args.date, args.date))


if __name__ == '__main__':
    main()
