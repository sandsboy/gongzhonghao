# -*- coding: utf-8 -*-
"""
可选配图：
  1) OpenAI 兼容 /images/generations（IMAGE_API_*）
  2) 未配 IMAGE 但配了 CURSOR_API_KEY 时，走 Pollinations 免密钥 HTTP 出图
     （Cursor Cloud Agents API 无图像接口；与「只用 Cursor 写稿」同一套 Secrets 即可配图）

生成后统一 image_post 裁剪，再写回 drafts/*.json。
"""
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from image_post import process_file  # noqa: E402

IMAGE_SIZE = os.environ.get("IMAGE_SIZE", "1024x1024")
NO_TEXT_RULE = (
    "Strictly no text, no letters, no numbers, no watermark, no logo, "
    "no caption, no words 'AI' or '人工智能' anywhere in the image."
)


def pick_channel():
    base = (os.environ.get("IMAGE_API_BASE") or "").strip()
    key = (os.environ.get("IMAGE_API_KEY") or "").strip()
    if os.environ.get("IMAGE_REUSE_LLM") == "1":
        if not (base and key):
            base = (os.environ.get("LLM_API_BASE") or "").strip()
            key = (os.environ.get("LLM_API_KEY") or "").strip()
    if base and key:
        return ("openai", base.rstrip("/"), key,
                (os.environ.get("IMAGE_MODEL") or "dall-e-3").strip())
    if (os.environ.get("CURSOR_API_KEY") or "").strip():
        if os.environ.get("IMAGE_DISABLE_POLLINATIONS") == "1":
            return None
        return ("pollinations", "", "", "")
    return None


def slug(text, idx):
    s = re.sub(r"[^\w\u4e00-\u9fff]+", "", text or "")[:12]
    return "%02d_%s" % (idx, s or "img")


def build_prompt(article, cfg, kind="cover"):
    st = cfg.get("image_style", {})
    ref = st.get("reference", "")
    style = st.get("prompt_style", "")
    title = article.get("title") or ""
    caption = ""
    imgs = article.get("images") or []
    if imgs and isinstance(imgs[0], dict):
        caption = imgs[0].get("caption") or ""
    scene = (caption or title)[:80]
    layout = "vertical portrait composition" if kind == "bg" else "horizontal 4:3 documentary photo"
    return "%s. %s. Scene: %s. %s. %s" % (style, ref, scene, layout, NO_TEXT_RULE)


def generate_openai(prompt, out_path, channel, timeout=180, retries=2):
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


def generate_pollinations(prompt, out_path, kind="cover", timeout=120, retries=2):
    """Pollinations 免密钥；配合 CURSOR_API_KEY 场景在 Actions 里自动启用。"""
    w, h = (1080, 1440) if kind == "bg" else (1200, 900)
    q = urllib.parse.quote(prompt[:900], safe="")
    url = "https://image.pollinations.ai/prompt/%s?width=%d&height=%d&nologo=true&seed=%d" % (
        q, w, h, abs(hash(prompt)) % 99999)
    last = ""
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "rmrb-picker-cloud/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
            if len(raw) < 5000:
                raise RuntimeError("响应过小，可能不是图片")
            os.makedirs(os.path.dirname(out_path), exist_ok=True)
            with open(out_path, "wb") as fh:
                fh.write(raw)
            return out_path
        except Exception as e:
            last = "%s: %s" % (type(e).__name__, e)
            import time
            time.sleep(8)
    print("  ✗ Pollinations 配图失败 %s" % last)
    return None


def generate(prompt, out_path, channel, kind="cover"):
    name = channel[0]
    if name == "openai":
        got = generate_openai(prompt, out_path, channel)
    elif name == "pollinations":
        got = generate_pollinations(prompt, out_path, kind=kind)
    else:
        return None
    if not got:
        return None
    try:
        jpg = process_file(got, kind="sticker_bg" if kind == "bg" else "cover")
        return jpg
    except Exception as e:
        print("  ✗ 裁剪失败 %s" % e)
        return got if os.path.exists(got) else None


def run_for_drafts(date, cfg, bg_per_article=3):
    ch = pick_channel()
    if not ch:
        print("未配置图像通道（IMAGE_API_* 或 CURSOR_API_KEY 配图）")
        return 0
    print("配图通道：%s" % ch[0])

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
            tmp = os.path.join(imgdir, base + "_dl.png")
            rel = lambda path: os.path.relpath(path, ROOT).replace("\\", "/")
            jpg = generate(build_prompt(art, cfg, "cover"), tmp, ch, kind="cover")
            images = []
            if jpg:
                images.append({"src": rel(jpg),
                               "caption": (art.get("wx_title") or art.get("title") or "")[:40]})
                made += 1
            if is_sticker:
                art["images"] = images
                bgs = []
                for j in range(1, bg_per_article + 1):
                    bp = os.path.join(imgdir, "%s%d_dl.png" % (base, j))
                    bjpg = generate(build_prompt(art, cfg, "bg"), bp, ch, kind="bg")
                    if bjpg:
                        bgs.append({"src": rel(bjpg), "caption": ""})
                        made += 1
                art["bg_images"] = bgs
            else:
                # 文章模式（用户 2026-10-19）：文字为主 + 图做点缀，除主图外再配 inline_per_article-1 张
                # 文中图，用after:N 指定插到第几个小节末尾（build_html / build_yanxu_payload 都认）。
                secs = art.get("sections") or []
                n = len(secs)
                inline_n = max(0, int(cfg.get("image_style", {}).get("count_per_article", 3)) - 1)
                for j in range(1, inline_n + 1):
                    ip = os.path.join(imgdir, "%s_i%d_dl.png" % (base, j))
                    ijpg = generate(build_prompt(art, cfg, "inline"), ip, ch, kind="inline")
                    if ijpg:
                        after = 0
                        if n > 1:
                            after = max(1, min(n, int(round((j) * (n - 1) / (inline_n + 1))) + 1))
                        images.append({"src": rel(ijpg), "caption": "", "after": after})
                        made += 1
                art["images"] = images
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
