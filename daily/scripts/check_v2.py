#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_v2.py — 规范 V2（2026-11-07）新增项的机械层自检，读 drafts JSON。

来源：docs/写作与交付规范-V2.md §2/§3/§5/§6/§7
补充 check_style.py（V1），两者都要跑。有 ✗ 退出码 1。

  python check_v2.py --drafts drafts/2026-11-07.json
"""
import argparse
import json
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# §2 标题禁词
TITLE_CLICHE = ["一文教你", "三个方法", "建议收藏", "干货", "震惊", "不看后悔", "速看",
                "必看", "万字长文", "深度解析", "全解析", "吐血整理", "收藏备用"]
ABSOLUTE = ["最好", "最强", "第一", "国家级", "100%", "百分之百", "一定要", "必须",
            "所有", "永远", "绝对", "唯一", "顶级", "极致"]

# §5 说教 / 破折号 / 外链
PREACH = ["你应该", "我们要", "大家必须", "你必须", "读者应该"]
BAN_TOKEN = ["[待核验]", "扫码", "二维码", "http://", "https://", "加我微信", "关注领取"]

# §2 可检索实体（标题里至少有一个具体名词）
ENTITY = re.compile(r"[一-龥]{2,8}(?:饼|面|汤|菜|肉|鱼|茶|酒|果|鸭|豆腐|油|柿|秋|山|城|村|街|寺|岛|江|湖|节|冬|雪)")


def text_of(a):
    parts = list(a.get("lead") or [])
    for s in a.get("sections") or []:
        parts.append(s.get("h", ""))
        parts += list(s.get("p") or [])
    parts += list(a.get("tips") or [])
    if a.get("ending"):
        parts.append(a["ending"])
    return "\n".join(p for p in parts if p)


def check(a, i):
    errs, warns = [], []
    title = a.get("title") or ""
    wx = a.get("wx_title") or title
    text = text_of(a)
    lead = list(a.get("lead") or [])

    # 1 标题禁词 / 绝对化
    for w in TITLE_CLICHE:
        if w in title or w in wx:
            errs.append(f"标题套路词：{w}")
    for w in ABSOLUTE:
        if w in title or w in wx:
            errs.append(f"标题绝对化词：{w}")
    if not ENTITY.search(title):
        warns.append("标题缺可检索实体词（地名/食材/节令）")
    if len(wx) > 30:
        errs.append(f"wx_title {len(wx)} 字 > 30")

    # 2 开头 3 屏：前 2 段要有数字 + 埋点
    head = " ".join(lead[:2])
    if not re.search(r"\d", head):
        warns.append("开头 2 段缺具体数字")
    if not re.search(r"全文约?\s*\d+\s*字|建议先收藏|收藏起来", " ".join(lead)):
        warns.append("文首缺价值承诺/埋点")

    # 3 禁说教 / 禁破折号密度 / 数据红线
    for w in PREACH:
        if w in text:
            errs.append(f"说教口吻：{w}")
    dash = text.count("——")
    if dash > 2:
        warns.append(f"破折号 {dash} 处（本号禁用，改句号）")
    for w in BAN_TOKEN:
        if w in text:
            errs.append(f"数据/平台红线残留：{w}")

    # 4 完读率：短段 + 金句
    paras = [p for s in (a.get("sections") or []) for p in (s.get("p") or [])]
    if paras:
        avg = sum(len(p) for p in paras) / len(paras)
        if avg > 85:
            warns.append(f"平均段长 {avg:.0f} 字偏长（影响完读率，建议 ≤75）")
    quips = [p for p in paras if 8 <= len(p) <= 30 and re.search(r"[，。！？]", p)]
    if len(quips) < 1:
        warns.append("缺可转发的短金句")

    # 5 转化：文末不塞私域，但要有系列/转发语
    tail = (a.get("ending") or "") + " " + " ".join(a.get("tips") or [])
    if not re.search(r"系列|上一篇|下一篇|转给|转给谁|分享给", tail):
        warns.append("文末缺系列目录/转发语")
    if re.search(r"回复\s*[【\[]|关注后|领取|加微信", tail):
        errs.append("文末私域/领取钩子（本号红线）")

    # 6 配图提示词（供批量生图，V2 新增字段）
    if len(a.get("image_prompts") or []) < 3:
        warns.append("缺 3 条 image_prompts（配图生成用）")
    return errs, warns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--drafts", required=True)
    args = ap.parse_args()
    te = tw = 0
    for path in [x.strip() for x in args.drafts.split(",") if x.strip()]:
        d = json.load(open(path, encoding="utf-8"))
        print("=" * 70)
        print("V2 自检：", path)
        for i, a in enumerate(d.get("articles") or [], 1):
            e, w = check(a, i)
            print(f"[{i:02d}] {a.get('title','')[:40]}")
            for x in e:
                print("   ✗", x)
            for x in w:
                print("   ⚠", x)
            te += len(e); tw += len(w)
    print("-" * 70)
    print(f"合计 ✗ {te} / ⚠ {tw} → {'阻断' if te else '通过'}")
    return 1 if te else 0


if __name__ == "__main__":
    sys.exit(main())
