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

# 2026-12-05 用户要求「篇幅收短一点，但不能短到没广告插入空间」：
# 微信文中广告硬条件——正文 ≥600 字 1 个、≥1000 字 2 个；广告卡片前后各 ≥300 字、
# 两个广告位间距 ≥500 字（见 docs/流水线硬规则.md §8.8）。
# 故硬下限设 1100（本闸门口径含 tips/ending/tags，折算纯正文约 ≥1000），
# 软上限 1400 只提醒不阻断；严格的「前后 300 / 间距 500 / 2 个插入点」
# 由 scripts/check_ad_space.py 单独校验。
RULES = {"min_paragraphs": 12, "max_paragraph_len": 120, "min_chars": 1100,
         "target_chars_max": 1400, "max_images": 3, "min_sections": 4, "min_slots": 1}

# 三大板块均匀分布（用户 2026-10-21 起长期规则，细则见 config.json → account.theme_balance）
THEME_GROUPS = {"美食": ("美食探店", "美食教程"),
                "游玩攻略": ("游玩攻略",),
                "知识大学": ("知识大学",)}
BALANCE_MIN_PER_GROUP = 2   # 每族至少 2 篇
BALANCE_MAX_SHARE = 0.65    # 任一族不超过总篇数的 65%
# 2026-11-07 用户明确要求：知识大学发太多，向美食探店/美食教程/游玩攻略倾斜。
# 本轮配额 9/9/9/3 → 合并后「美食」18/30 = 60%，旧上限 0.5 会误杀，放宽到 0.65。
# 周更 3+3 的场景仍是 4/4/4（33%），不受影响。


def group_of(theme):
    for g, members in THEME_GROUPS.items():
        if theme in members:
            return g
    return None


