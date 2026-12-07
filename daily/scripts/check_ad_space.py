# -*- coding: utf-8 -*-
"""
广告位空间校验（2026-12-05 新增，配合「篇幅收短但不能没广告空间」要求）

微信流量主文中广告的公开硬条件：
  · 正文 ≥600 字 → 可插 1 个文中广告；≥1000 字 → 可插 2 个
  · 广告卡片前后各 ≥300 字，两个广告位间距 ≥500 字
  · 单篇最多 2 个文中广告 + 1 个底部广告
  · 插入位置在**段落之间**（找一段字数够、前后有空行的段落），
    避开开头前 5 行与结尾最后几行；手机上单段不超过 3 行；
    图片上下留空行，否则广告紧贴图片像牛皮癣

重要修正（2026-12-05 实测）：微信是在「段落之间」而非「小节之后」插广告。
旧的 ad_slots.json 把第二个插点放在最后一节之后（后面 0 字），实际插不进广告。
本脚本因此**不依赖 ad_slots.json 的 after_section 固定落点**，改为把
lead + 各小节 p 展平成段落序列，按累计字数自动搜索两个合规插入段落：
  prefix[i] ≥ 300、prefix[j]-prefix[i] ≥ 500、total-prefix[j] ≥ 300
并避开开头前 2 段与结尾后 2 段。ad_slots.json 仅作为人工参考清单保留。

用法：
  python scripts/check_ad_space.py --drafts drafts/<日期>.json --date <日期>
"""
import argparse
import json
import os
import re
import sys

MIN_TOTAL = 1000      # 保 2 个文中广告位的纯正文下限
MIN_LEAD = 300        # 广告卡片前 300 字
MIN_TAIL = 300        # 广告卡片后 300 字
MIN_GAP = 500         # 两广告位间距


def clean(s):
    return re.sub(r'\s', '', str(s))


def paras_of(a):
    """展平为段落序列（纯正文口径：不含 tips / ending / tags / related）。"""
    out = []
    lead = a.get('lead') or []
    if isinstance(lead, str):
        lead = [lead]
    out += [str(p) for p in lead if str(p).strip()]
    for s in a.get('sections', []):
        ps = s.get('p') or s.get('paras') or []
        if isinstance(ps, str):
            ps = [ps]
        out += [str(p) for p in ps if str(p).strip()]
    return out


def find_slots(lens):
    """返回 (i, j, pre, gap, post) 或 None；i/j 为插入点所在的段落序号(1-based 之后)。"""
    n = len(lens)
    prefix = []
    cum = 0
    for L in lens:
        cum += L
        prefix.append(cum)
    total = cum
    best = None
    # 避开开头前 2 段与结尾后 2 段；i<j 且 j 之后至少还剩 2 段
    for i in range(2, n - 3):
        for j in range(i + 1, n - 1):
            pre = prefix[i - 1]
            gap = prefix[j - 1] - pre
            post = total - prefix[j - 1]
            if pre < MIN_LEAD or gap < MIN_GAP or post < MIN_TAIL:
                continue
            # 优先选插入点更靠中间、间距更宽松的一组
            score = min(pre - MIN_LEAD, gap - MIN_GAP, post - MIN_TAIL)
            if best is None or score > best[0]:
                best = (score, i, j, pre, gap, post)
    if best:
        return best[1], best[2], best[3], best[4], best[5]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--drafts', required=True)
    ap.add_argument('--date', required=True)
    args = ap.parse_args()

    d = json.load(open(args.drafts, encoding='utf-8'))
    arts = d.get('articles', []) if isinstance(d, dict) else d

    print('== 广告位空间校验 %s（纯正文≥%d / 前≥%d / 间距≥%d / 后≥%d，按段落自动落点）'
          % (args.date, MIN_TOTAL, MIN_LEAD, MIN_GAP, MIN_TAIL))
    bad = []
    for idx, a in enumerate(arts, 1):
        title = a.get('wx_title') or a.get('title') or ''
        paras = paras_of(a)
        lens = [len(clean(p)) for p in paras]
        total = sum(lens)
        slots = find_slots(lens)
        rows = [('纯正文 %d ≥ %d 字' % (total, MIN_TOTAL), total >= MIN_TOTAL)]
        if slots:
            i, j, pre, gap, post = slots
            rows += [
                ('第 %d 段后插广告1：前 %d ≥ %d 字' % (i, pre, MIN_LEAD), pre >= MIN_LEAD),
                ('第 %d 段后插广告2：间距 %d ≥ %d 字' % (j, gap, MIN_GAP), gap >= MIN_GAP),
                ('广告2后 %d ≥ %d 字' % (post, MIN_TAIL), post >= MIN_TAIL),
            ]
        else:
            rows.append(('找不到 2 个合规文中广告位（前300/间距500/后300）', False))

        hints = []
        imgs = a.get('images') or []
        if len(imgs) > 3:
            hints.append('图片 %d 张 >3，图多会挤占文字节点' % len(imgs))
        for k, im in enumerate(imgs):
            if k == 0:
                continue
            if not isinstance(im.get('after'), int):
                hints.append('第 %d 张文中图无 after 落点' % (k + 1))
        longest = max(lens or [0])
        if longest > 90:
            hints.append('最长段 %d 字，手机端超过 3 行，建议拆段' % longest)

        ok = all(o for _, o in rows)
        print('%s [%d] %s' % ('PASS' if ok else 'FAIL', idx, title[:24]))
        for label, o in rows:
            print('    %s %s' % ('OK ' if o else 'NG ', label))
        for h in hints:
            print('    ~~ %s' % h)
        print('    ~~ 排版层另需：图片上下留空行、广告避开开头前5行与结尾最后几行')
        if not ok:
            bad.append((idx, title, rows))

    print('== 结果：%d/%d 篇通过' % (len(arts) - len(bad), len(arts)))
    if bad:
        print('FAIL：广告位空间不足，不许推送（补足正文或调整段落分布后重跑）')
        for i, t, rows in bad:
            print('  [%d] %s → %s' % (i, t, '；'.join(l for l, o in rows if not o)))
        sys.exit(1)
    print('PASS：每篇都有 2 个文中广告位的文字空间，篇幅收短不影响变现。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
