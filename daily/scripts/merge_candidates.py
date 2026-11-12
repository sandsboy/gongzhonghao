# -*- coding: utf-8 -*-
"""
多日 + 多来源候选合并（周更 8 天窗口用）

周更任务每 7 天才跑一次，素材窗口 = 运行当天 + 往前 7 天（共 8 天）。
本脚本把窗口内每天的五个来源候选文件合并成一个文件，去重后按 best_score 降序输出，
供选题时一次性读取，避免手工翻 8 天 × 5 源共 40 个文件。

用法:
  python merge_candidates.py --date 2026-10-05          # 默认 8 天窗口（当天+前7天）
  python merge_candidates.py --date 2026-10-05 --days 3

输出:
  candidates_merged/<date>.json   （含每天/每源的条目数与去重统计）
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# (候选目录, 来源标签)
SOURCES = [
    ('candidates', '人民日报'),
    ('candidates_jkb', '健康报网'),
    ('candidates_kp', '科普中国'),
    ('candidates_wx', '中国天气网'),
    ('candidates_ct', '中国旅游报'),
    ('candidates_cn', '中国新闻网'),
    ('candidates_ccdy', '中国文化报'),
]


def log(msg):
    sys.stdout.write(str(msg) + '\n')
    sys.stdout.flush()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True, help='运行日期 YYYY-MM-DD')
    ap.add_argument('--days', type=int, default=8,
                    help='窗口天数，含运行当天（默认 8 = 当天 + 前 7 天）')
    ap.add_argument('--min-score', type=int, default=None,
                    help='可选：低于该分数的候选不输出（默认不过滤，交给选题判断）')
    args = ap.parse_args()

    base = datetime.date.fromisoformat(args.date)
    window = []
    for k in range(args.days):
        window.append((base - datetime.timedelta(days=k)).strftime('%Y-%m-%d'))

    items, stats, seen = [], [], set()
    for d in window:
        day_n = 0
        for sub, label in SOURCES:
            path = os.path.join(ROOT, sub, d + '.json')
            if not os.path.exists(path):
                continue
            try:
                data = json.load(open(path, encoding='utf-8'))
            except Exception as e:      # noqa: BLE001
                log('  [跳过] %s/%s.json 解析失败: %s' % (sub, d, e))
                continue
            n = 0
            for c in data.get('candidates', []):
                key = (c.get('url') or '') or (c.get('title') or '')
                if not key or key in seen:
                    continue
                seen.add(key)
                item = dict(c)
                item['_source'] = label
                item['_fetch_date'] = d
                item.setdefault('pub_date', '')
                items.append(item)
                n += 1
                day_n += 1
            if n:
                stats.append({'date': d, 'source': label, 'count': n})
        log('  %s 合并 %d 条' % (d, day_n))

    items.sort(key=lambda x: -x.get('best_score', 0))
    if args.min_score is not None:
        items = [i for i in items if i.get('best_score', 0) >= args.min_score]

    out_dir = os.path.join(ROOT, 'candidates_merged')
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, args.date + '.json')
    json.dump({
        'run_date': args.date,
        'window_days': args.days,
        'window': window,
        'total': len(items),
        'by_date_source': stats,
        'candidates': items,
    }, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    log('\n== 合并完成：窗口 %s（%d 天）共 %d 条候选 ==' % (window[-1] + '~' + window[0],
                                                         args.days, len(items)))
    for i in items[:15]:
        log('  [%2d分/%s/%s] %s' % (i.get('best_score', 0), i.get('_source'),
                                    i.get('_fetch_date'), (i.get('title') or '')[:34]))
    log('\n输出: candidates_merged/%s.json' % args.date)


if __name__ == '__main__':
    main()
