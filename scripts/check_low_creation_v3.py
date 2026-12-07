# -*- coding: utf-8 -*-
"""
低创风险审核 v3（2026-12-05 用户要求加固）

依据：
  A. 微信《微信公众号和服务号推荐运营规范》§5.3 误导标题 / §6 营销推广 /
     §7 低创作度内容（7.1 同质化 7.2 搬运洗稿 7.3 信息量不足 7.4 低价值AIGC）/
     §8 过时信息 / §9 虚假人设
  B. 《微信公众平台运营规范》3.27 非真人自动化创作（2026-04 新增）
  C. GitHub 开源方法借鉴：
     - xiangshi/xiangsi：中文分词 + 余弦/SimHash/MinHash/Jaccard 多算法相似度
     - lieflat-less-ai-tone：9 条人/AI 特征，三层检测（脚本→语义→人审），最小改动+信息守恒
     - AIGC Detector Toolkit：句长变异系数 CV(突发性)、段落对称性、11 种深度 AI 痕迹
     - AiSniff：JSON 规则库，每条规则命名+引用来源+给出平实改写建议，前后命中数对比
     - dsh-style-detector：明确声明「是文本机械性风险检测器，不是 AI 鉴定器」

定位声明：本脚本只做「机械性风险信号」扫描，分数/通过不等于平台判定。
真正的防线仍是 low_creation_review.py 的人工语义复审（本脚本把六问扩为九问）。

用法：
  python scripts/check_low_creation_v3.py --drafts drafts/<日期>.json --report
  python scripts/check_low_creation_v3.py --drafts drafts/<日期>.json --check
"""
import argparse
import json
import math
import os
import re
import sys
from itertools import combinations

