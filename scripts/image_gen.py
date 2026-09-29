# -*- coding: utf-8 -*-
"""
可选配图：走 OpenAI 兼容的 /images/generations。

没配图像通道时本模块直接返回 0，流水线照常产出（HTML/图卡会回退通用背景，
并在 manifest 里标 needs_images=true，由本机补图后再推草稿）。

通道：IMAGE_API_BASE / IMAGE_API_KEY / IMAGE_MODEL；
IMAGE_API_BASE 留空时复用 LLM_API_BASE（多数中转是同一入口）。
"""
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

IMAGE_SIZE = os.environ.get("IMAGE_SIZE", "1024x1024")


def pick_channel():
    base = (os.environ.get("IMAGE_API_BASE") or "").strip()
    key = (os.environ.get("IMAGE_API_KEY") or "").strip()
    # 默认不复用文本端点：多数 LLM 中转不支持 /images/generations，
    # 复用只会刷出一堆 404/400 还浪费额度。确实同一个入口时显式开 IMAGE_REUSE_LLM=1。
    if not (base and key):
        if os.environ.get("IMAGE_REUSE_LLM") == "1":
            base = (os.environ.get("LLM_API_BASE") or "").strip()
            key = (os.environ.get("LLM_API_KEY") or "").strip()
    if not (base and key):
        return None
    return (base.rstrip("/"), key,
            (os.environ.get("IMAGE_MODEL") or "dall-e-3").strip())


def slug(text, idx):
    s = re.sub(r"[^\w\u4e00-\u9fff]+", "", text or "")[:12]
    return "%02d_%s" % (idx, s or "img")


def generate(prompt, out_path, channel, timeout=180, retries=2):
    base, key, model = channel
    url = base + "/images/generations"
    payload = {"model": model, "prompt": prompt, "n": 1, "size": IMAGE_SIZE}
    headers = {"Content-Type": "application/json", "Authorization": "Bearer " + key}
    last = ""
    for attempt in range(retries):
        try:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                r = json.loads(resp.read().decode("utf-8", "replace"))
            item = (r.get("data") or [{}])[0]
            if item.get("b64_json"):
                raw = base64.b64decode(item["b64_json"])
            elif item.get("url"):
                with urllib.request.urlopen(item["url"], timeout=timeout) as im:
                    raw = im.read()
            else:
                raise RuntimeError("返回里没有图片：" + json.dumps(r, ensure_ascii=False)[:200])
            os.makedirs(os.path.dirname(out_path), exist_ok=True)
            with open(out_path, "wb") as fh:
                fh.write(raw)
            return out_path
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", "replace")[:200]
            except Exception:
                pass
            last = "HTTP %s %s" % (e.code, body)
        except Exception as e:
            last = "%s: %s" % (type(e).__name__, e)
        if attempt < retries - 1:
            import time
            time.sleep(5)
    print("  ✗ 配图失败 %s" % last)
    return None


def build_prompt(article, cfg, kind="cover"):
    st = cfg.get("image_style", {})
    ref = st.get("reference", "")
    style = st.get("prompt_style", "")
    title = article.get("title") or ""
    caption = ""
    imgs = article.get("images") or []
    if imgs and isinstance(imgs[0], dict):
        caption = imgs[0].get("caption") or ""
    return "%s。%s。画面内容：%s。要求：%s" % (
        style, ref, (caption or title)[:60],
        "竖构图，主体突出，不要文字" if kind == "bg" else "写实摄影质感，不要出现错字")


def run_for_drafts(date, cfg, bg_per_article=3):
    """给本期所有草稿配图，返回生成张数。"""
    ch = pick_channel()
    if not ch:
        print("未配置图像通道（IMAGE_API_*），跳过配图")
        return 0

    imgdir = os.path.join(ROOT, "output", date, "images")
    os.makedirs(imgdir, exist_ok=True)
    made = 0
    for name, is_sticker in (("%s.json" % date, False), ("%s-stickers.json" % date, True)):
        p = os.path.join(ROOT, "drafts", name)
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as fh:
            doc = json.load(fh)
        for i, art in enumerate(doc.get("articles", []), 1):
            base = slug(art.get("title", ""), i)
            # 主图（长图文正文图 / 贴图封面）
            fp = os.path.join(imgdir, base + ".png")
            if generate(build_prompt(art, cfg, "cover"), fp, ch):
                art["images"] = [{"src": os.path.relpath(fp, ROOT).replace("\\", "/"),
                                  "caption": (art.get("title") or "")[:40]}]
                made += 1
            if is_sticker:
                bgs = []
                for j in range(1, bg_per_article + 1):
                    bp = os.path.join(imgdir, "%s%d.png" % (base, j))
                    if generate(build_prompt(art, cfg, "bg"), bp, ch):
                        bgs.append({"src": os.path.relpath(bp, ROOT).replace("\\", "/"),
                                    "caption": ""})
                        made += 1
                art["bg_images"] = bgs
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=2)
        print("%s：配图完成" % name)
    return made


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--bg", type=int, default=3)
    a = ap.parse_args()
    with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as fh:
        cfg = json.load(fh)
    print("生成 %s 张" % run_for_drafts(a.date, cfg, a.bg))
