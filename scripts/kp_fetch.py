# -*- coding: utf-8 -*-
"""
科普中国（中国科协官方）每日选题抓取 + 主题匹配

数据源：www.kepuchina.cn，中国科协主办的国家级科普平台。
列表页为服务端渲染（/list/listinfo?at_id=频道ID），
文章页正文在 class="wang-editor-content" 容器内，同样服务端渲染。

用法:
  python kp_fetch.py                      # 抓最近两天
  python kp_fetch.py --date 2026-09-23

输出:
  raw_kp/<date>.json         文章全文
  candidates_kp/<date>.json  主题匹配候选（已剔除时政/行政类）
"""
import argparse
import datetime
import html as htmllib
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

BASE = 'https://www.kepuchina.cn'
PIYAO = 'https://piyao.kepuchina.cn'   # 科学辟谣（科普中国旗下，用户 2026-09-23 要求接入）
PIYAO_PAGES = 3                        # 列表页翻页数（每页 10 条）
PIYAO_BONUS = 10                       # 辟谣稿选题偏话题性强，来源加权
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

# 频道列表页 ID（与「吃喝玩乐GOO」栏目相关的科普频道）
CHANNELS = {
    'AT202111191005438501': '健康',
    'AT202111161110190394': '生活百科',
    'AT202101291128194650': '应急科普',
    'AT201604301608271001': '推荐头条',
}

# 主题关键词（科普中国内容以科学普及为主，对「知识大学」「美食教程」加权）
KP_THEME_KW = {
    '知识大学': {
        '睡眠': 6, '疫苗': 8, '体检': 6, '血压': 6, '血糖': 6, '近视': 8,
        '牙齿': 8, '口腔': 8, '过敏': 6, '感冒': 6, '流感': 6, '发烧': 6,
        '维生素': 8, '钙': 5, '营养': 6, '肥胖': 6, '减重': 6, '久坐': 6,
        '心理': 5, '焦虑': 6, '情绪': 5, '记忆力': 6, '衰老': 6, '喝水': 6,
        '运动': 5, '穴位': 6, '中医': 4, '养生': 6, '用药': 6, '阿尔茨海默': 6,
        '细菌': 6, '病毒': 5, '防晒': 6, '脱发': 6, '颈椎': 6, '失眠': 6,
        # 生活辟谣常见题面（科学辟谣版块）
        '洗发水': 7, '掉发': 6, '洗澡': 6, '护肤': 6, '保湿': 6, '吹空调': 6,
        '隔夜': 6, '解冻': 6, '加热': 4, '微波炉': 6, '净水器': 6, '水杯': 6,
        '保健品': 7, '补钙': 6, '补铁': 6, '熬夜': 6, '免疫力': 6, '贫血': 6,
    },
    '美食教程': {
        '食物': 6, '食材': 6, '营养': 5, '蛋白': 6, '冰箱': 6, '保鲜': 6,
        '剩菜': 8, '隔夜': 8, '添加剂': 7, '农残': 7, '农药': 6, '细菌': 4,
        '烹饪': 6, '炒菜': 6, '烧烤': 6, '油烟': 6, '泡面': 6, '咖啡': 6,
        '奶茶': 6, '早餐': 6, '晚餐': 6, '零食': 6, '油': 4, '盐': 5,
        '糖': 4, '玉米': 5, '大米': 5, '水果': 5, '蔬菜': 5, '猪油': 6,
        '月饼': 6, '喝水': 5, '保质期': 7, '发霉': 7,
        # 辟谣常见食品安全/饮食题面
        '牛奶': 6, '豆浆': 6, '鸡蛋': 5, '猪肝': 6, '啤酒': 5, '酒精': 6,
        '蛋糕': 6, '色素': 7, '维生素': 5, '补铁': 6, '全脂': 6, '味精': 7,
        '甲醛': 7, '甲醛泡': 7, '海鲜': 5, '螃蟹': 5,
    },
    '游玩攻略': {
        '露营': 6, '徒步': 6, '登山': 6, '出游': 6, '景区': 5, '自驾': 5,
        '闪电': 6, '雷雨': 6, '中暑': 6, '失温': 7, '野外': 5, '猛兽': 6,
        '蛇': 6, '蜂': 5, '溺水': 7, '高温': 5, '暴雨': 5,
    },
}

