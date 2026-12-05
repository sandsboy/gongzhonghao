# -*- coding: utf-8 -*-
"""
把当日 drafts/*.json 转成「言序」连接器 create_article 需要的 payload。

用法：
  # 长图文（文章模式）
  python build_yanxu_payload.py --drafts drafts/2026-09-28.json --mode article \
      --base-url https://xxx.example --out wechat_payload/2026-09-28

  # 贴图模式（把图卡按顺序铺成一篇图文）
  python build_yanxu_payload.py --drafts drafts/2026-09-28-stickers.json --mode stickers \
      --base-url https://xxx.example --out wechat_payload/2026-09-28

  # 本地预览（不带图）
  python build_yanxu_payload.py --drafts drafts/2026-09-28.json --mode article

要点：
  - 言序 create_article 的 title 上限 30 字、abstract 上限 100 字，超限会被拒。
    稿件里若有 wx_title（短标题）则优先用；否则在 30 字内按标点智能截断并告警。
  - cover_img / image 块必须是服务端可访问的 http(s) URL —— MCP 是远程服务，
    本地路径无效。所以图片要先挂到静态站（见 --base-url）。
  - 不带 --base-url 时跳过所有图片，只出文字版 payload（用于本地校验结构）。
"""
import argparse
import glob
import json
import os
import re
import sys

TITLE_MAX = 30
ABSTRACT_MAX = 100
PUNCT = "，。！？；：、」（》"


def smart_title(title, limit=TITLE_MAX):
    """30 字上限内截断：优先在标点处断开，不加省略号。返回 (title, truncated)。"""
    if len(title) <= limit:
        return title, False
    cut = -1
    for i in range(limit - 1, max(limit - 8, 5), -1):
        if title[i] in PUNCT:
            cut = i
            break
    if cut <= 0:
        cut = limit - 1
    return title[:cut], True


def clip(text, limit):
    text = (text or "").strip()
    return text if len(text) <= limit else text[: limit - 1]


# 图片公网 URL 映射：{本地相对路径或文件名: 公网直链}
# 2026-09-29 新增：言序提供一次性上传通道（get_upload_channel），上传后直接拿到公网直链，
# 可完全替代自建静态站图床（尤其云端沙箱没有本地部署能力时）。用法见 --url-map。
URL_MAP = {}
# 云端（Actions / self-hosted runner）没有言序图床，也没法把本地图挂成公网 URL。
# 开 --local-images 后，图片块直接写**本地相对路径**（相对项目根），
# wechat_draft_push.read_image 会直接读磁盘上传微信，省掉图床这一环。
LOCAL_IMAGES = False


def _map_keys(src):
    """一张图可能被写成不同形式的路径，逐个形态去映射里找。"""
    rel = src.replace("\\", "/")
    keys = [rel, rel.lstrip("./"), "/" + rel.lstrip("/")]
    m = re.search(r"output/\d{4}-\d{2}-\d{2}/(.+)$", rel)
    if m:
        keys.append(m.group(1))
    keys.append(os.path.basename(rel))
    return keys


def url_of(src, base_url, date=""):
    """把稿件里的相对路径 output/2026-09-28/images/01_x.jpg 转成公网 URL。

    优先级：--url-map 提供的上传直链 → base-url 拼接的静态站地址。

    2026-09-29 修复：暂存目录是 <stage>/<日期>/images/...，URL 必须带日期段，
    否则 404（此前生成的是 base/images/...，与实际部署路径差一层）。
    """
    for k in _map_keys(src):
        if k in URL_MAP:
            return URL_MAP[k]
    if not base_url:
        # 本地图模式：原样返回相对路径（如 output/2026-09-30/images/01_x.jpg）
        return src.replace("\\", "/") if LOCAL_IMAGES else None
    rel = src.replace("\\", "/")
    # 只保留 output/<date>/... 之后的部分
    m = re.search(r"output/\d{4}-\d{2}-\d{2}/(.+)$", rel)
    tail = m.group(1) if m else os.path.basename(rel)
    if date:
        tail = "%s/%s" % (date, tail)
    return base_url.rstrip("/") + "/" + tail


def source_line(article, drafts):
    """拼选题来源说明。2026-09-29 修复：page 已含《标题》时剥掉再拼，避免《x》《x》连排；
    page 内嵌标题是 title 的前缀（如「（服务窗）」后缀差异）时同样剥离。"""
    note = article.get("source_note") or drafts.get("source_note") or ""
    src = article.get("source") or {}
    page = (src.get("page", "") or "").strip()
    title = (src.get("title", "") or "").strip()
    book = "《%s》" % title
    if title:
        m = re.search(r"(《[^》]+》)\s*$", page)
        if m:
            inner = m.group(1)[1:-1]
            if title == inner or title.startswith(inner):
                page = page[: m.start()].strip()
    if title and page.endswith(book):
        page = page[: -len(book)].strip()
    elif title and book in page:
        page = page.replace(book, "").strip()
    return note.replace("{page}", page + book).strip()