def check_theme_balance(date, daily2=False):
    """两份稿（文章 + 贴图）合计的三大板块分布。不足/扎堆都算 FAIL。

    2026-11-11 新增 daily2 模式：用户把每日任务合并成「一天 2 篇、不推贴图」，
    此时不再把 -stickers 搭档算进来，也不要求三大板块各 ≥2（2 篇做不到），
    改为：至少覆盖 2 个板块 + 知识大学最多 1 篇（保持板块倾斜）+ 单族占比 ≤65%。
    """
    counts, total = {}, 0
    for suffix in (('',) if daily2 else ('', '-stickers')):
        p = os.path.join(ROOT, 'drafts', date + suffix + '.json')
        if not os.path.exists(p):
            continue
        try:
            data = json.load(open(p, encoding='utf-8'))
        except Exception:
            continue
        for a in data.get('articles', []):
            g = group_of(a.get('theme', ''))
            counts[g] = counts.get(g, 0) + 1
            total += 1
    if total == 0:
        return {'total': 0, 'counts': {}, 'pass': True, 'checks': [('无稿件，跳过', True)]}

    checks = []
    if daily2:
        covered = [g for g in THEME_GROUPS if counts.get(g, 0)]
        checks.append(('覆盖板块 %d 个 ≥ 2（两篇不要撞同一族）' % len(covered), len(covered) >= 2))
        n_know = counts.get('知识大学', 0)
        checks.append(('知识大学 %d 篇 ≤ 1（板块倾斜）' % n_know, n_know <= 1))
        for g, n in counts.items():
            if g is None:
                continue
            checks.append(('%s 占比 %.0f%% ≤ %.0f%%' % (g, 100.0 * n / total, 100 * BALANCE_MAX_SHARE),
                           n <= total * BALANCE_MAX_SHARE))
    else:
        # 小批次（total<=5，如用户明确要的 2 篇文章+2 篇贴图=4 篇）按 1/1/1 判定：
        # 每族 ≥2 的数学下限在 4 篇批次里做不到（2+2+2=6），强行卡会误杀。
        # 标准 6 篇批次（3 文章+3 贴图）仍按每族 ≥2 执行，规则不放宽。
        # 上限 65% 保持不变；小批次靠「覆盖三族 + 占比≤65%」防扎堆。
        min_per = 1 if total <= 5 else BALANCE_MIN_PER_GROUP
        for g in THEME_GROUPS:
            n = counts.get(g, 0)
            checks.append(('%s %d 篇 ≥ %d' % (g, n, min_per),
                           n >= min_per))
        for g, n in counts.items():
            if g is None:
                continue
            checks.append(('%s 占比 %.0f%% ≤ %.0f%%' % (g, 100.0 * n / total, 100 * BALANCE_MAX_SHARE),
                           n <= total * BALANCE_MAX_SHARE))
    unknown = counts.get(None, 0)
    if unknown:
        checks.append(('未归类主题 %d 篇（theme 必须落在三族内）' % unknown, False))
    return {'total': total, 'counts': {k: v for k, v in counts.items() if k},
            'pass': all(ok for _, ok in checks), 'checks': checks}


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
        soft = []
        if chars > RULES['target_chars_max']:
            soft.append('字数 %d 超出目标区间 1100–%d，建议精简（仅提醒，不阻断）'
                        % (chars, RULES['target_chars_max']))
        if max(lens or [0]) > 90:
            soft.append('最长段 %d 字，手机端超过 3 行，建议拆段让广告有缝隙（仅提醒，不阻断）'
                        % max(lens or [0]))
        out.append({'idx': i, 'title': title, 'theme': a.get('theme', ''),
                    'chars': chars, 'paragraphs': len(paras), 'images': len(images),
                    'sections': len(secs), 'slots': slots,
                    'checks': rows, 'soft': soft, 'pass': all(ok for _, ok in rows)})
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
    ap.add_argument('--daily2', action='store_true',
                    help='每日 2 篇模式：配平按「覆盖≥2 族 + 知识大学≤1」判定，忽略 -stickers 搭档')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    drafts_path = args.drafts or os.path.join(ROOT, 'drafts', args.date + '.json')
    if not os.path.exists(drafts_path):
        print('找不到稿件：%s' % drafts_path)
        sys.exit(1)

    results = check_drafts(drafts_path, load_slots(args.date))
    rendered, payloads = check_rendered(args.date, results)
    balance = check_theme_balance(args.date, daily2=args.daily2)

    if args.json:
        print(json.dumps({'date': args.date, 'rules': RULES, 'articles': results,
                          'rendered': rendered, 'payloads': payloads,
                          'theme_balance': balance},
                         ensure_ascii=False, indent=2))
    else:
        print('== 文章模式质量闸门 %s（段≥%d、单段≤%d 字、字数 %d–%d[软上限]、图≤%d、小节≥%d、插入点≥%d）'
              % (args.date, RULES['min_paragraphs'], RULES['max_paragraph_len'],
                 RULES['min_chars'], RULES['target_chars_max'], RULES['max_images'],
                 RULES['min_sections'], RULES['min_slots']))
        for r in results:
            print('%s %s [%s]' % ('PASS' if r['pass'] else 'FAIL', r['title'][:22], r['theme']))
            for label, ok in r['checks']:
                print('    %s %s' % ('OK ' if ok else 'NG ', label))
            for s in r.get('soft', []):
                print('    ~~ %s' % s)
        for r in rendered:
            print('%s 渲染 %s：正文 %d 字 / %d 图' % ('OK ' if r['pass'] else 'NG ', r['file'][:30],
                                                    r['chars'], r['imgs']))
        for p in payloads:
            print('%s payload %s：article_type=%s（图文消息才能被微信自动插广告）'
                  % ('OK ' if p['pass'] else 'NG ', p['file'], p['article_type']))
        print('\n== 三大板块分布 %s（两份稿合计 %d 篇：%s）'
              % ('PASS' if balance['pass'] else 'FAIL', balance['total'], balance['counts']))
        for label, ok in balance['checks']:
            print('    %s %s' % ('OK ' if ok else 'NG ', label))

    bad = ([r for r in results if not r['pass']]
           + [r for r in rendered if not r['pass']]
           + [p for p in payloads if not p['pass']])
    if not balance['pass']:
        bad.append({'title': '三大板块分布不均', 'pass': False})
    if bad:
        print('\n共 %d 项不达标：文章模式必须是「文字为主的图文消息」，'
              '图片拼接/图片消息插不进广告，先回炉再推送。' % len(bad))
        sys.exit(1)
    print('\n全部 PASS：%d 篇均为图文并茂的图文消息，微信自动插广告有机会生效。' % len(results))


if __name__ == '__main__':
    main()
