#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_creation_originality.py — 公众号「低创作度内容」发布前机械自检。

规则本体：~/.workbuddy/skills/wechat-low-creation-guard/SKILL.md
用法：
  python check_creation_originality.py --drafts drafts/2026-12-03.json
  python check_creation_originality.py --drafts drafts/a.json,drafts/b.json --root <项目根>

✗ = 阻断推送（退出码 1）；⚠ = 人工复核；✓ = 通过。
"""
import argparse
import json
import os
import re
import sys
from collections import Counter

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# 第一手信息块标记（正文出现任一即视为含私人信息增量）
FIRST_HAND = [
    r"作者按.{0,12}日现场核对", r"现场核对", r"实地.{0,6}(核|看|问|拍)",
    r"照着做了.{0,6}天", r"实测", r"我.{0,8}(试|买|吃|走|坐|逛)过",
    r"同一份.{0,10}(元|块).{0,6}(差|比)", r"人均.{0,4}(元|块)",
    r"地铁.{0,6}站.{0,8}(出口|直达)", r"周[一二三四五六日].{0,4}(去|到|排)",
]
# 转述来源标记
SOURCE_MARK = [r"据.{0,12}(发布|数据|统计|报告|通报)", r"来源[^。；\n]{0,12}",
               r"官方.{0,6}(数据|公布)", r"媒体报道", r"XX 发布"]
# 空泛疑问标题（无任何信息量）
VAGUE_TITLE = [r"^你是不是.{0,12}[?？]$", r"^你知道.{0,12}[?？]$",
               r"^真的吗[?？]?$", r"^为什么[?？]?$", r"^怎么办[?？]?$"]
# 模板化开头
TPL_OPEN = ["多数人", "很多人", "不少人都", "说到", "众所周知", "我们都", "大家"]


def norm(t):
    t = re.sub(r"[\s,，。！!？?；;：:、\"'（）()《》\[\]【】]", "", str(t or ""))
    return t.lower()


def num_groups(text):
    """连续数字算一组（含小数/百分号），返回组数。"""
    return len(re.findall(r"\d+(?:\.\d+)?%?", str(text or "")))


def paras_of(art):
    out = []
    for s in art.get("sections", []) or []:
        for p in (s.get("p") or []):
            out.append(p)
    return out


def load_pushed(root):
    """返回已推标题归一化集合 + 按日期的推送计数。"""
    titles, by_day = set(), Counter()
    p = os.path.join(root, "data", "pushed_articles.json")
    if not os.path.exists(p):
        return titles, by_day
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception:
        return titles, by_day
    for it in d.get("items", []):
        t = it.get("title") or ""
        titles.add(norm(t))
        day = str(it.get("at") or "")[:10]
        if day:
            by_day[day] += 1
    return titles, by_day


def first3(texts):
    """取开头 3 句，按标点切。"""
    s = "".join(texts)[:160]
    parts = re.split(r"[。！？!?；;\n]", s)
    return [p for p in parts if len(p) >= 4][:3]


def section_style(art):
    """小节标题风格签名：全为『名词：卖点』返回 colon，否则 mixed。"""
    hs = [s.get("h", "") for s in (art.get("sections", []) or []) if s.get("h")]
    if len(hs) < 3:
        return "short"
    return "colon" if all(re.search(r"[:：]", h) for h in hs) else "mixed"


def check_art(art, idx, pushed_titles):
    """返回 (blockers, warnings)。"""
    bad, warn = [], []
    title = art.get("wx_title") or art.get("title") or ""
    text = "".join(paras_of(art))
    label = f"#{idx}《{title[:24]}》"

    # 标题数字组数：仅作人工复核信号，不直接阻断
    # （「1斤开心果94.5元，5斤猪肉才抵得上」这类比价标题有 3 组数字但信息量很高）
    ng = num_groups(title)
    if ng >= 4:
        bad.append(f"{label} 标题含 {ng} 组数字（≥4 属数字堆砌），请降到 ≤3 组")
    elif ng == 3:
        warn.append(f"{label} 标题含 3 组数字，检查是否属数字堆砌（保留比价/实测类）")
    # 空泛疑问标题
    if any(re.search(p, title) for p in VAGUE_TITLE):
        bad.append(f"{label} 空泛疑问标题，无任何信息增量")
    # 正文长度
    if len(text) < 1000:
        bad.append(f"{label} 正文仅 {len(text)} 字（<1000），信息量不足风险")
    # 重复推送
    if norm(title) in pushed_titles:
        bad.append(f"{label} 标题命中已推库，禁止重复推送")
    # 第一手信息块
    if not any(re.search(p, text) for p in FIRST_HAND):
        warn.append(f"{label} 未检测到第一手信息块（实地/实测/比价），建议补入")
    # 数字来源标注
    if num_groups(text) >= 5 and not any(re.search(p, text) for p in SOURCE_MARK):
        warn.append(f"{label} 正文含 {num_groups(text)} 组数字但无来源标注，建议注明出处")
    return bad, warn, {"style": section_style(art), "open": first3(paras_of(art))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--drafts", required=True, help="稿件 JSON 路径，多个用逗号分隔")
    ap.add_argument("--root", default=os.getcwd(), help="项目根目录（读 data/pushed_articles.json）")
    ap.add_argument("--date", default="", help="发布日期 YYYY-MM-DD，用于发布节奏检查")
    args = ap.parse_args()

    pushed_titles, by_day = load_pushed(args.root)
    all_bad, all_warn, metas = [], [], []

    for path in [p.strip() for p in args.drafts.split(",") if p.strip()]:
        if not os.path.exists(path):
            all_bad.append(f"文件不存在：{path}")
            continue
        try:
            d = json.load(open(path, encoding="utf-8"))
        except Exception as e:
            all_bad.append(f"JSON 解析失败：{path} {e}")
            continue
        arts = d.get("articles", []) if isinstance(d, dict) else d
        for i, art in enumerate(arts, 1):
            bad, warn, meta = check_art(art, i, pushed_titles)
            all_bad += bad
            all_warn += warn
            metas.append(meta)

    # 批次级：开头雷同
    opens = [tuple(m["open"]) for m in metas if m["open"]]
    if len(opens) >= 2:
        for (a, b), n in Counter(
            (opens[i], opens[j]) for i in range(len(opens)) for j in range(i + 1, len(opens))
        ).items():
            if a == b:
                all_bad.append("⚠ 批次级：两篇开头 3 句完全一致，触发同质化判定")
    # 批次级：小节格式全一致
    styles = [m["style"] for m in metas]
    if len(styles) >= 4 and len(set(styles)) == 1 and styles[0] == "colon":
        all_bad.append(f"批次级：全部 {len(styles)} 篇小节标题均为『名词：卖点』单一模板，触发同质化判定")
    # 发布节奏
    if args.date:
        n = by_day.get(args.date, 0)
        if n >= 1:
            all_bad.append(f"发布节奏：{args.date} 已推 {n} 篇，同日再推触发『短期高频发布相似内容』")
        y, m, dd = (int(x) for x in args.date.split("-"))
        import datetime
        d0 = datetime.date(y, m, dd)
        recent = sum(by_day.get(str(d0 - datetime.timedelta(days=i)), 0) for i in range(1, 3))
        if recent >= 3:
            all_bad.append(f"发布节奏：前 3 天已推 {recent} 篇，连续高频触发同质化判定")

    print("=" * 60)
    print(f"低创作度自检 | 稿件 {len(metas)} 篇 | 阻断 {len(all_bad)} | 复核 {len(all_warn)}")
    print("=" * 60)
    for x in all_bad:
        print("✗", x)
    for x in all_warn:
        print("⚠", x)
    if not all_bad and not all_warn:
        print("✓ 全部通过：未发现低创作度高风险信号")
    print("=" * 60)
    return 1 if all_bad else 0


if __name__ == "__main__":
    sys.exit(main())
