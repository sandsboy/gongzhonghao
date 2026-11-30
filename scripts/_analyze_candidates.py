import json, os, glob, re
from collections import Counter
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = []
def P(*a):
    out.append(' '.join(str(x) for x in a))

def key(t):
    return re.sub(r'[\s，,。!！?？:：、≠=]', '', (t or ''))

# 1) 已推标题：pushed_articles.json + 所有 _push_result*.json
pushed = set()
dp = os.path.join(ROOT, 'data', 'pushed_articles.json')
if os.path.exists(dp):
    try:
        d = json.load(open(dp, encoding='utf-8'))
        for it in d.get('items', []):
            pushed.add(key(it.get('title')))
    except Exception as e:
        P('ERR pushed_articles', e)
nres = 0
for f in glob.glob(os.path.join(ROOT, 'wechat_payload', '*', '_push_result*.json')):
    try:
        arr = json.load(open(f, encoding='utf-8'))
        for r in arr:
            t = r.get('title') or ''
            if t:
                pushed.add(key(t)); nres += 1
    except Exception:
        pass
P('已推标题(去重后):', len(pushed), '| push_result 条目:', nres)

# 2) 收集所有 url 直链 key
urlkeys = []
for fn in os.listdir(os.path.join(ROOT, 'wechat_payload')):
    if fn.startswith('urlmap_') and fn.endswith('.json'):
        try:
            d = json.load(open(os.path.join(ROOT, 'wechat_payload', fn), encoding='utf-8'))
            urlkeys.extend(d.keys())
        except Exception:
            pass
P('url-map 直链数:', len(urlkeys))

def hit_url(s):
    b = os.path.basename(s)
    return any(b in k for k in urlkeys)

# 3) 遍历所有 article 稿
BLACKLIST = ['炸鸡柳', '25块钱一份']
cands = []
n_total = n_pushed = n_noimg = n_nourl = n_lowq = 0
for p in sorted(glob.glob(os.path.join(ROOT, 'drafts', '2026-*.json'))):
    name = os.path.basename(p)
    if any(x in name for x in ['stickers', 'pending', '-articles', '_bak', 'demo']):
        continue
    try:
        d = json.load(open(p, encoding='utf-8'))
    except Exception:
        continue
    for a in d.get('articles', []):
        n_total += 1
        t = a.get('wx_title') or a.get('title', '')
        if key(t) in pushed or key(a.get('title', '')) in pushed:
            n_pushed += 1; continue
        if any(kw in (t + a.get('title', '')) for kw in BLACKLIST):
            n_lowq += 1; continue
        srcs = [im.get('src', '') for im in a.get('images', [])]
        if len(srcs) < 1:
            n_noimg += 1; continue
        if not all(os.path.exists(os.path.join(ROOT, s)) for s in srcs):
            n_noimg += 1; continue
        nhit = sum(1 for s in srcs if hit_url(s))
        paras = [x for sec in a.get('sections', []) for x in (sec.get('p') or sec.get('paras') or [])]
        lens = [len(re.sub(r'\s', '', x)) for x in paras]
        chunks = list(paras) + list(a.get('lead') or []) + list(a.get('tips') or []) + [a.get('ending') or ''] + list(a.get('related') or []) + [' '.join(a.get('tags') or [])]
        chars = len(re.sub(r'\s', '', ''.join(chunks)))
        secs = a.get('sections', [])
        if not (len(paras) >= 12 and (max(lens or [0]) <= 120) and chars >= 1200 and 1 <= len(srcs) <= 3 and len(secs) >= 4):
            n_lowq += 1; continue
        cands.append({'file': name, 'theme': a.get('theme', ''), 'title': t, 'full': a.get('title', ''), 'urlhit': nhit, 'imgs': len(srcs)})

P('DEBUG 总篇:%d 已推排除:%d 无图/缺文件:%d 低质:%d 候选:%d' % (n_total, n_pushed, n_noimg, n_lowq, len(cands)))
P('候选板块分布:', dict(Counter(c['theme'] for c in cands)))
P('候选直链命中分布:', dict(Counter(c['urlhit'] for c in cands)))
P('')
cands.sort(key=lambda c: c['file'], reverse=True)
for i, c in enumerate(cands, 1):
    P('%d | %s | %s | 直链%d/%d | %s' % (i, c['theme'], c['file'], c['urlhit'], c['imgs'], c['title']))

open(os.path.join(ROOT, '_candidate_analysis.txt'), 'w', encoding='utf-8').write('\n'.join(out))
print('done', len(cands))