# ---------------------------------------------------------------- 规则表
# 每条规则：id / 名称 / 依据 / 阈值 / 级别(block|warn) / 建议
RULES = [
    {"id": "R1", "name": "句长突发性不足（句式过匀）", "basis": "AIGC Detector Toolkit 句长变异系数 CV；AI 文本句长高度均匀",
     "threshold": "CV < 0.35", "level": "warn", "advice": "拆长句/并短句制造节奏波动，目标 CV≈0.45；保护数字与事实原值"},
    {"id": "R2", "name": "段落对称性过高（段落齐整）", "basis": "同上：段落对称性 / 知网 5 种语言模式「信息密度均匀性」",
     "threshold": "段长 CV < 0.40", "level": "warn", "advice": "让段落长短不齐：该一句说完的别硬扩成三句"},
    {"id": "R3", "name": "成对转折/对举密度过高", "basis": "lieflat-less-ai-tone 9 特征：「不是 A 而是 B」对举；AIGC Toolkit「成对转折收束」",
     "threshold": "全篇 ≥3 处", "level": "warn", "advice": "把对举句改成直陈，减少「不是…而是…」式收束"},
    {"id": "R4", "name": "模糊归因 / 无源归属", "basis": "§7.4 低价值AIGC、§7.3 无可验证来源；AIGC Toolkit「模糊归因」",
     "threshold": "≥1 处", "level": "block", "advice": "写明「据 XX 发布」；查不到出处的整句删掉"},
    {"id": "R5", "name": "三板斧嵌套编号过密", "basis": "AIGC Toolkit「三板斧强迫症」「嵌套编号」",
     "threshold": "≥6 处", "level": "warn", "advice": "把「第一/第二/第三」清单改成叙事或问答，不必每节都编号"},
    {"id": "R6", "name": "破折号密度过高", "basis": "AIGC Toolkit「破折号过度使用」；lieflat 三层脚本层标点统计",
     "threshold": "≥4 处", "level": "warn", "advice": "换成逗号或句号，每段最多 1 个"},
    {"id": "R7", "name": "标题数字堆砌 / 空泛疑问", "basis": "§7.1 同质化、§5.3.4 关键信息缺失标题；skill §3.2",
     "threshold": "数字组 ≥4 或空泛疑问句", "level": "block", "advice": "改成场景/第一人称/反常识句式，每个数字须可核验"},
    {"id": "R8", "name": "过时信息 / 失效口径", "basis": "§8 过时信息（时效失效型/价值衰减型/误导型）",
     "threshold": "节前事件稿未标注「以届时官方公告为准」", "level": "warn", "advice": "涉及未来日期、票价、放假安排、快递停运必须写明公告为准"},
    {"id": "R9", "name": "营销导购化", "basis": "§6 营销推广：仅以促销/折扣/促进销售为目的的内容",
     "threshold": "出现「下单/购买链接/优惠价/立即抢」等导购语 ≥2 处", "level": "warn", "advice": "消费避坑稿只讲核算与留证，不引导购买"},
    {"id": "R10", "name": "批次结构签名雷同", "basis": "§7.1「结构、框架、核心观点完全一致」——后台判定低创的直接表述",
     "threshold": "同批 ≥60% 稿件章节标题序列 Jaccard > 0.55", "level": "block", "advice": "换结构：时间线/双清单/问答/场景叙事/产业纵深，别都用「引子+4节+划重点+最后」"},
    {"id": "R11", "name": "批次开头 3 句雷同", "basis": "§7.1；lieflat「开头模式」；实操复盘「近 6 篇开篇结尾模式对比」",
     "threshold": "任意两篇开头 3 句 Jaccard > 0.45 的对数 ≥ 总对数 1/3", "level": "block", "advice": "换开头视角：现场/对话/一个具体数字/反常识，不用「XX 部门发布…」统一开场"},
    {"id": "R12", "name": "发布形态固定双章骨架", "basis": "§7.1「结构、框架完全一致，或多要素高度重合」；后台判定低创直接表述「题目和文章结构高度相似」；build_yanxu_payload.py 硬编码追加双章",
     "threshold": "同批 ≥50% 稿件有 tips+ending 且无 ending_style（将被生成「划重点+最后」）", "level": "block", "advice": "给每篇写 ending_style（both/scene/qa/checklist），同批至少 3 种；或去掉 tips/ending 让结尾收在末节"},
    {"id": "R13", "name": "小节标题句式全批统一", "basis": "§7.1；skill §3.3 小节标题格式不得全批统一",
     "threshold": "同一句式（如「先X：Y」/「第X类：Y」）占 ≥70%", "level": "block", "advice": "每批至少 2 篇换时间线/问答/场景叙事标题"},
    {"id": "R14", "name": "与已推库标题/正文相似度过高", "basis": "§7.1「对同一主题/素材反复加工翻炒」；xiangsi 相似度算法",
     "threshold": "标题 2-gram Jaccard > 0.65（排除本批自身记录）", "level": "block", "advice": "换选题或换角度，禁止历史池换标题重推"},
    {"id": "R15", "name": "图文失配", "basis": "§7.3「图文失配或看图说话」，图片与小节内容须一一对应；图片上下需留空行便于广告插入",
     "threshold": "非首图无 after 落点或落点越界（第 0 张主图/封面允许无 after）", "level": "block", "advice": "文中图每图标注 after=小节序号，图片内容对应该节"},
    {"id": "R16", "name": "虚构亲历 / 虚假人设", "basis": "§9 虚假人设、§3 不实信息、§7.3 引用疑似不存在的案例",
     "threshold": "出现「我实地/我昨天/亲测 X 天」等无来源亲历表述", "level": "block", "advice": "删掉，改用 §3.1.1 四型合规增量；不编故事"},
    {"id": "R17", "name": "推流类型缺失 / 单类过半", "basis": "微信官方《推荐功能与内容创作指引》「四真」；选题 skill §二·六 五类推流友好选题",
     "threshold": "单篇缺 traffic_type，或同批单类 ≥50%", "level": "warn",
     "advice": "每篇标注 traffic_type（solution/savings/search/season/firsthand）；单类不过半，避免整批同质化"},
    {"id": "R18", "name": "标题前 15 字无可搜索核心词", "basis": "微信搜一搜长尾流量（第三方复盘：文章搜索点击同比 +340%，官方未公布权重，仅作方向）",
     "threshold": "标题前 15 字无「怎么/如何/多少钱/哪/几点/什么/清单/避坑/实测」等意图词且非明确主题", "level": "warn",
     "advice": "标题前半句埋一个真实搜索词（怎么挑/多少钱/怎么做），长尾流量更稳；不要为凑词牺牲标题诚实（§5.3）"},
]

