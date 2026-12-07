# -*- coding: utf-8 -*-
"""跑道分析：把已推文章标题按四大跑道分类统计，输出 stats 到 analysis_track.txt"""
import json, re

data = json.load(open('data/pushed_articles.json', encoding='utf-8'))
items = data['items']

# 跑道关键词（按优先级，标题命中即归类）
TRACKS = [
    ("知识大学（健康科普/辟谣）", [
        '血压', '痛风', '血糖', '流感', '感冒', '诺如', '病毒', '致癌', '抗癌', '降',
        '健康', '炎症', '脑出血', '更年期', '抗衰', '骨髓', '体检', '疫苗', '刷牙', '牙膏',
        '泡脚', '睡前', '胀气', '隔夜', '剩菜', '冰箱', '冷链', '伤血管', '牙缝', '狂犬',
        '被狗咬', '眼药水', '近视', '立冬', '秋分', '霜降', '发烧', '38.5', '洗澡', '睡眠',
        '断碳', '减', '粗粮', '土豆是主食', '医疗器械', ' CT ', '流言', '相克', '剂量',
    ]),
    ("食物真相（食材挑选/安全）", [
        '能不能吃', '能吃吗', '怎么挑', '挑', '一张图分清', '买', '选', '土榨油', '掺',
        '真假', '充绒', '价格', '元一斤', '9块9', '20块', '1斤', '开心果', '硫磺', '保质',
        '开', '别急着买', '别只会', '发灰', '浮沫', '凝固剂', '假沸', '黑斑', '烂姜',
        '白开水', '洗菜', '淘米水', '冷鲜肉', '化软', '糖色', '烤肉为啥', '柠檬水', '散开',
    ]),
    ("游玩攻略（文旅/免票/季节）", [
        '万人', '万人次', '免票', '免门票', '景区', '古镇', '古村', '赏秋', '耍雪', '雪季',
        '银杏', '桂花', '晒秋', '夜游', '赏', '怎么玩', '怎么逛', '怎么走', '线路', '行程',
        '地铁', '攻略', '淡季', '专列', '旅游', '民宿', '露营', '骑行赛', '开板', '博物馆',
        '联票', '一票通', '票根', '公园', '市集', '节', '遛娃', '自驾',
    ]),
    ("城市美食文化（地方风物/产业）", [
        '吃出', '过早', '早餐', '一碗', '一锅', '一口', '老字号', '小吃', '面', '鸭', '鸡',
        '羊肉', '茶', '酒', '油', '腌', '腊', '酿', '酱', '豆腐', '豆花', '鱼', '椒', '麻',
        '手艺', '工序', '生意', '亿', '产业园', '出圈', '风味', '餐桌', '美食', '灶', '糕',
    ]),
]

def classify(title):
    for name, kws in TRACKS:
        for kw in kws:
            if kw in title:
                return name
    return "其他/综合"

from collections import Counter, defaultdict
c = Counter()
by_track = defaultdict(list)
for it in items:
    t = classify(it['title'])
    c[t] += 1
    by_track[t].append(it['title'])

total = len(items)
lines = [f"总计 {total} 篇（截至 2026-12-04）", ""]
for name, _ in TRACKS + [("其他/综合", [])]:
    n = c.get(name, 0)
    lines.append(f"{name}: {n} 篇 ({n*100//total}%)")
lines.append("")
for name, _ in TRACKS:
    lines.append(f"=== {name}（样例 12 条）===")
    for t in by_track.get(name, [])[:12]:
        lines.append("  " + t)
    lines.append("")

open('analysis_track.txt', 'w', encoding='utf-8').write('\n'.join(lines))
print('done')