def build_article_payload(article, drafts, base_url, date=""):
    title, truncated = smart_title(article.get("wx_title") or article["title"])
    lead = article.get("lead") or []
    abstract = clip(article.get("subtitle") or (lead[0] if lead else ""), ABSTRACT_MAX)

    chapters = []
    imgs = article.get("images") or []
    img = imgs[0] if imgs else {}
    img_url = url_of(img.get("src", ""), base_url, date=date) if img.get("src") else None

    # 2026-10-19（用户要求「文章模式=图文并茂」）：正文里的点缀图按 build_html 的同一套规则
    # 插到小节之间——优先用图片自带的 after:N（1-based），否则在n 个小节里均匀落点。
    secs = article.get("sections", [])
    n_sec = len(secs)
    extra = imgs[1:]
    after_pos = {}
    for i, im in enumerate(extra):
        if not im.get("src"):
            continue
        u = url_of(im.get("src", ""), base_url, date=date)
        pos = im.get("after")
        idx = (int(pos) - 1) if pos else None
        if idx is None:
            if n_sec <= 0:
                continue
            idx = int(round((i + 1) * (n_sec - 1) / (len(extra) + 1)))
        idx = max(0, min(n_sec - 1, idx))
        after_pos.setdefault(idx, []).append((u, im.get("caption", "") or title))

    for idx, sec in enumerate(secs):
        blocks = []
        for pi, p in enumerate(sec.get("p") or sec.get("paras") or []):
            blocks.append({"type": "paragraph", "content": p})
            # 主配图插在第一段的后面
            if idx == 0 and pi == 0 and img_url:
                blocks.append({"type": "image", "url": img_url,
                               "alt": img.get("caption", "") or title})
        for u, cap in after_pos.get(idx, []):
            blocks.append({"type": "image", "url": u, "alt": cap})
        chapters.append({"type": "chapter", "title": sec.get("h", ""), "blocks": blocks})

    # ---- 收尾形态（2026-12-05 反低创 §7.1）----
    # 旧实现给每篇硬编码追加「划重点」+「最后」两章，整批 6 章骨架完全一致，
    # 命中微信推荐运营规范「结构、框架完全一致，或多要素高度重合」。
    # 现按 ending_style 分四种形态，未指定时按篇序轮换，保证同批至少 3 种：
    #   both      划重点(list) + 最后(ending+tags)  ← 原形态，每批最多 2 篇
    #   qa        独立章「再确认三件事」+ list，ending/tags 并入该章，无「最后」
    #   checklist tips 作为无标题 list 接在末节，ending/tags 并入末节，无独立章
    #   scene     无独立章；tips 拆成末节末尾短段 + ending + tags，全部并入末节
    # 信息守恒：tips/ending/tags 文字一字不改，只改章节标题与位置
    # （吸收 lieflat-less-ai-tone 的「最小改动 / 信息守恒」原则）。
    tips = list(article.get("tips") or [])
    ending = article.get("ending") or ""
    tags = article.get("tags") or []
    style = (article.get("ending_style") or "").strip().lower()
    if style not in ("both", "qa", "checklist", "scene"):
        arts = drafts.get("articles", []) if isinstance(drafts, dict) else drafts
        try:
            seq = list(arts).index(article)
        except (ValueError, TypeError):
            seq = 0
        style = ("both", "qa", "checklist", "scene")[seq % 4]

    def tail_paras():
        out = []
        if ending:
            out.append({"type": "paragraph", "content": ending})
        # 用户要求（2026-09-29 长期有效）：不出现「选题灵感来自…」来源说明，
        # 避免被平台判定为 AI 采集内容。原 source_line 段落已移除。
        if tags:
            out.append({"type": "paragraph", "content": " ".join(tags)})
        return out

    if style == "both":
        if tips:
            chapters.append({"type": "chapter", "title": "划重点",
                             "blocks": [{"type": "list", "style": "unordered", "items": tips}]})
        tb = tail_paras()
        if tb:
            chapters.append({"type": "chapter", "title": "最后", "blocks": tb})
    elif style == "qa":
        blocks = []
        if tips:
            blocks.append({"type": "list", "style": "unordered", "items": tips})
        blocks += tail_paras()
        if blocks:
            chapters.append({"type": "chapter", "title": "再确认三件事", "blocks": blocks})
    elif style == "checklist":
        if chapters:
            if tips:
                chapters[-1]["blocks"].append({"type": "list", "style": "unordered", "items": tips})
            chapters[-1]["blocks"] += tail_paras()
    else:  # scene
        if chapters:
            for t in tips:
                chapters[-1]["blocks"].append({"type": "paragraph", "content": t})
            chapters[-1]["blocks"] += tail_paras()

    payload = {
        "title": title,
        "abstract": abstract,
        "intro": "\n".join(lead),
        "chapters": chapters,
    }
    if img_url:
        payload["cover_img"] = img_url
    return payload, truncated