# ---------------------------------------------------------------- 工具
DUIJU = [r'不是.{1,25}?而是', r'并非.{1,25}?而是', r'并不.{1,25}?而是',
         r'与其.{1,25}?不如', r'不只是.{1,25}?(?:更是|还)', r'不在于.{1,25}?而在于',
         r'不是.{1,25}?而是', r'不光.{1,25}?更']
VAGUE = ['研究表明', '专家认为', '数据显示', '有数据显示', '据统计', '相关研究',
         '业界认为', '众所周知', '不难发现', '由此可见', '有专家指出', '调查显示']
GUIDE = ['下单购买', '立即抢', '点击购买', '优惠价', '领券', '购买链接', '赶紧入手', '马上抢']
FIRST_PERSON = ['我实地', '我昨天', '我上周', '亲测', '我照着做', '我去过', '我买到', '本人实测']
NUM_RE = re.compile(r'\d+(?:\.\d+)?%?')


def paras_of(a):
    out = []
    lead = a.get('lead') or []
    if isinstance(lead, str):
        lead = [lead]
    out += [str(x) for x in lead if str(x).strip()]
    for s in a.get('sections', []):
        ps = s.get('p') or []
        if isinstance(ps, str):
            ps = [ps]
        out += [str(x) for x in ps if str(x).strip()]
    return out


def sections_of(a):
    return [str(s.get('h') or s.get('title') or '') for s in a.get('sections', [])]


def sentences(text):
    parts = re.split(r'[。！？!?；;]+', text)
    return [p.strip() for p in parts if len(p.strip()) >= 4]


def cv(vals):
    if len(vals) < 2:
        return 0.0
    m = sum(vals) / len(vals)
    if m <= 0:
        return 0.0
    var = sum((v - m) ** 2 for v in vals) / len(vals)
    return math.sqrt(var) / m


def ngrams(s, n=3):
    s = re.sub(r'\s+', '', s)
    return set(s[i:i + n] for i in range(max(0, len(s) - n + 1)))


def jac(a, b, n=3):
    A, B = ngrams(a, n), ngrams(b, n)
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)


def norm_title(t):
    return re.sub(r'[\s，,。.!！？?：:、""\'\'《》\-—]', '', str(t))


def load_pushed(root):
    paths = [
        os.path.join(root, 'data', 'pushed_articles.json'),
        os.path.join(root, '..', '..', 'data', 'pushed_articles.json'),
    ]
    titles = []
    for p in paths:
        if os.path.exists(p):
            try:
                d = json.load(open(p, encoding='utf-8'))
                for it in d.get('items', []):
                    t = it.get('wx_title') or it.get('title')
                    if t:
                        titles.append(str(t))
            except Exception:
                pass
            break
    return titles