# 科普中国特有的行政/活动类标题（不适合改成生活科普）
KP_EXCLUDE_TITLE = re.compile(
    r'通知|公告|征集|大赛|竞赛|大会|论坛|获奖|名单|公示|聘任|揭牌|签约|'
    r'开幕|闭幕|研讨会|座谈会|活动启动|入选|表彰|年会|博览会')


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
    s = htmllib.unescape(s)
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


def balanced_div(html, op):
    """op 是容器 div 开标签的起始位置；从该处开始做 <div>/</div> 配平。"""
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
                return html[op + html.find('>', op) + 1:mc]
    return html[op:op + 60000]


# ---------------------------------------------------------------- 文章链接
def collect_links():
    """抓各频道列表页，返回 {url: (ar_id, channel)}"""
    links = {}
    for at_id, name in CHANNELS.items():
        try:
            html = get(BASE + '/list/listinfo?at_id=' + at_id)
        except Exception as e:          # noqa: BLE001
            log('  [提示] 频道 %s 列表获取失败: %s' % (name, e))
            continue
        n0 = len(links)
        for path in re.findall(r'href="(/article/articleinfo\?[^"]+ar_id=\d+)"', html):
            url = BASE + path
            m = re.search(r'ar_id=(\d+)', path)
            if m:
                links.setdefault(url, (m.group(1), name, None))
        log('  频道[%s] 新增 %d 条' % (name, len(links) - n0))
        time.sleep(0.8)
    return links


def collect_piyao_links(pages=PIYAO_PAGES):
    """科学辟谣列表页（/rumor/rumorlist?type=0&page=N），返回 {url: (id, '科学辟谣', date)}"""
    links = {}
    for p in range(1, pages + 1):
        try:
            html = get(PIYAO + '/rumor/rumorlist?type=0&page=%d' % p)
        except Exception as e:          # noqa: BLE001
            log('  [提示] 科学辟谣第 %d 页获取失败: %s' % (p, e))
            continue
        n0 = len(links)
        for blk in html.split('<div class="rumor-list_item pull-left">')[1:]:
            mu = re.search(r'rumordetail\?id=([A-Za-z0-9]+)', blk)
            md = re.search(r'rumor-list_item-date[^>]*>\s*([\d-]{8,10})', blk)
            mt = re.search(r'rumor-list_item-title[^>]*>\s*(.*?)\s*</div>', blk, re.S)
            if not (mu and md and mt):
                continue
            links.setdefault(PIYAO + '/rumor/rumordetail?id=' + mu.group(1),
                             (clean(mt.group(1)), '科学辟谣', md.group(1)))
        log('  科学辟谣第 %d 页 新增 %d 条' % (p, len(links) - n0))
        time.sleep(0.6)
    return links


# ---------------------------------------------------------------- 文章页
def fetch_article(url):
    html = get(url)
    # 标题
    m = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S)
    title = re.sub(r'<[^>]+>|\s+', '', m.group(1)) if m else ''
    if not title:
        m = re.search(r'<title>(.*?)[-\u2014]*\s*·?\s*科普中国网</title>', html, re.S)
        title = clean(m.group(1)) if m else ''
    # 发布时间（取页面首个日期串）
    txt = re.sub(r'<script.*?</script>', ' ', html, flags=re.S)
    tm = re.search(r'20\d{2}-\d{2}-\d{2}', re.sub(r'<[^>]+>', ' ', txt))
    crtime = tm.group(0) if tm else ''
    # 正文（wang-editor-content 容器是 <article> 标签，直接取到 </article>）
    mdiv = re.search(r'<article[^>]*class="[^"]*wang-editor-content[^"]*"[^>]*>(.*?)</article>',
                     html, re.S)
    body = clean(mdiv.group(1)) if mdiv else ''
    lead = ''
    return title.strip(), crtime, lead, clean(body)


def balanced_div(html, op):
    """op 为容器 div 开标签起始位置；做 <div>/</div> 配平后返回内部 HTML。"""
    if op < 0:
        return ''
    gt = html.find('>', op)
    if gt < 0:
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
                return html[gt + 1:mc]
    return html[gt + 1:gt + 60000]