def collect_sticker_images(stickers_root, index):
    """返回 (本组图卡文件列表, 组名, 组序号)。组序号用于图床上生成纯 ASCII 路径。"""
    dirs = sorted(d for d in glob.glob(os.path.join(stickers_root, "*")) if os.path.isdir(d))
    if index >= len(dirs):
        return [], None, index + 1
    group = dirs[index]
    files = sorted(glob.glob(os.path.join(group, "[0-9][0-9].jpg")))
    m = re.match(r"(\d+)", os.path.basename(group))
    num = m.group(1) if m else str(index + 1)
    return files, os.path.basename(group), num


def ascii_rel(src, stickers_num=None, date=""):
    """把本地图片路径转成图床上的相对路径（图卡组用纯数字目录，避免中文 URL 编码问题）。"""
    rel = src.replace("\\", "/")
    if stickers_num is not None:
        rel = "stickers/%s/%s" % (stickers_num, os.path.basename(rel))
    else:
        m = re.search(r"output/\d{4}-\d{2}-\d{2}/(.+)$", rel)
        rel = m.group(1) if m else os.path.basename(rel)
    return "%s/%s" % (date, rel) if date else rel


def build_stickers_payload(article, drafts, base_url, stickers_root, index, date="", root=""):
    """贴图模式：图卡按顺序铺成一篇图文；标题/摘要取 post_text 的短标题与钩子。"""
    title, truncated = smart_title(article.get("wx_title") or article["title"])
    lead = article.get("lead") or []
    abstract = clip(article.get("subtitle") or (lead[0] if lead else ""), ABSTRACT_MAX)

    blocks = []
    files, group, num = collect_sticker_images(stickers_root, index)
    for f in files:
        rel = ascii_rel(f, num, date)
        # 优先用 --url-map 的上传直链（key 可以是 stickers/1/01.jpg、
        # 也可以是本地完整路径或 output/<date>/... 形式），否则回退 base-url 拼接。
        url = None
        for k in [rel] + _map_keys(f):
            if k in URL_MAP:
                url = URL_MAP[k]
                break
        if not url and base_url:
            url = base_url.rstrip("/") + "/" + rel
        if not url and LOCAL_IMAGES:
            # 本地图模式：写成相对项目根的路径，供 read_image 直接读盘
            url = (os.path.relpath(f, root).replace("\\", "/")
                   if root else f.replace("\\", "/"))
        if not url:
            continue
        blocks.append({"type": "image", "url": url,
                       "alt": "%s 图卡 %s" % (group or "", os.path.basename(f))})

    # 用户要求（2026-09-30，长期有效）：
    # ① 「一图一句，往下翻」这类章节标题 AI 味太重，贴图一律**不加章节标题**；
    # ② 话题标签不再画图卡——图里写「#标签」平台不识别、拿不到流量推荐，
    #    标签必须作为**文案段落**跟在图后面（尾卡已由 build_stickers 默认关闭）。
    # 用户要求（2026-09-29，长期有效）：不出现「选题灵感来自…」来源说明。
    if article.get("ending"):
        blocks.append({"type": "paragraph", "content": article["ending"]})
    if article.get("tags"):
        blocks.append({"type": "paragraph", "content": " ".join(article["tags"])})

    chapters = [{"type": "chapter", "title": "",
                 "blocks": blocks or [{"type": "paragraph",
                                       "content": "（未指定 --base-url，图片已跳过）"}]}]

    payload = {
        "title": title,
        "abstract": abstract,
        "intro": "\n".join(lead),
        "chapters": chapters,
    }
    # 封面必须用文章自己的图，不能落到言序默认图。
    # 2026-09-29：贴图稿此前没传 cover_img，草稿箱里显示的是言序系统封面（用户反馈）。
    # 取本组第一张图卡当封面（图卡本身就是成品视觉，尺寸 1080x1440 也合适）。
    if blocks and blocks[0].get("url"):
        payload["cover_img"] = blocks[0]["url"]
    return payload, truncated


