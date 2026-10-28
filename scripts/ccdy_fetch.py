# -*- coding: utf-8 -*-
"""
中国文化报数字报（文旅中国）选题抓取 + 主题匹配（用户 2026-10-28 要求接入）

数据源：npaper.ccmapp.cn/zh-CN/（中国文化报数字报，文化和旅游部主管的
中国文化报社官方数字报；「文旅中国」客户端同属中国文化报社）。
一次请求 ?date=YYYY-MM-DD 即返回当天**全部版面**文章的标题+全文，
内嵌在页面 window.__NUXT__ 变量里（C[n]={id,title,content,...}），
无需逐篇抓正文。时政集中在第1版要闻，靠 exclude 词表 + 版面弱匹配剔除。

用法:
  python ccdy_fetch.py                      # 抓运行当天
  python ccdy_fetch.py --date 2026-10-27    # 指定日期（数字报按期出版）

输出:
  raw_ccdy/<date>.json         文章全文
  candidates_ccdy/<date>.json  主题匹配候选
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
EPAPER_URL = 'https://npaper.ccmapp.cn/zh-CN/?date=%s'
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

# 主题关键词
CCDY_THEME_KW = {
    '游玩攻略': {
        '景区': 7, '古镇': 8, '古村': 8, '民宿': 8, '自驾': 7, '露营': 8,
        '徒步': 7, '旅游线路': 8, '打卡': 6, '夜游': 7, '夜市': 7,
        '度假区': 6, '乐园': 6, '研学': 6, '亲子': 7, '免票': 8, '半价': 7,
        '门票': 6, '乡村游': 8, '周边游': 8, '旅游专列': 8, '航线': 5,
        '游客': 5, '旅游': 5, '出游': 6, '假日': 5,
    },
    '知识大学': {
        '文物': 8, '非遗': 8, '考古': 8, '博物馆': 7, '世界遗产': 8,
        '历史': 5, '古建筑': 7, '石窟': 7, '遗址': 7, '民俗': 6, '节气': 6,
        '文化遗产': 8, '传统村落': 8, '文博': 8, '美术馆': 6, '藏书': 6,
        '技艺': 7, '传承': 5,
    },
    '美食探店': {
        '美食': 8, '小吃': 8, '老字号': 8, '夜市': 7, '特产': 7, '美食街': 8,
        '早茶': 7, '火锅': 6, '烧烤': 6, '面食': 6, '非遗美食': 9, '菜市场': 7,
        '餐饮': 6, '餐厅': 7, '吃住行游购娱': 9, '舌尖': 8,
    },
    '美食教程': {
        '食材': 6, '时令': 7, '尝鲜': 7, '开渔': 7, '丰收': 6, '采摘': 8,
        '果': 5, '茶': 5, '蟹': 6, '鱼': 5,
    },
}

# 时政/行政类（文化报第1版要闻几乎全是时政，靠标题硬滤）
CCDY_EXCLUDE_TITLE = re.compile(
    r'习近平|党中央|中央领导|国务院|中央纪委|巡视|全会|审议|'
    r'致电|贺电|会见|会谈|主持召开|发表重要讲话|签署|'
    r'^关于|的通知$|公告$|公示$|拟推荐|名单公示|招标|中标|采购|'
    r'座谈会|研讨会|工作会议|动员|部署|宣言|倡议书|'
    r'指数报告|白皮书|排行榜发布|大赛$|征集$|报名启动')


def log(msg):
    sys.stdout.write(str(msg) + '\n')
    sys.stdout.flush()


def get(url, tries=3, timeout=30):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': UA,
                'Accept-Language': 'zh-CN,zh;q=0.9',
                'Referer': 'https://npaper.ccmapp.cn/',
            })
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                return r.read().decode('utf-8', 'ignore')
        except Exception as e:          # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise last


def js_str(raw):
    """把 NUXT 里的 JS 字符串字面量（含 \\uXXXX 转义）还原成 python 字符串"""
    try:
        return json.loads('"%s"' % raw)
    except Exception:                    # noqa: BLE001
        return raw


def clean(s):
    s = re.sub(r'<video.*?</video>', ' ', s, flags=re.S | re.I)
    s = re.sub(r'<script.*?</script>', ' ', s, flags=re.S | re.I)
    s = re.sub(r'<style.*?</style>', ' ', s, flags=re.S | re.I)
    s = re.sub(r'<br\s*/?>', '\n', s, flags=re.I)
    s = re.sub(r'</(p|div|strong|h\d)>', '\n', s, flags=re.I)
    s = re.sub(r'<img[^>]*>', '\n[图]\n', s, flags=re.I)
    s = re.sub(r'<[^>]+>', '', s)
    s = (s.replace('&nbsp;', ' ').replace('&amp;', '&')
          .replace('&ldquo;', '“').replace('&rdquo;', '”')
          .replace('&mdash;', '—').replace('&hellip;', '…')
          .replace('&middot;', '·').replace('&lsquo;', '‘').replace('&rsquo;', '’'))
    s = re.sub(r'[ \t\u3000]+', ' ', s)
    s = re.sub(r'\n\s*\n+', '\n', s)
    return s.strip()


# ---------------------------------------------------------------- NUXT 解析
def parse_nuxt(html):
    """返回 (articles, layouts)；articles 含 title/content 字符串"""
    m = re.search(r'window\.__NUXT__=(.*?)</script>', html, re.S)
    if not m:
        raise RuntimeError('页面无 window.__NUXT__ 数据')
    s = m.group(1)

    # 版面名（"第N版：xxx"）
    layouts = list(dict.fromkeys(re.findall(r'(第\d+版[^"\\,;]{0,12})', s)))

    arts = []
    # 每个版面存成一个独立变量数组（C[]、K[]、N[]、T[]、_[]、aa[]……），
    # 每条形如 X[n]={polygon:[...],id:"..",title:"..",content:"<p>..</p>"}
    chunks = re.split(r'(?=\w+\[\d+\]=\{)', s)
    for ch in chunks:
        if not re.match(r'\w+\[\d+\]=\{', ch):
            continue
        tm = re.search(r'title:"((?:[^"\\]|\\.)*)"', ch)
        cm = re.search(r'content:"((?:[^"\\]|\\.)*)"', ch)
        if not tm:
            continue
        title = js_str(tm.group(1)).strip()
        content = js_str(cm.group(1)) if cm else ''
        im = re.search(r'id:"([0-9a-f]{8,32})"', ch)
        arts.append({
            'id': im.group(1) if im else '',
            'title': title,
            'content_html': content,
        })
    return arts, layouts


# ---------------------------------------------------------------- 匹配
def score_article(art, theme_kw):
    hits, score = [], 0
    fields = [(art.get('title', ''), 5), (art.get('body', '')[:3000], 1)]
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
    if CCDY_EXCLUDE_TITLE.search(title):
        return True, ['politics-or-notice']
    blob = ' '.join([title, art.get('body', '')[:1500]])
    hit = [p for p in CONF['exclude']['patterns'] if p in blob]
    return (len(hit) > 0), hit[:5]


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=datetime.date.today().strftime('%Y-%m-%d'))
    args = ap.parse_args()

    raw_dir = os.path.join(ROOT, 'raw_ccdy')
    cand_dir = os.path.join(ROOT, 'candidates_ccdy')
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(cand_dir, exist_ok=True)

    log('== 抓取中国文化报数字报 %s ==' % args.date)
    html = get(EPAPER_URL % args.date)
    arts, layouts = parse_nuxt(html)
    log('解析到文章 %d 篇，版面 %d 个: %s' % (len(arts), len(layouts),
                                              ' / '.join(layouts[:8])))
    dm = re.search(r'20\d{2}-\d{2}-\d{2}', html)
    paper_date = dm.group(0) if dm else args.date
    if paper_date != args.date:
        log('  [提示] 页面实际期号 %s（请求 %s），按实际期号入库' % (paper_date, args.date))

    all_arts, excluded, candidates = [], [], []
    for n, a in enumerate(arts):
        body = clean(a['content_html'])
        art = {'title': a['title'],
               'url': 'https://npaper.ccmapp.cn/zh-CN/?date=%s' % paper_date,
               'page': '中国文化报·数字报',
               'epaper_id': a['id'], 'layout': layouts,
               'lead': body[:200], 'body': body,
               'chars': len(body), 'crtime': paper_date,
               'pub_date': paper_date}
        all_arts.append(art)

        bad, why = is_excluded(art)
        if bad or art['chars'] < 300:
            excluded.append({'title': a['title'], 'why': why or ['too-short']})
            continue
        scores = {}
        best_theme, best_score = None, 0
        for theme, kw in CCDY_THEME_KW.items():
            s, hits = score_article(art, kw)
            scores[theme] = {'score': s, 'hits': hits}
            if s > best_score:
                best_theme, best_score = theme, s
        art['scores'] = scores
        art['best_theme'] = best_theme
        art['best_score'] = best_score
        if best_score > 0:
            candidates.append(art)

    candidates.sort(key=lambda x: -x['best_score'])
    json.dump({'date': paper_date, 'source': '中国文化报数字报(文化和旅游部主管)',
               'articles': all_arts},
              open(os.path.join(raw_dir, paper_date + '.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump({
        'date': paper_date,
        'source': '中国文化报数字报·文旅中国（文化和旅游部主管）',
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
    }, open(os.path.join(cand_dir, paper_date + '.json'), 'w',
            encoding='utf-8'), ensure_ascii=False, indent=1)

    log('\n== 主题匹配结果（剔除时政/通报/过短类 %d 篇）==' % len(excluded))
    for a in candidates[:20]:
        if a['best_score'] <= 0:
            continue
        log('  [%2d分/%s] %s  <%s>' % (a['best_score'], a['best_theme'],
                                       a['title'][:38], a['pub_date']))
    log('\n输出: raw_ccdy/%s.json  candidates_ccdy/%s.json' % (paper_date, paper_date))


if __name__ == '__main__':
    main()
