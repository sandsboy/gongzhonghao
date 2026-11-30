#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_style.py — 合并规范（2026-11-06）的机械层自检，直接读 drafts JSON。

规则本体：docs/写作与交付规范-合并版.md §3 / §4 / §5。
  python check_style.py --drafts drafts/2026-11-06.json
  python check_style.py --drafts drafts/2026-11-06.json,drafts/2026-11-06-stickers.json

✗ 必须改（阻断推送）  ⚠ 建议检查  ✓ 通过；有 ✗ 退出码 1。
"""
import argparse
import json
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ABBR_OK = {"PDF", "URL", "HTML", "CSS", "JSON", "CSV", "XML", "DNA", "RNA", "PCR",
           "CPU", "GPU", "RAM", "API", "RGB", "JPG", "PNG", "SVG", "GIF", "MP4",
           "DOI", "ISBN", "GPS", "USB", "WIFI", "WHO", "AI", "II", "III", "IV",
           "GB", "ISO", "AA", "AAA", "BA", "CBA", "NBA", "KG", "VIP", "MVP", "T恤", "IP", "5G", "4K",
           "G331", "G318", "G228", "AAAA", "AAA级",  # 国道编号/景区等级不是英文术语缩写
           "PTC", "COP", "CO"}  # 汽车/热力学常识缩写（CO 匹配 CO₂ 里的 CO；正文首现已给中文解释），无需逐处括注

AI_CLICHE = ["在当今时代", "在当今社会", "赋能", "抓手", "闭环", "打法", "值得注意的是",
             "综上所述", "众所周知", "显而易见", "不难看出", "先说结论", "值得单独点名",
             "还有两处细节", "翻译成人话", "真正该看的", "答案藏在", "如果你经历过",
             "现在你知道了", "说到这里", "话不多说", "不得不说", "让我们", "一起来看看吧"]

META = [r"我的(判断|看法|观点|结论|建议|下一步|计划)[^。；\n]{0,4}[：:是]",
        r"这篇(只)?(谈|讲|盘|说)[：:]",
        r"(归纳成一句|一句话概括|概括起来说|总结一下)",
        r"(两处|三处|两点|三点)照录[：:]",
        r"^再往前[，,]", r"(也|还)要摆在桌面上",
        r"证据链很(整齐|清晰)", r"把[^。；\n]{2,12}拆开[，,](是|成)"]

TIME_WORDS = ["昨天", "前天", "今天", "今晨", "今晚", "刚刚", "上周", "上个月"]

CUTE = ["老实话", "成绩单", "值不值", "凭什么", "有多香", "划算吗", "香不香", "真香",
        "翻车", "含金量", "到底行不行", "水有多深", "划重点时间"]

BAN_PHRASE = ["选题灵感来自", "内容为本号原创改写", "本文图片由AI生成", "AI生成图片",
              "加我微信", "扫码关注"]


def gloss_ok(text, pos, end):
    seg = text[end:end + 34]
    stop = min([i for i in (seg.find("。"), seg.find("；"), seg.find("\n")) if i != -1] or [len(seg)])
    seg = seg[:stop]
    m = re.search(r"[（(]", seg)
    if m and len(seg[m.end():].strip()) >= 4:
        return True
    # 「中文全称（ABBREV，解释）」/「English name / ABBREV，解释」：
    # 缩写紧跟左括号，括号里前半是全称、后半是解释。这是本号的标准格式，必须认。
    left = text[max(0, pos - 60):pos]
    lp = max(left.rfind("（"), left.rfind("("))
    if lp >= 0:
        pre = left[lp + 1:]
        after = text[end:end + 40]
        # pre 为空 = 缩写紧跟左括号（中文全称在括号外），同样是合规格式
        paren_ok = (pre.strip() == "" or re.search(r"[\u4e00-\u9fa5]|/", pre))
        if paren_ok and re.match(r"[，,、/]\s*[\u4e00-\u9fa5]{3,}", after):
            return True
    return False


def scan_abbr(text):
    body = re.sub(r"(?:github\.com/|https?://)\S+", " ", text)
    out = []
    for m in re.finditer(r"(?<![A-Za-z0-9])([A-Z][A-Z0-9\-]{1,})(?![A-Za-z0-9])", body):
        a = m.group(1)
        if a in ABBR_OK or len(a) < 2:
            continue
        if not gloss_ok(body, m.start(), m.end()):
            ctx = body[max(0, m.start() - 10):m.end() + 16].replace("\n", " ")
            out.append(f"{a} 未括注 …{ctx}")
    return sorted(set(out))


def full_text(a):
    parts = list(a.get("lead") or [])
    for s in a.get("sections") or []:
        parts.append(s.get("h", ""))
        parts += list(s.get("p") or [])
    parts += list(a.get("tips") or [])
    if a.get("ending"):
        parts.append(a["ending"])
    return "\n".join(p for p in parts if p)


def check_article(a, is_sticker, idx):
    errs, warns, oks = [], [], []
    text = full_text(a)
    title = a.get("title") or ""
    wx = a.get("wx_title") or ""

    # 1 标题
    if re.search(r"^(我|我们).{0,12}?(才|终于)", title):
        errs.append(f"标题是第一人称卖关子式：{title}")
    if len(wx) > 30:
        errs.append(f"wx_title {len(wx)} 字 > 30（言序硬限）")
    if not wx and not is_sticker:
        warns.append("缺 wx_title（言序会按标点智能截断）")
    if len(title) > 40:
        warns.append(f"title {len(title)} 字偏长，列表页会截断")

    # 2 缩写/术语括注
    ab = scan_abbr(text)
    if ab:
        errs += ab[:4]
    else:
        oks.append("缩写首现括注")

    # 3 AI 腔 / 元叙事 / 时间词 / 禁用句
    for w in AI_CLICHE:
        if w in text:
            errs.append(f"AI 腔套话：{w}")
    for pat in META:
        m = re.search(pat, text, flags=re.M)
        if m:
            errs.append(f"元叙事标签句：{m.group(0)[:24]}")
    for w in TIME_WORDS:
        if w in text:
            warns.append(f"会过期的时间词：{w}（改「X 月 X 日」）")
    for w in BAN_PHRASE:
        if w in text:
            errs.append(f"禁用表述：{w}")

    # 4 小标题格式（贴图卡用短标题，不套「名词：卖点」）
    heads = [s.get("h", "") for s in (a.get("sections") or [])]
    for h in ([] if is_sticker else heads):
        if "：" not in h:
            warns.append(f"小标题不是「名词：卖点」：{h}")
        else:
            left = h.split("：")[0]
            if len(left) > 10:
                warns.append(f"小标题冒号前过长：{h}")
        for c in CUTE:
            if c in h:
                errs.append(f"小标题俏皮/带判断：{h}（删「{c}」）")

    # 5 数据密度（每节至少一个数字）
    for s in (a.get("sections") or []):
        if not re.search(r"\d", "\n".join(s.get("p") or [])):
            warns.append(f"小节无硬数字：{s.get('h','')}")

    # 6 段落长度
    long_p = [p for s in (a.get("sections") or []) for p in (s.get("p") or []) if len(p) > 120]
    if long_p:
        errs.append(f"{len(long_p)} 段超过 120 字（首段 {len(long_p[0])} 字）")
    n_para = sum(len(s.get("p") or []) for s in (a.get("sections") or []))
    if not is_sticker:
        if n_para < 16 and a.get("theme") != "贴图":
            warns.append(f"正文段数偏少（{n_para}），建议 ≥16 段")
        if len(a.get("sections") or []) < 4:
            errs.append("小节数 < 4")

    # 7 转化四件套（仅长图文；贴图靠卡片本身与文案标签）
    lead = " ".join(a.get("lead") or [])
    tail = (a.get("ending") or "") + " " + " ".join(a.get("tips") or [])
    if not is_sticker and not re.search(r"全文约?\s*\d+\s*字|建议先收藏|收藏起来", lead):
        warns.append("文首缺埋点（全文约 X 字/N 张图，建议先收藏）")
    if not is_sticker and not re.search(r"回复\s*[【\[]|系列|上一篇|下一篇|转给", tail):
        warns.append("文末缺系列目录/领取钩子/转发语")
    if not is_sticker and len(a.get("tags") or []) < 6:
        warns.append(f"标签只有 {len(a.get('tags') or [])} 个（建议 6-9）")

    # 8 配图
    imgs = a.get("images") or []
    if is_sticker:
        bgs = a.get("bg_images") or []
        if len(bgs) < 6:
            warns.append(f"贴图背景图仅 {len(bgs)} 张（建议 7-9）")
        if not a.get("cover_hook"):
            warns.append("贴图缺 cover_hook")
        for s in (a.get("sections") or []):
            ps = s.get("p") or []
            if ps and len(ps[-1]) > 14:
                warns.append(f"贴图末段 >14 字会被页码压住：{ps[-1][:20]}")
            for p in ps:
                if len(p) > 175:
                    errs.append(f"贴图单卡 {len(p)} 字 > 175")
    else:
        if len(imgs) > 3:
            errs.append(f"配图 {len(imgs)} 张 > 3（会变图片消息，广告插不进）")
        elif len(imgs) < 3:
            warns.append(f"配图 {len(imgs)} 张 < 3")

    return errs, warns, oks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--drafts", required=True, help="逗号分隔的 drafts JSON 路径")
    args = ap.parse_args()

    total_err = total_warn = 0
    for path in [x.strip() for x in args.drafts.split(",") if x.strip()]:
        d = json.load(open(path, encoding="utf-8"))
        is_sticker = "stickers" in path
        print("=" * 70)
        print(f"{'贴图稿' if is_sticker else '文章稿'}：{path}")
        for i, a in enumerate(d.get("articles") or [], 1):
            errs, warns, oks = check_article(a, is_sticker, i)
            print(f"\n[{i}] {a.get('title','')[:46]}")
            for e in errs:
                print(f"   ✗ {e}")
            for w in warns:
                print(f"   ⚠ {w}")
            for o in oks:
                print(f"   ✓ {o}")
            total_err += len(errs)
            total_warn += len(warns)
    print("\n" + "-" * 70)
    print(f"合计 ✗ {total_err} / ⚠ {total_warn} → "
          f"{'阻断：先改 ✗' if total_err else ('通过（有警告）' if total_warn else '全部通过')}")
    return 1 if total_err else 0


if __name__ == "__main__":
    sys.exit(main())