def fetch_piyao_article(url, fallback_title='', fallback_date=''):
    """辟谣详情页：正文在 <div class="rumor-content"> 内，标题用列表页的更完整。"""
    html = get(url)
    mdiv = re.search(r'<div[^>]*class="[^"]*rumor-content[^"]*"', html)
    body = clean(balanced_div(html, mdiv.start())) if mdiv else ''
    # 时间：优先列表页日期，其次详情页首个日期串
    crtime = fallback_date
    if not crtime:
        tm = re.search(r'20\d{2}-\d{2}-\d{2}', html)
        crtime = tm.group(0) if tm else ''
    return (fallback_title or '').strip(), crtime, '', body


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
    if KP_EXCLUDE_TITLE.search(title):
        return True, ['policy-title']
    blob = ' '.join([title, art.get('lead', ''), art.get('body', '')[:1500]])
    hit = [p for p in CONF['exclude']['patterns'] if p in blob]
    return (len(hit) > 0), hit[:5]


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=datetime.date.today().strftime('%Y-%m-%d'))
    args = ap.parse_args()

    raw_dir = os.path.join(ROOT, 'raw_kp')
    cand_dir = os.path.join(ROOT, 'candidates_kp')
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(cand_dir, exist_ok=True)

    dates_ok = {args.date.replace('-', ''),
                (datetime.date.today() - datetime.timedelta(days=1)).strftime('%Y%m%d'),
                (datetime.date.today() - datetime.timedelta(days=2)).strftime('%Y%m%d')}

    log('== 抓取科普中国（中国科协官方）%s ==' % args.date)
    links = collect_links()
    plinks = collect_piyao_links()
    for u, v in plinks.items():
        links.setdefault(u, v)
    log('共获取链接 %d 条（含科学辟谣 %d 条）' % (len(links), len(plinks)))

    all_arts, excluded, candidates = [], [], []
    for i, (url, (_ar, channel, _pdate)) in enumerate(sorted(links.items()), 1):
        try:
            if channel == '科学辟谣':
                title, crtime, lead, body = fetch_piyao_article(url, _ar, _pdate or '')
            else:
                title, crtime, lead, body = fetch_article(url)
        except Exception as e:          # noqa: BLE001
            log('  [跳过] %s  %s' % (url[-20:], e))
            continue
        if not title or not crtime:
            continue
        if crtime.replace('-', '') not in dates_ok:
            continue
        art = {'title': title, 'url': url, 'page': '科普中国·' + channel,
               'lead': lead[:300], 'body': body,
               'chars': len(body), 'crtime': crtime}
        all_arts.append(art)

        bad, why = is_excluded(art)
        if bad or art['chars'] < 300:
            excluded.append({'title': title, 'why': why or ['too-short']})
            continue
        scores = {}
        best_theme, best_score = None, 0
        for theme, kw in KP_THEME_KW.items():
            s, hits = score_article(art, kw)
            scores[theme] = {'score': s, 'hits': hits}
            if s > best_score:
                best_theme, best_score = theme, s
        if channel == '科学辟谣':
            best_score += PIYAO_BONUS      # 辟谣稿话题性强，来源加权
            best_theme = best_theme or '知识大学'
            if best_theme not in scores:
                scores[best_theme] = {'score': 0, 'hits': []}
        art['scores'] = scores
        art['best_theme'] = best_theme
        art['best_score'] = best_score
        if best_score > 0:
            candidates.append(art)
        if i % 20 == 0:
            log('  ...已抓 %d/%d' % (i, len(links)))
        time.sleep(0.35)

    candidates.sort(key=lambda x: -x['best_score'])
    json.dump({'date': args.date, 'source': '科普中国(中国科协官方)',
               'articles': all_arts},
              open(os.path.join(raw_dir, args.date + '.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump({
        'date': args.date,
        'source': '科普中国（中国科协主办，国家级科普平台）',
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

    log('\n== 主题匹配结果（剔除行政/过短类 %d 篇）==' % len(excluded))
    for a in candidates[:20]:
        if a['best_score'] <= 0:
            continue
        log('  [%2d分/%s] %s  <%s %s>' % (a['best_score'], a['best_theme'],
                                          a['title'][:38], a['page'], a['crtime']))
    log('\n输出: raw_kp/%s.json  candidates_kp/%s.json' % (args.date, args.date))


if __name__ == '__main__':
    main()