# ---------------------------------------------------------------- 单篇扫描
def scan_article(a, idx):
    paras = paras_of(a)
    text = ''.join(paras)
    sents = sentences(text)
    slens = [len(s) for s in sents]
    plens = [len(p) for p in paras]
    heads = sections_of(a)
    title = str(a.get('wx_title') or a.get('title') or '')

    hits = {}

    # R1 句长突发性
    sentence_cv = cv(slens)
    hits['R1'] = {'value': round(sentence_cv, 3), 'flag': sentence_cv < 0.35,
                  'detail': '句数 %d / 平均句长 %.1f / CV %.3f' % (len(slens), (sum(slens) / len(slens) if slens else 0), sentence_cv)}

    # R2 段落对称性
    para_cv = cv(plens)
    hits['R2'] = {'value': round(para_cv, 3), 'flag': para_cv < 0.40,
                  'detail': '段数 %d / 平均段长 %.1f / 最长 %d / CV %.3f' % (len(plens), (sum(plens) / len(plens) if plens else 0), max(plens or [0]), para_cv)}

    # R3 对举密度
    dj = 0
    for pat in DUIJU:
        dj += len(re.findall(pat, text))
    hits['R3'] = {'value': dj, 'flag': dj >= 3, 'detail': '成对转折/对举 %d 处' % dj}

    # R4 模糊归因
    vg = [w for w in VAGUE if w in text]
    hits['R4'] = {'value': len(vg), 'flag': bool(vg), 'detail': ('命中：' + '、'.join(vg)) if vg else '无'}

    # R5 三板斧编号
    tp = len(re.findall(r'第[一二三四五六七八1-8][类招步点条个种]|三[大类招步]|首先|其次|再者', text))
    hits['R5'] = {'value': tp, 'flag': tp >= 6, 'detail': '编号/顺序词 %d 处' % tp}

    # R6 破折号
    dash = text.count('——') + text.count('—')
    hits['R6'] = {'value': dash, 'flag': dash >= 4, 'detail': '破折号 %d 处' % dash}

    # R7 标题
    ng = len(NUM_RE.findall(title))
    empty_q = bool(re.search(r'[？?]$', title)) and len(title) <= 14
    hits['R7'] = {'value': ng, 'flag': ng >= 4 or empty_q,
                  'detail': '数字组 %d / 空泛疑问 %s' % (ng, '是' if empty_q else '否')}

    # R8 过时信息（节前事件稿必须留公告口径）
    future_words = ['2027', '元旦', '春节', '春运', '腊八', '圣诞', '预售期', '放假安排', '停运']
    is_future = any(w in title + text[:200] for w in future_words)
    has_disclaimer = any(w in text for w in ['以官方', '届时公告', '以…公告为准', '为准', '届时公布', '以铁路部门', '以当次公告'])
    hits['R8'] = {'value': int(is_future and not has_disclaimer), 'flag': bool(is_future and not has_disclaimer),
                  'detail': '节前事件稿 %s / 公告口径 %s' % ('是' if is_future else '否', '有' if has_disclaimer else '无')}

    # R9 营销导购
    gd = [w for w in GUIDE if w in text]
    hits['R9'] = {'value': len(gd), 'flag': len(gd) >= 2, 'detail': ('命中：' + '、'.join(gd)) if gd else '无'}

    # R15 图文落点（第 0 张为主图/封面，允许无 after，属既定约定）
    imgs = a.get('images') or []
    nsec = len(heads)
    bad_img = []
    for k, im in enumerate(imgs):
        af = im.get('after')
        if k == 0 and af is None:
            continue
        if not (isinstance(af, int) and 1 <= af <= nsec):
            bad_img.append(im)
    hits['R15'] = {'value': len(bad_img), 'flag': bool(bad_img) or not imgs,
                   'detail': '图 %d 张（首图主图无落点属正常）/ 落点异常 %d / 小节 %d' % (len(imgs), len(bad_img), nsec)}

    # R16 虚构亲历
    fp = [w for w in FIRST_PERSON if w in text]
    hits['R16'] = {'value': len(fp), 'flag': bool(fp), 'detail': ('命中：' + '、'.join(fp)) if fp else '无'}

    # R18 标题前 15 字可搜索核心词（只提示，不阻断；官方未公布权重）
    head15 = title[:15]
    search_words = ['怎么', '如何', '多少钱', '哪', '几点', '什么', '清单', '避坑',
                    '实测', '对照', '分档', '省', '别', '先', '还是', '能不能', '要不要']
    has_search = any(w in head15 for w in search_words)
    hits['R18'] = {'value': int(not has_search), 'flag': not has_search,
                   'detail': '标题前15字「%s」/ 意图词 %s' % (head15, '有' if has_search else '无')}

    return {
        'idx': idx, 'title': title, 'theme': a.get('theme', ''),
        'traffic_type': a.get('traffic_type', ''),
        'chars': len(text), 'paras': len(paras), 'heads': heads,
        'head_signature': '||'.join(heads),
        'open3': ''.join(paras[:3])[:120],
        'full_text': text,
        'has_tips': bool(a.get('tips')),
        'has_ending': bool(a.get('ending')),
        'ending_style': a.get('ending_style') or '',
        'hits': hits,
    }


