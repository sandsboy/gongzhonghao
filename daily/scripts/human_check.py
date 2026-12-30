# -*- coding: utf-8 -*-
"""真人感表达/排版/合规自检（可复用于后续批次）。
用法: python human_check.py [目录]
"""
import json, os, re, sys, statistics

BASE = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "final_md_short")
CFG = "/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d96-2f2b71661001/repo/gongzhonghao/daily/config.json"
bp = json.load(open(CFG, encoding="utf-8"))["authority_sources"]["board_policy"]["知识大学"]
banned = bp["title_policy"]["banned_patterns"]

# 典型 AI 腔 / 模板套话（按去AI味与去外化.md 与本号既往批次归纳）
CLICHE = [
    "换句话说", "不是巧合", "三件事放一起看", "这组数别读反了", "写在最后",
    "综上所述", "值得一提的是", "需要注意的是", "可以说", "助力", "赋能",
    "底层逻辑", "认知闭环", "价值锚点", "仿佛", "令人动容", "无比重要",
    "一边是", "一边是", "不是…而是", "把这种", "由此可见", "不难发现",
    "看懂了", "建议收藏", "一文教你", "干货", "划重点", "赶紧",
]
REDLINES = {
    "收益承诺": ["保本", "稳赚", "保收益", "无风险", "年化", "收益率", "稳赢", "翻倍", "包赚"],
    "导流私域": ["加微信", "扫码", "二维码", "私聊", "加V", "微信号", "http", "www.", "点击链接", "长按识别"],
    "监管背书": ["证监会认证", "监管背书", "国家认证", "官方推荐", "政府担保"],
    "荐股导购": ["荐股", "买入", "卖出", "目标价", "果断入手", "闭眼买"],
    "焦虑煽动": ["再不买就", "错过后悔", "赶紧上车", "最后机会", "血亏", "暴涨"],
}

ok = True
sigs = []
lists = []
for i in (1, 2, 3):
    txt = open(os.path.join(SRC, f"{i}.md"), encoding="utf-8").read()
    title = txt.splitlines()[0].lstrip("# ").strip()
    body = "\n".join(txt.splitlines()[1:])
    paras = [p.strip() for p in body.split("\n\n") if p.strip()
             and not p.strip().startswith("## ") and not p.strip().startswith("- ")]
    lens = [len(p) for p in paras]
    cv = round(statistics.pstdev(lens) / statistics.mean(lens), 3)
    h2 = [l for l in txt.splitlines() if l.startswith("## ")]
    li = [l for l in txt.splitlines() if l.startswith("- ")]
    q = [l for l in txt.splitlines() if l.startswith("> ")]
    cl = [w for w in set(CLICHE) if w in txt]
    hits = [w for w in banned if w in title]
    # 开放授权摄影署名须按许可保留英文名，不计入英文残留
    eng = re.findall(r"[A-Za-z]{2,}", "\n".join(l for l in txt.splitlines() if "封面摄影" not in l))
    sig = (len(h2), bool(li), bool(q))
    sigs.append(sig)
    lists.append(len(li))
    print(f"第{i}篇《{title}》({len(title)}字)")
    print(f"  段数{len(paras)} 段长CV={cv} 最长段={max(lens)} 小标题{len(h2)} 清单{len(li)} 引用块{len(q)}")
    print(f"  模板套话: {cl or '无'} | 标题护栏: {hits or '通过'} | 英文残留: {eng or '无'}")
    print(f"  来源段: {'有' if '数据来源' in txt else '缺'} | 声明: {'有' if '本文为公开数据整理' in txt else '缺'}")
    if cv < 0.40 or hits or len(title) > 30 or cl or eng:
        ok = False
    for cat, words in REDLINES.items():
        h = [w for w in words if w in body]
        if h:
            print("  红线", cat, h); ok = False
    if len(h2) > 3 or len(q) > 1:
        print("  块密度偏高"); ok = False

print("\n=== 批次结构多样性 ===")
print("结构签名:", sigs, "| 重复:", len(set(sigs)) != len(sigs))
print("清单篇数:", sum(1 for n in lists if n), "| 清单条数:", [n for n in lists if n])
if len(set(sigs)) != len(sigs) or sum(1 for n in lists if n) > 1 or len(set(n for n in lists if n)) > 1:
    ok = False
print("总判定:", "通过" if ok else "需修改")
sys.exit(0 if ok else 1)
