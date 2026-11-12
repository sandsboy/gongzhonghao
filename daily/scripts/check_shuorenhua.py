#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
check_shuorenhua.py — 「说人话 v2.7」保真检查，本号 V2.2 接入。

两种模式：
  1) 单稿扫描   --drafts drafts/<D>.json
     按 shuorenhua 的「删除白名单」查残留套话、身份认证语、无源归属、
     夸饰口号；同时查完整重复句。只扫正文，不扫 tags/tips/image_prompts。
  2) 改稿保真   --before <旧稿.txt> --after <新稿.txt>
     比对改稿前后：数字、否定、条件、比较、程度/情态、来源归属、引文
     是否丢失。丢失即 FAIL（shuorenhua「保住什么」硬要求）。

输出 PASS / FAIL，退出码 0 / 1，供自动化质检链调用。
"""
import argparse
import io
import json
import os
import re
import sys

# ---------------------------------------------------------------- 词表

# shuorenhua「怎么改」允许删除的四类 + 本号七刀禁词。用精确短语，避免误杀
# 「闭环控制」这类有确切技术含义的词（见 editing-guide.md「同一个词，不同用途」）。
FILLER = [
    # 纯招呼 / 致谢（不承载指代、逻辑或语气）
    "大家好", "感谢大家", "感谢关注", "谢谢阅读", "感谢您的时间", "以上就是",
    # 只提示写法或行文顺序的预告
    "下面我来", "接下来我将", "让我来详细解释", "先说结论", "简而言之",
    "综上所述", "值得注意的是", "众所周知", "本文将", "本篇将", "归纳成一句",
    # 元叙事 / AI 黑话（本号 V1 七刀）
    "赋能", "抓手", "打法", "底层逻辑", "颗粒度", "组合拳", "形成闭环",
    "打通闭环", "闭环打法", "我的判断是", "这篇只谈", "值得一提的是",
]

# 无依据地断言读者身份 / 资历
IDENTITY = ["你已经是", "资深专家", "作为读者你一定", "你一定已经", "聪明的你"]

# 夸饰与口号：只在用户明确要求「写平实」时才允许降调；本号默认禁止
HYPERBOLE = [
    "完美融合", "极致的效率", "极致体验", "前所未有", "革命性创新",
    "令人惊叹", "无需妥协", "共创美好未来", "完美呈现", "颠覆认知",
]

# 无源归属：本号数据只取素材原文，禁止「研究表明」式裸归属
UNSOURCED = ["研究表明", "专家认为", "有调查显示", "数据显示", "相关研究显示",
             "据悉", "大家都知道", "据我了解", "业内普遍认为"]

# 保真 diff：这几类词改稿后不得凭空消失
NEG = ["不", "没", "无", "非", "未", "别", "并非", "不是因为", "尚未", "无法"]
COND = ["如果", "若", "除非", "只有", "在", "之前", "待", "需", "前提是", "条件下", "才能"]
COMPARE = ["比", "相比", "高于", "低于", "降到", "升至", "从", "到", "最", "更", "反而"]
MODAL = ["可能", "大概", "或许", "可以", "会", "已", "将", "要", "应该", "尚未"]


def norm(s):
    return re.sub(r"\s+", "", s or "")


def text_of(article):
    """只取正文：lead + 各节 p + ending。避开 tips/tags/图片提示词。"""
    parts = []
    parts += list(article.get("lead") or [])
    for s in article.get("sections") or []:
        parts += list(s.get("p") or [])
    e = article.get("ending")
    if isinstance(e, list):
        parts += e
    elif isinstance(e, str):
        parts.append(e)
    return "\n".join(str(x) for x in parts if x)


def sentences(text):
    return [x.strip() for x in re.split(r"[。！？\n]", text) if len(x.strip()) >= 8]


# ---------------------------------------------------------------- 单稿扫描

def scan_article(a, idx):
    errs, warns = [], []
    text = text_of(a)
    flat = norm(text)

    for w in FILLER:
        if w in flat:
            errs.append("残留套话/元叙事「%s」（应删，只删提示语不删其引出的内容）" % w)
    for w in IDENTITY:
        if w in flat:
            errs.append("无依据的读者身份认证「%s」" % w)
    for w in HYPERBOLE:
        if w in flat:
            errs.append("夸饰/口号「%s」：未获『写平实』授权，不得自行降调或删除判断" % w)
    for w in UNSOURCED:
        if w in flat:
            errs.append("无源归属「%s」：本号数字只取素材原文，不得让无源论断变成裸事实" % w)

    # 完整重复句：shuorenhua 唯一无条件允许删除的重复
    seen, dup = set(), set()
    for s in sentences(text):
        k = norm(s)
        if k in seen:
            dup.add(k[:24])
        seen.add(k)
    for d in sorted(dup):
        errs.append("完整重复句「%s…」（可删，但须能在保留部分找到同一内容的完整表达）" % d)

    # 破折号（本号硬禁）与说教口吻（去外化）
    if "——" in text or "—" in text:
        warns.append("出现破折号，本号禁用")
    for w in ("你应该", "我们要", "大家必须", "你必须"):
        if w in flat:
            warns.append("说教口吻「%s」，改成具体动作" % w)

    return errs, warns


# ---------------------------------------------------------------- 改稿保真 diff

def numbers(s):
    """抽取可核对的数字（含小数、百分号、常见单位前的数值）。"""
    return set(re.findall(r"\d+(?:\.\d+)?%?", s or ""))


def quotes(s):
    return set(re.findall(r"[「《]([^」》]{2,40})[」》]", s or ""))


def diff_check(before, after):
    errs, warns = [], []
    b, a = norm(before), norm(after)

    miss_num = sorted(numbers(b) - numbers(a))
    if miss_num:
        errs.append("数字丢失：%s（数字、版本、路径按原文保留，只换句式不改值）" % "、".join(miss_num[:12]))

    miss_q = sorted(quotes(b) - quotes(a))
    if miss_q:
        errs.append("引文/书名号内容丢失：%s（引语、规范、界面文字保持原貌）" % "、".join(miss_q[:5]))

    for label, words, hard in (("否定", NEG, True), ("条件", COND, True),
                               ("来源归属", UNSOURCED, True),
                               ("比较", COMPARE, False), ("程度/情态", MODAL, False)):
        missing = [w for w in words if w in b and w not in a]
        # 只用「改前有、改后完全没有」判断，避免同段换词误报
        if missing:
            msg = "%s词消失：%s（否定范围、条件、完成状态、比较关系必须跟着保留）" % (
                label, "、".join(missing[:10]))
            (errs if hard else warns).append(msg)

    # 不许把几种具体改善概括成一个「更好」，也不许补新断言
    if len(a) > len(b) * 1.35 and len(b) > 200:
        warns.append("改后篇幅增加 %.0f%%，检查是否补了实现方式/数据/新对象" %
                     (100.0 * (len(a) - len(b)) / len(b)))

    return errs, warns


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--drafts", default="", help="单稿扫描：drafts/<D>.json")
    ap.add_argument("--before", default="", help="改稿保真：改前纯文本")
    ap.add_argument("--after", default="", help="改稿保真：改后纯文本")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if not args.drafts and not (args.before and args.after):
        ap.error("需要 --drafts，或同时给 --before/--after")

    all_errs, all_warns, checked = [], [], 0

    if args.drafts:
        d = json.load(io.open(args.drafts, encoding="utf-8"))
        for i, a in enumerate(d.get("articles", []), 1):
            checked += 1
            e, w = scan_article(a, i)
            for x in e:
                all_errs.append("[%d] %s" % (i, x))
            for x in w:
                all_warns.append("[%d] %s" % (i, x))
    else:
        checked = 1
        before = io.open(args.before, encoding="utf-8").read()
        after = io.open(args.after, encoding="utf-8").read()
        e, w = diff_check(before, after)
        all_errs += e
        all_warns += w

    if args.json:
        print(json.dumps({"checked": checked, "errors": all_errs,
                          "warnings": all_warns, "pass": not all_errs},
                         ensure_ascii=False, indent=1))
    else:
        print("说人话保真检查：%d 篇 / ✗ %d / ! %d" %
              (checked, len(all_errs), len(all_warns)))
        for x in all_errs:
            print("  ✗ " + x)
        for x in all_warns[:20]:
            print("  ! " + x)
        print("PASS" if not all_errs else "FAIL")

    return 1 if all_errs else 0


if __name__ == "__main__":
    sys.exit(main())