# ---------------------------------------------------------------- 批次扫描
def scan_batch(scans, pushed_titles):
    n = len(scans)
    pairs = list(combinations(range(n), 2))
    out = {}

    # R10 结构签名
    sim_pairs = [(i, j, round(jac(scans[i]['head_signature'], scans[j]['head_signature']), 3))
                 for i, j in pairs]
    hi = [p for p in sim_pairs if p[2] > 0.55]
    out['R10'] = {'value': len(hi), 'flag': n >= 3 and len(hi) / max(1, len(pairs)) >= 0.60,
                  'detail': '章节签名 Jaccard>0.55 的篇对 %d/%d；最高 %.3f' % (
                      len(hi), len(pairs), max([p[2] for p in sim_pairs], default=0)),
                  'top': sorted(sim_pairs, key=lambda x: -x[2])[:5]}

    # R11 开头 3 句
    op = [(i, j, round(jac(scans[i]['open3'], scans[j]['open3']), 3)) for i, j in pairs]
    hi2 = [p for p in op if p[2] > 0.45]
    out['R11'] = {'value': len(hi2), 'flag': n >= 3 and len(hi2) / max(1, len(pairs)) >= 1 / 3,
                  'detail': '开头3句 Jaccard>0.45 的篇对 %d/%d；最高 %.3f' % (
                      len(hi2), len(pairs), max([p[2] for p in op], default=0)),
                  'top': sorted(op, key=lambda x: -x[2])[:5]}

    # R12 发布形态固定双章：drafts 有 tips+ending 且未指定 ending_style 时，
    # build_yanxu_payload.py 会硬编码追加「划重点」+「最后」，导致全批 6 章骨架完全一致。
    fixed = [s['idx'] for s in scans
             if s['has_tips'] and s['has_ending'] and not s['ending_style']]
    out['R12'] = {'value': len(fixed), 'flag': n >= 3 and len(fixed) / n >= 0.50,
                  'detail': '将被硬编码生成「划重点+最后」双固定章 %d/%d 篇；命中篇 %s' % (len(fixed), n, fixed)}

    # R13 小节标题句式
    def style(h):
        if re.match(r'^先', h):
            return '先X式'
        if re.match(r'^第[一二三四五六1-6]', h):
            return '第X式'
        if '：' in h or ':' in h:
            return '名词：卖点'
        if re.search(r'[？?]$', h):
            return '疑问式'
        if re.match(r'^\d', h):
            return '数字式'
        return '其他'
    styles = [style(h) for s in scans for h in s['heads'] if h not in ('划重点', '最后')]
    from collections import Counter
    cnt = Counter(styles)
    top_style, top_n = (cnt.most_common(1)[0] if cnt else ('', 0))
    out['R13'] = {'value': round(top_n / max(1, len(styles)), 3),
                  'flag': len(styles) > 0 and top_n / len(styles) >= 0.70,
                  'detail': '小节标题共 %d 个，最多句式「%s」%d 个（%.0f%%）；分布 %s' % (
                      len(styles), top_style, top_n, 100 * top_n / max(1, len(styles)), dict(cnt))}

    # R14 与已推库相似度（排除本批自身刚收口的记录，否则必然自比命中）
    batch_titles = {norm_title(s['title']) for s in scans}
    worst = []
    for s in scans:
        t = norm_title(s['title'])
        best, bt = 0.0, ''
        for pt in pushed_titles:
            if norm_title(pt) in batch_titles:
                continue
            v = jac(t, norm_title(pt), n=2)
            if v > best:
                best, bt = v, pt
        if best > 0.65:
            worst.append((s['idx'], s['title'], round(best, 3), bt))
    out['R14'] = {'value': len(worst), 'flag': bool(worst),
                  'detail': '与已推库标题 2-gram Jaccard>0.65 的 %d 篇' % len(worst), 'items': worst[:5]}

    # 标题句式分布
    def tstyle(t):
        if len(NUM_RE.findall(t)) >= 1:
            return '数字式'
        if re.search(r'[？?]$', t):
            return '疑问式'
        if re.match(r'^(请|别|先|记住|带|拆|算|对表)', t):
            return '动作式'
        return '场景/其他'
    tcnt = Counter(tstyle(s['title']) for s in scans)
    out['title_styles'] = dict(tcnt)

    # R17 推流类型缺失 / 单类过半（只提示）
    valid_types = {'solution', 'savings', 'search', 'season', 'firsthand'}
    missing = [s['idx'] for s in scans if s.get('traffic_type') not in valid_types]
    tc = Counter(s.get('traffic_type', '') for s in scans)
    top_type, top_n = (tc.most_common(1)[0] if tc else ('', 0))
    over_half = n >= 2 and top_n / n >= 0.50
    out['R17'] = {'value': len(missing), 'flag': bool(missing) or over_half,
                  'detail': '缺 traffic_type %d/%d 篇 %s / 类型分布 %s / 最多「%s」%d（%.0f%%）' % (
                      len(missing), n, missing, dict(tc), top_type, top_n, 100 * top_n / max(1, n))}
    out['traffic_types'] = dict(tc)
    out['pushed_count'] = len(pushed_titles)
    return out