def slugify(text):
    return re.sub(r"[^0-9A-Za-z]+", "-", text).strip("-")[:24] or "article"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--drafts", required=True)
    ap.add_argument("--mode", choices=["article", "stickers"], required=True)
    ap.add_argument("--base-url", default="", help="静态站根地址，用于把图片转成公网 URL")
    ap.add_argument("--out", default="", help="payload 输出目录；默认与 drafts 同级的 wechat_payload/<date>")
    ap.add_argument("--stage-dir", default="", help="图床暂存目录（静态站根），把当天图片复制进去供公网访问")
    ap.add_argument("--url-map", default="",
                    help="图片公网直链映射 JSON（{本地路径或文件名: url}）。给了就优先走映射，"
                         "此时不必再传 --base-url / --stage-dir；"
                         "云端用言序的 get_upload_channel 上传后，把返回的直链写进这个文件")
    ap.add_argument("--local-images", action="store_true",
                    help="图片块写本地相对路径（不转公网 URL）。云端/无图床环境用这个，"
                         "配合 wechat_draft_push.py 直接读盘上传微信")
    args = ap.parse_args()

    global LOCAL_IMAGES
    LOCAL_IMAGES = args.local_images

    if args.url_map:
        with open(args.url_map, encoding="utf-8") as fh:
            URL_MAP.update(json.load(fh))
        print("URL_MAP 载入 %d 条图片直链" % len(URL_MAP))

    drafts = json.load(open(args.drafts, encoding="utf-8"))
    date = drafts.get("date") or os.path.basename(args.drafts)[:10]
    root = os.path.dirname(os.path.dirname(os.path.abspath(args.drafts)))
    stickers_root = os.path.join(root, "output", date, "stickers")
    outdir = args.out or os.path.join(root, "wechat_payload", date)
    os.makedirs(outdir, exist_ok=True)

    # 2026-09-29：URL 生成统一由脚本补日期段。base-url 旧用法带日期
    # （见 skill 示例）时先剥掉，避免出现 <日期>/<日期>/ 双层。
    base = args.base_url.rstrip("/")
    if base.endswith("/" + date):
        base = base[: -len(date) - 1]
    args.base_url = base

    written, truncated_list = [], []
    for i, article in enumerate(drafts["articles"]):
        if args.mode == "article":
            payload, truncated = build_article_payload(article, drafts, args.base_url, date)
        else:
            payload, truncated = build_stickers_payload(
                article, drafts, args.base_url, stickers_root, i, date, root=root)
        if truncated:
            truncated_list.append((article["title"], payload["title"]))
        fn = "%s_%s_%d.json" % (date, args.mode, i + 1)
        fp = os.path.join(outdir, fn)
        with open(fp, "w", encoding="utf-8") as w:
            json.dump(payload, w, ensure_ascii=False, indent=2)
        n_img = sum(1 for c in payload["chapters"] for b in c["blocks"] if b["type"] == "image")
        written.append((fn, payload["title"], len(payload["chapters"]), n_img))

    print("模式: %s | 稿件: %s | 输出: %s" % (args.mode, args.drafts, outdir))
    if URL_MAP:
        print("图片: 走 --url-map 上传直链（%d 条）" % len(URL_MAP))
    elif args.base_url:
        print("图片: 已转公网 URL，前缀 " + args.base_url)
    elif args.local_images:
        print("图片: 本地相对路径模式（无图床，由推送脚本读盘上传）")
    else:
        print("图片: 跳过（未指定 --base-url / --url-map / --local-images）")
    for fn, t, nc, ni in written:
        print("  %-34s 标题%2d字 章节%d 图%d | %s" % (fn, len(t), nc, ni, t))
    if truncated_list:
        print("!! 标题超 30 字被截断（建议在稿件里补 wx_title）:")
        for old, new in truncated_list:
            print("   %s  ->  %s" % (old, new))

    if args.stage_dir:
        import shutil
        staged = 0
        dst_root = os.path.join(args.stage_dir, date)
        src_root = os.path.join(root, "output", date)
        pairs = [(os.path.join(src_root, "images"), os.path.join(dst_root, "images"))]
        if args.mode == "stickers":
            for i, g in enumerate(sorted(glob.glob(os.path.join(src_root, "stickers", "*")))):
                if not os.path.isdir(g):
                    continue
                m = re.match(r"(\d+)", os.path.basename(g))
                num = m.group(1) if m else str(i + 1)
                pairs.append((g, os.path.join(dst_root, "stickers", num)))
        for src, dst in pairs:
            if not os.path.isdir(src):
                continue
            os.makedirs(dst, exist_ok=True)
            for f in glob.glob(os.path.join(src, "*.jpg")):
                shutil.copy2(f, os.path.join(dst, os.path.basename(f)))
                staged += 1
        print("图床暂存: %d 个文件 -> %s（部署该目录后用它的链接当 --base-url）" % (staged, dst_root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
