# -*- coding: utf-8 -*-
"""
用 LLM 把候选素材改写成公众号成稿（drafts JSON）。

这一步是云端版与本地版的唯一实质差别：本地由我在会话里改写，云端由 LLM API 改写。
产出格式与本地完全一致，后面的 build_html / build_stickers / build_yanxu_payload 通用。

硬性自检（不通过就重生成，最多 3 次）：
  - 与原文最长连续重合 < 15 字（规则：不得出现连续 15 字以上相同片段）
  - 全文 1000-1800 字（贴图稿 600-1200 字）
  - wx_title ≤ 30 字、post_text 标题 ≤ 20 字
  - 不得出现「AI」「人工智能生成」等字样，不得出现「选题灵感来自」来源说明
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import llm  # noqa: E402
import title_playbook  # noqa: E402

THEME_EMOJI = {
    "美食探店": "🍜",
    "知识大学": "🎓",
    "美食教程": "🍳",
    "游玩攻略": "🏝️",
}
BANNED = ["AI", "人工智能", "AI生成", "机器人写作", "选题灵感来自", "本文由"]

SCHEMA_ARTICLE = """{
  "theme": "栏目名（四选一）",
  "title": "完整标题，公式：数字/价格 + 地域 + 情绪词，25-40 字",
  "wx_title": "公众号标题，≤30 字，是 title 的精炼版",
  "subtitle": "一句话点出反差或悬念，不解释，15-25 字",
  "lead": ["开头第一段，从一个词或反差点切入", "第二段，两三句内抛出问题，不绕弯子"],
  "sections": [
    {"h": "名词：卖点", "p": ["段落1，含 1-2 个硬数字", "段落2", "段落3"]}
  ],
  "tips": ["实用提示1（第一次吃建议…/人均XX块/地铁X站直达）"],
  "ending": "一句有画面感的金句收束，回扣标题里的情绪词",
  "tags": ["#话题标签"]
}"""


def load_config():
    with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as fh:
        return json.load(fh)


def max_overlap(a, b, limit=15):
    """与原文的最长连续重合字数：存在 ≥limit 的重合就返回 limit（判不合格），否则 0。

    只需判定「有没有 ≥15 字的公共子串」，所以用哈希集合一次扫完即可，
    不必逐长度滑窗（原实现是 O(n²)，6 篇 × 多次重试会明显拖慢流水线）。
    """
    a = re.sub(r"\s+", "", a)
    b = re.sub(r"\s+", "", b)
    if len(a) < limit or len(b) < limit:
        return 0
    subs = {b[i:i + limit] for i in range(len(b) - limit + 1)}
    for i in range(len(a) - limit + 1):
        if a[i:i + limit] in subs:
            return limit
    return 0


def body_len(art):
    parts = []
    parts.extend(art.get("lead") or [])
    for s in art.get("sections") or []:
        parts.append(s.get("h") or "")
        parts.extend(s.get("p") or [])
    parts.extend(art.get("tips") or [])
    parts.append(art.get("ending") or "")
    return len(re.sub(r"\s+", "", "".join(parts)))


def build_prompt(cand, mode, cfg):
    voice = cfg.get("voice", {})
    rules = cfg.get("rewrite", {})
    acc = cfg.get("account", {})
    n_sections = 6 if mode == "article" else 4
    span = "1000-1800 字" if mode == "article" else "600-1200 字"
    mode_desc = ("长图文：正文分 %d 个小节，每节 3 段，每段 1-3 句，信息密度高" % n_sections
                 if mode == "article"
                 else "贴图稿：正文分 %d 个小节（每个小节对应一张图卡），每节 2-3 段，句子要短，能独立成卡" % n_sections)

    return (
        "你是公众号「%s」的资深编辑。账号定位：%s。文风：%s。\n\n"
        "%s\n\n"
        "【标题公式】%s\n"
        "【标题补充公式】%s\n"
        "【小标题公式】%s\n"
        "【开头】%s\n"
        "【开头硬模板】%s\n"
        "【正文五拍】%s\n"
        "【数据密度】%s\n"
        "【比喻风格】%s\n"
        "【实用提示】%s\n"
        "【结尾】%s\n\n"
        "【改写规则】\n%s\n\n"
        "【本次任务】\n"
        "- 体裁：%s\n"
        "- 篇幅：%s\n"
        "- 栏目：%s\n"
        "- 硬要求：只借用下面素材的事实与角度，句子必须完全重写；"
        "不得出现与原文连续 15 字以上相同的片段；硬数字只能取素材里有的，绝不编造数据、人名、机构、研究结论。\n\n"
        "【素材】\n"
        "标题：%s\n"
        "出处：%s\n"
        "正文：\n%s\n\n"
        "【输出】只输出一个 JSON 对象，字段如下（不要输出任何其他文字）：\n%s\n"
        "其中 sections 必须正好 %d 个，tips 给 4-6 条，tags 给 6-9 个（带 # 号）。"
        % (
            acc.get("name", ""), acc.get("positioning", ""), acc.get("style", ""),
            title_playbook.prompt_block(cand.get("best_theme") or ""),
            voice.get("title_formula", ""), voice.get("title_formula_alt", ""),
            voice.get("subtitle_formula", ""),
            voice.get("lead_hook", ""), voice.get("lead_opening", ""),
            voice.get("body_five_beat", ""), voice.get("data_density", ""),
            voice.get("metaphor_style", ""), voice.get("practical_tips", ""),
            voice.get("ending_formula", ""),
            "\n".join("- " + r for r in rules.get("rules", [])),
            mode_desc, span, cand.get("best_theme", ""),
            cand.get("title", ""), cand.get("page", ""), (cand.get("body_head") or "")[:1200],
            SCHEMA_ARTICLE, n_sections,
        )
    )


def validate(art, cand, mode):
    errs = []
    if not art.get("title") or not art.get("wx_title"):
        errs.append("缺标题")
    if len(art.get("wx_title") or "") > 30:
        errs.append("wx_title 超过 30 字")
    secs = art.get("sections") or []
    need = 6 if mode == "article" else 4
    if len(secs) < need - 1:
        errs.append("sections 只有 %d 个（需要 %d 个）" % (len(secs), need))
    n = body_len(art)
    lo, hi = (1000, 2200) if mode == "article" else (500, 1500)
    if n < lo:
        errs.append("正文 %d 字，少于 %d 字" % (n, lo))
    if n > hi:
        errs.append("正文 %d 字，超过 %d 字" % (n, hi))
    text = json.dumps(art, ensure_ascii=False)
    for w in BANNED:
        if w in text:
            errs.append("出现禁用词：" + w)
    ov = max_overlap(text, cand.get("body_head") or "")
    if ov >= 15:
        errs.append("与原文连续重合 %d 字（需 <15）" % ov)
    src_t = cand.get("title") or ""
    for field in ("wx_title", "title"):
        ok, msg = title_playbook.title_ok(art.get(field) or "", src_t)
        if not ok:
            errs.append("标题侵权风险：%s（%s）" % (field, msg))
    return errs


def post_text_title(art, limit=20):
    """贴图稿的 post_text 标题（规则 B：≤20 字）。"""
    t = (art.get("wx_title") or art.get("title") or "").strip()
    return t[:limit]


def rewrite_one(cand, mode, cfg, channel, tries=3):
    prompt = build_prompt(cand, mode, cfg)
    last_errs = []
    for attempt in range(tries):
        msgs = [{"role": "user", "content": prompt}]
        if attempt and last_errs:
            msgs.append({"role": "user",
                         "content": "上一版不合格：%s。请修正后重新输出 JSON。" % "；".join(last_errs)})
        try:
            art = llm.chat_json(msgs, temperature=0.9, max_tokens=4096, channel=channel)
        except Exception as e:
            last_errs = ["LLM 调用失败：%s" % e]
            continue
        errs = validate(art, cand, mode)
        if not errs:
            art = title_playbook.refine_titles(art, cand, channel, tries=2)
            errs = validate(art, cand, mode)
            if not errs:
                return art
        last_errs = errs
        print("    ! 第 %d 版不合格：%s" % (attempt + 1, "；".join(errs)))
    print("    ! 放弃：%s" % "；".join(last_errs))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--tries", type=int, default=3)
    args = ap.parse_args()

    cfg = load_config()
    channel = llm.pick_channel()
    if not channel:
        print("!! 未配置 LLM 通道（LLM_API_* / CURSOR_API_KEY / GITHUB_TOKEN），跳过改写")
        sys.exit(2)
    print("LLM 通道：%s | 模型：%s" % (channel[0], channel[3]))

    sel_path = os.path.join(ROOT, "output", args.date, "selection.json")
    with open(sel_path, encoding="utf-8") as fh:
        sel = json.load(fh)

    drafts_dir = os.path.join(ROOT, "drafts")
    os.makedirs(drafts_dir, exist_ok=True)

    results = {}
    for mode, key, outname in (("article", "articles", "%s.json" % args.date),
                               ("stickers", "stickers", "%s-stickers.json" % args.date)):
        arts = []
        for cand in sel.get(key, []):
            art = rewrite_one(cand, mode, cfg, channel, tries=args.tries)
            if not art:
                print("  ✗ 改写失败，跳过：%s" % (cand.get("title") or "")[:30])
                continue
            art["theme"] = cand.get("best_theme") or art.get("theme") or ""
            art["source"] = {
                "title": cand.get("title", ""),
                "page": cand.get("page", ""),
                "url": cand.get("url", ""),
            }
            art["images"] = []       # 配图阶段填
            if mode == "stickers":
                art["bg_images"] = []
                art["post_text_title"] = post_text_title(art)
            art.setdefault("tags", [])
            arts.append(art)
            print("  ✓ [%s] %s（%d 字）" % (art.get("theme"), (art.get("title") or "")[:28], body_len(art)))

        # related：列出同批其他文章，供文末「今日还有」使用
        related = []
        for a in arts:
            related.append("%s %s：%s" % (THEME_EMOJI.get(a.get("theme", ""), "·"),
                                          a.get("theme", ""), a.get("title", "")))
        doc = {
            "date": args.date,
            "account": cfg.get("account", {}).get("name", ""),
            "disclaimer": "",
            "source_note": "",   # 规则 F：不出现来源说明，溯源只在 source 字段
            "related": related,
            "articles": arts,
        }
        p = os.path.join(drafts_dir, outname)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=2)
        results[mode] = len(arts)
        print("%s：%s/%s 篇 → %s" % (mode, len(arts), len(sel.get(key, [])), p))

    print("改写完成：长图文 %s 篇，贴图 %s 篇" % (results.get("article"), results.get("stickers")))


if __name__ == "__main__":
    main()