# ---------------------------------------------------------------- 主
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--drafts', required=True)
    ap.add_argument('--root', default=os.getcwd())
    ap.add_argument('--report', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--out', default='')
    args = ap.parse_args()

    d = json.load(open(args.drafts, encoding='utf-8'))
    arts = d.get('articles', d) if isinstance(d, dict) else d
    if isinstance(arts, dict):
        arts = arts.get('articles', [])
    scans = [scan_article(a, i + 1) for i, a in enumerate(arts)]
    pushed = load_pushed(args.root)
    batch = scan_batch(scans, pushed)

    rule_map = {r['id']: r for r in RULES}
    blocks, warns = [], []
    print('=' * 72)
    print('低创风险审核 v3 | 稿件 %d 篇 | 已推库 %d 条' % (len(scans), len(pushed)))
    print('定位声明：机械性风险信号，≠ 平台判定；语义判断仍以 low_creation_review 九问为准')
    print('=' * 72)
    for s in scans:
        print('\n【%d】%s  [%s]' % (s['idx'], s['title'], s['theme']))
        print('  字数 %d / 段 %d / 小节 %d' % (s['chars'], s['paras'], len(s['heads'])))
        print('  章节：' + ' → '.join(s['heads']))
        for rid, h in s['hits'].items():
            r = rule_map[rid]
            if h['flag']:
                line = '  %s %s [%s] %s | %s' % ('✗' if r['level'] == 'block' else '⚠',
                                                 rid, r['name'], h['detail'], r['advice'])
                print(line)
                (blocks if r['level'] == 'block' else warns).append(line)
        print('  节奏：' + s['hits']['R1']['detail'] + ' | ' + s['hits']['R2']['detail'])
    print('\n' + '=' * 72)
    print('批次级')
    for rid in ['R10', 'R11', 'R12', 'R13', 'R14', 'R17']:
        h = batch[rid]
        r = rule_map[rid]
        mark = '✗' if h['flag'] else '·'
        print('  %s %s [%s] %s' % (mark, rid, r['name'], h['detail']))
        if h['flag']:
            blocks.append('%s %s %s' % (rid, r['name'], h['detail']))
    print('  标题句式分布：%s' % batch['title_styles'])
    print('=' * 72)
    print('汇总：阻断 %d 项 / 复核 %d 项' % (len(blocks), len(warns)))
    for b in blocks:
        print('  BLOCK', b)
    for w in warns[:20]:
        print('  WARN ', w)

    if args.out:
        os.makedirs(os.path.dirname(args.out) or '.', exist_ok=True)
        json.dump({'rules': RULES,
                   'articles': [{k: v for k, v in s.items() if k != 'full_text'} for s in scans],
                   'batch': batch, 'blocks': blocks, 'warns': warns},
                  open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
        print('\n报告已写入', args.out)

    if args.check and blocks:
        print('\n结论：FAIL（存在阻断项，不许推送）')
        sys.exit(1)
    if args.check:
        print('\n结论：PASS（无阻断项；⚠ 项仍需人工语义复审确认）')
    return 0 if not blocks else (1 if args.check else 0)


if __name__ == '__main__':
    sys.exit(main())
