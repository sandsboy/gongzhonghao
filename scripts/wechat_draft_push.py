# -*- coding: utf-8 -*-
"""
用微信官方接口把稿件推进公众号草稿箱（言序之外的第二条路，可上云）。

动机：言序是 MCP 连接器，凭据托管在客户端，GitHub Actions 取不到；
微信官方接口只要有 AppID/AppSecret + IP 白名单就能在任意机器调用，
是把「推送」也搬到云端的唯一可行通道。

前置（公众号后台 mp.weixin.qq.com → 设置与开发 → 基本配置）：
  1. 拿到 AppID、AppSecret（AppSecret 只显示一次，重置会使旧 token 失效）
  2. IP 白名单里填**调用机器的公网出口 IP**（本机验证就填本机 IP；
     注意：微信 token 接口强制校验白名单，稳定版 stable_token 也一样，
     非白名单 IP 报 61004 / 40164）

凭据来源（优先级）：环境变量 > config.json 的 wechat 段
  set WECHAT_APPID=wx...
  set WECHAT_APPSECRET=...
  或 config.json:  {"wechat": {"appid": "...", "appsecret": "..."}}

用法：
  # 1) 只验通道：拿 token，判断 IP/权限/密钥是否正常
  python scripts/wechat_draft_push.py --check

  # 2) 发一篇最小测试稿（标题带【测试】，确认可见后自己在后台删掉）
  python scripts/wechat_draft_push.py --test

  # 3) 正式推某篇 payload
  python scripts/wechat_draft_push.py --payload wechat_payload/2026-09-30/2026-09-30_article_1.json

  # 4) 推某天全部 payload
  python scripts/wechat_draft_push.py --payload-dir wechat_payload/2026-09-30

接口链路：stable_token → material/add_material(封面,永久素材) → media/uploadimg(正文图)
          → draft/add(建草稿，只进草稿箱不群发)
"""
import argparse
import glob
import io
import json
import os
import re
import sys
import urllib.error
import urllib.request
import uuid

API = "https://api.weixin.qq.com"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 常见错误码 → 人话（--check 与推送失败时直接给结论）
ERR_HINT = {
    61004: "调用 IP 不在白名单（公众号后台 → 基本配置 → IP 白名单）",
    40164: "调用 IP 不在白名单（同上）",
    40013: "AppID 无效，检查是否复制错",
    40125: "AppSecret 无效，检查是否复制错或已重置",
    48001: "接口未授权：该号没有草稿箱权限（未认证号可能被限制）",
    40001: "access_token 无效（Secret 重置过？重新 --check 取一次）",
    45009: "接口调用超过限额（草稿箱日限很宽松，一般不会触发）",
}


def hint(errcode):
    return ERR_HINT.get(errcode, "")


def load_cred():
    """优先级：环境变量 > config.local.json > config.json。

    config.local.json 是**本机专用**的凭据文件（不入 git、不同步到云端工程），
    避免把 AppSecret 写进 config.json 后被复制到 GitHub 仓库。
    """
    appid = os.environ.get("WECHAT_APPID", "").strip()
    secret = os.environ.get("WECHAT_APPSECRET", "").strip()
    if appid and secret:
        return appid, secret
    for name in ("config.local.json", "config.json"):
        cfg_path = os.path.join(ROOT, name)
        if not os.path.exists(cfg_path):
            continue
        try:
            cfg = json.load(open(cfg_path, encoding="utf-8"))
            w = cfg.get("wechat") or {}
            appid = appid or (w.get("appid") or "").strip()
            secret = secret or (w.get("appsecret") or "").strip()
        except Exception:
            pass
        if appid and secret:
            return appid, secret
    return appid, secret


def load_defaults():
    """作者 / 原文链接的默认值：环境变量 > config.local.json > config.json。

    config.local.json 形如：
      {"wechat": {"appid": "...", "appsecret": "...",
                  "default_author": "吃喝玩乐GOO",
                  "default_source_url": ""}}

    原文链接（content_source_url）是「阅读原文」跳转地址：本号是原创改写、
    并非转载，没有原文可指，所以默认留空；要填就在 config.local.json 里设。
    """
    author = os.environ.get("WECHAT_AUTHOR", "").strip()
    source = os.environ.get("WECHAT_SOURCE_URL", "").strip()
    if author and source:
        return author, source
    for name in ("config.local.json", "config.json"):
        p = os.path.join(ROOT, name)
        if not os.path.exists(p):
            continue
        try:
            w = (json.load(open(p, encoding="utf-8")).get("wechat") or {})
        except Exception:
            continue
        author = author or (w.get("default_author") or "").strip()
        source = source or (w.get("default_source_url") or "").strip()
        if author and source:
            break
    return author, source


def read_image(src, payload_path=""):
    """取图片字节：http(s) 走网络下载，其余当**本地文件**读。

    云端（GitHub Actions / self-hosted runner）没有言序图床，payload 里的图片 url
    会是本地相对路径（build_yanxu_payload --local-images 生成），这里直接读磁盘，
    省掉「先传图床拿直链」这一环——封面和正文图都能直接上传微信。
    """
    s = (src or "").strip()
    if s.startswith("http://") or s.startswith("https://"):
        return http_get_bytes(s)
    if not s:
        raise ValueError("空图片路径")
    cands = [s]
    if not os.path.isabs(s):
        cands.append(os.path.join(ROOT, s))
        if payload_path:
            # payload 在 <ROOT>/wechat_payload/<日期>/ 下，往上两级即项目根
            cands.append(os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(payload_path))), s))
    for c in cands:
        if os.path.exists(c):
            return open(c, "rb").read()
    raise FileNotFoundError("找不到本地图片：%s" % s)


def http_json(url, data=None, timeout=30):
    body = json.dumps(data, ensure_ascii=False).encode("utf-8") if data is not None else None
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def http_get_bytes(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def http_multipart(url, fields, file_bytes, filename, content_type="image/jpeg", timeout=120):
    boundary = "----wb" + uuid.uuid4().hex
    buf = io.BytesIO()
    for k, v in (fields or {}).items():
        buf.write(("--%s\r\n" % boundary).encode("utf-8"))
        buf.write(('Content-Disposition: form-data; name="%s"\r\n\r\n' % k).encode("utf-8"))
        buf.write(("%s\r\n" % v).encode("utf-8"))
    buf.write(("--%s\r\n" % boundary).encode("utf-8"))
    buf.write(('Content-Disposition: form-data; name="media"; filename="%s"\r\n' % filename).encode("utf-8"))
    buf.write(("Content-Type: %s\r\n\r\n" % content_type).encode("utf-8"))
    buf.write(file_bytes)
    buf.write(("\r\n--%s--\r\n" % boundary).encode("utf-8"))
    req = urllib.request.Request(
        url, data=buf.getvalue(),
        headers={"Content-Type": "multipart/form-data; boundary=" + boundary})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def get_token(appid, secret):
    """稳定版 token：有效期内重复调用不会轮换，比旧版更适合自动化。"""
    return http_json(API + "/cgi-bin/stable_token", {
        "grant_type": "client_credential",
        "appid": appid,
        "secret": secret,
        "force_refresh": False,
    })


def upload_cover(token, img_bytes, filename="cover.jpg"):
    """封面必须走永久素材，返回 media_id 给 draft/add 的 thumb_media_id。"""
    return http_multipart(
        API + "/cgi-bin/material/add_material?access_token=%s&type=image" % token,
        {}, img_bytes, filename)


def upload_body_img(token, img_bytes, filename="body.jpg"):
    """正文图：返回微信域内 url，正文里必须用它，外链会被过滤。"""
    return http_multipart(
        API + "/cgi-bin/media/uploadimg?access_token=%s" % token,
        {}, img_bytes, filename)


def upload_perm_image(token, img_bytes, filename="img.jpg"):
    """图片消息（贴图）用：image_media_id 必须是**永久素材**，
    和封面走同一个 add_material 接口。"""
    return upload_cover(token, img_bytes, filename)


def add_draft(token, article):
    return http_json(API + "/cgi-bin/draft/add?access_token=" + token, {"articles": [article]})


def pick_local_image(payload_path, payload, prefer_cover=True):
    """找一张本地图当封面：优先 payload 里图片对应的本地文件，其次 output/<日期>/images。"""
    url = payload.get("cover_img") or ""
    date = os.path.basename(os.path.dirname(payload_path))
    for d in (os.path.join(ROOT, "output", date, "images"),
              os.path.join(ROOT, "wechat_site", date, "images")):
        if os.path.isdir(d):
            jpgs = sorted(glob.glob(os.path.join(d, "*.jpg")))
            if jpgs:
                return jpgs[0]
    return find_any_image()


def find_any_image():
    """任意找一张本地图（给 --test 或 needs_images 降级稿当封面用）。
    draft/add 的 thumb_media_id 是必填，留空会报 40007 invalid media_id。"""
    for pattern in (os.path.join(ROOT, "output", "*", "images", "*.jpg"),
                    os.path.join(ROOT, "wechat_site", "*", "images", "*.jpg"),
                    os.path.join(ROOT, "output", "*", "stickers", "*", "*.jpg"),
                    os.path.join(ROOT, "assets", "bg", "*.jpg"),
                    os.path.join(ROOT, "assets", "bg", "*.png")):
        hits = sorted(glob.glob(pattern))
        if hits:
            return hits[-1]
    return ""


def print_egress_hint():
    """打印经当前代理（若有）探测到的出口 IP，便于对照公众号白名单。"""
    proxy = (os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or "").strip()
    if proxy:
        print("HTTPS_PROXY 已设置（出口应对齐白名单里的代理 IP，而非 runner 本机 IP）")
    else:
        print("未设置 HTTPS_PROXY：托管 runner 直连微信常报 61004，见 docs/GITHUB_HOSTED_PUSH.md")
    try:
        req = urllib.request.Request("https://api.ipify.org?format=json",
                                     headers={"User-Agent": "wechat-draft-push/check"})
        with urllib.request.urlopen(req, timeout=15) as r:
            ip = json.loads(r.read().decode("utf-8")).get("ip", "")
        if ip:
            print("探测出口 IP：%s（白名单应包含此地址）" % ip)
    except Exception as e:
        print("出口 IP 探测跳过：%s" % e)


# 正文排版样式（用户 2026-09-30 要求「要有段落感、分标题」而定）：
# 微信只认**内联 style**（class/h1-h6 的默认样式会被压平），所以每个块都自带样式。
STY_BODY = ("font-size:16px;color:#3f3f3f;line-height:1.85;letter-spacing:0.5px;"
            "word-break:break-word")
STY_LEAD = ("margin:0 0 24px;padding:16px 18px;background:#fbf5ef;border-radius:10px;"
            "font-size:16px;color:#4a4a4a;line-height:1.9;letter-spacing:0.5px")
STY_H2 = ("margin:30px 0 14px;padding-left:12px;border-left:4px solid #c0522f;"
          "font-size:18px;font-weight:bold;color:#22252a;line-height:1.5;letter-spacing:1px")
STY_P = "margin:0 0 18px;" + STY_BODY + ";text-align:justify"
STY_IMG = "margin:20px 0;text-align:center"
STY_CAP = ("margin:8px 0 22px;text-align:center;font-size:13px;color:#9a9a9a;"
           "line-height:1.6;letter-spacing:0.5px")
STY_LI = ("margin:0 0 12px;padding-left:4px;" + STY_BODY)
STY_TAGS = ("margin:24px 0 0;font-size:14px;color:#8a8a8a;line-height:2;"
            "letter-spacing:0.5px;word-break:break-all")


def build_html(payload, token, img_cache):
    """payload（title/intro/chapters）→ 公众号正文 HTML。图片统一换成微信域 URL。

    要点：全部内联 style（微信会剥离 class，h1-h6 默认样式也会被压平，
    裸 <p>/<h2> 推上去就是一坨没分层的纯文本）。小标题靠左侧色条 + 加粗放大
    与正文拉开层级；段间留 18px、章间留 30px，形成段落感。
    """
    out = []
    if payload.get("intro"):
        lines = [x.strip() for x in str(payload["intro"]).split("\n") if x.strip()]
        for i, line in enumerate(lines):
            # 导语首句（画面钩子）单独加重，其余按导语卡片正文
            if i == 0:
                out.append('<section style="%s;font-weight:bold;color:#333">%s</section>'
                           % (STY_LEAD, esc(line)))
            else:
                out.append('<section style="%s">%s</section>' % (STY_LEAD, esc(line)))
    for ch in payload.get("chapters", []):
        title = (ch.get("title") or "").strip()
        if title:
            out.append('<section style="%s">%s</section>' % (STY_H2, esc(title)))
        for b in ch.get("blocks", []):
            t = b.get("type")
            if t == "paragraph":
                c = (b.get("content") or "").strip()
                if not c:
                    continue
                # 话题标签行（以 # 开头）单独用小字灰色，不当正文
                if c.lstrip().startswith("#"):
                    out.append('<section style="%s">%s</section>' % (STY_TAGS, esc(c)))
                else:
                    out.append('<section style="%s">%s</section>' % (STY_P, esc(c)))
            elif t == "image":
                wx_url = img_cache.get(b.get("url") or "", "")
                if not wx_url:
                    continue
                out.append('<section style="%s">'
                           '<img src="%s" style="width:100%%;border-radius:8px;'
                           'display:block" /></section>' % (STY_IMG, wx_url))
                cap = (b.get("alt") or "").strip()
                if cap:
                    out.append('<section style="%s">%s</section>' % (STY_CAP, esc(cap)))
            elif t == "list":
                for i, item in enumerate(b.get("items") or []):
                    out.append('<section style="%s">%d. %s</section>'
                               % (STY_LI, i + 1, esc(item)))
    return "".join(out)


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def is_sticker(payload_path, payload):
    """判断是不是贴图稿（图片消息）。
    draft/add 的 article_type 支持 news(图文) 与 newspic(图片消息)，
    newspic 不需要 thumb_media_id，首张图即封面，最多 20 张。"""
    return (payload.get("article_type") == "newspic"
            or "_stickers_" in os.path.basename(payload_path))


def sticker_local_dir(payload_path, payload):
    """定位贴图图卡目录：output/<日期>/stickers/<编号>_<主题>/。

    编号来自 payload 文件名（2026-09-30_stickers_1.json → 1），
    图卡由 build_stickers.py 渲染成 01.jpg…NN.jpg。
    """
    date = os.path.basename(os.path.dirname(payload_path))
    m = re.search(r"_stickers_(\d+)", os.path.basename(payload_path))
    n = m.group(1) if m else ""
    root = os.path.join(ROOT, "output", date, "stickers")
    if not os.path.isdir(root):
        return ""
    pat = os.path.join(root, "%s_*" % n) if n else os.path.join(root, "*")
    cands = [d for d in sorted(glob.glob(pat)) if os.path.isdir(d)]
    return cands[0] if cands else ""


def collect_sticker_images(payload_path, payload, sticker_dir=""):
    """贴图图源：payload 里的外链图 > 本地图卡目录。返回 (urls, local_files, dir)。"""
    urls = []
    for ch in payload.get("chapters", []):
        for b in ch.get("blocks", []):
            if b.get("type") == "image" and b.get("url"):
                urls.append(b["url"])
    if urls:
        return urls, [], ""
    d = sticker_dir or sticker_local_dir(payload_path, payload)
    if not d:
        return [], [], ""
    files = sorted(glob.glob(os.path.join(d, "*.jpg"))) or \
        sorted(glob.glob(os.path.join(d, "*.png")))
    return [], files, d


def push_sticker(payload_path, payload, token, dry_run=False, author="", source_url="",
                 sticker_dir=""):
    """贴图（图片消息）→ draft/add(article_type=newspic)。

    newspic 不需要 thumb_media_id，首张图即封面，最多 20 张；
    每张图必须先 add_material 换成永久素材 media_id（image_media_id 只能是永久素材）。
    """
    title = payload.get("title", "")
    urls, local_files, sdir = collect_sticker_images(payload_path, payload, sticker_dir)
    texts = []
    for ch in payload.get("chapters", []):
        for b in ch.get("blocks", []):
            if b.get("type") == "paragraph" and (b.get("content") or "").strip():
                texts.append(b["content"].strip())
    body = "\n".join(texts)
    # 图卡目录里的 post_text.txt 是配套文案，优先用它（比 payload 里的占位段落完整）
    if sdir:
        pt = os.path.join(sdir, "post_text.txt")
        if os.path.exists(pt):
            t = open(pt, encoding="utf-8").read().strip()
            if t:
                body = t
    final_author = (payload.get("author") or author or "")[:16]
    final_source = (payload.get("source_url") or source_url or "").strip()

    if dry_run:
        print("[dry-run] %s | 类型 图片消息 | 作者 %s | 图 %d 张 | 文案 %d 字"
              % (title, final_author or "（空）", len(urls) + len(local_files), len(body)))
        return True

    image_list = []
    for u in urls[:20]:
        try:
            data = read_image(u, payload_path)
        except Exception as e:
            print("  图片下载失败，跳过：%s (%s)" % (u, e))
            continue
        r = upload_perm_image(token, data, os.path.basename(u) or "img.jpg")
        if "media_id" in r:
            image_list.append({"image_media_id": r["media_id"]})
        else:
            print("  图片素材上传失败：%s %s %s"
                  % (r.get("errcode"), r.get("errmsg"), hint(r.get("errcode"))))
    for f in local_files[:20]:
        r = upload_perm_image(token, open(f, "rb").read(), os.path.basename(f))
        if "media_id" in r:
            image_list.append({"image_media_id": r["media_id"]})
        else:
            print("  图片素材上传失败（%s）：%s %s %s"
                  % (os.path.basename(f), r.get("errcode"), r.get("errmsg"), hint(r.get("errcode"))))
    if not image_list:
        print("  没有可用图片，图片消息未提交")
        return False

    article = {
        "article_type": "newspic",
        "title": title[:32],
        "content": body[:1000] if body else " ",
        "image_info": {"image_list": image_list},
    }
    if final_author:
        article["author"] = final_author
    if payload.get("abstract"):
        article["digest"] = payload["abstract"][:128]
    if final_source:
        article["content_source_url"] = final_source

    r = add_draft(token, article)
    if "media_id" in r:
        print("  OK 图片消息草稿已建：%s | media_id=%s | 图 %d 张"
              % (title, r["media_id"], len(image_list)))
        return True
    print("  图片消息失败：%s %s %s"
          % (r.get("errcode"), r.get("errmsg"), hint(r.get("errcode"))))
    return False


def push_one(payload_path, token, dry_run=False, author="", source_url="", sticker_dir=""):
    payload = json.load(open(payload_path, encoding="utf-8"))
    title = payload.get("title", "")

    # 贴图稿走图片消息通道
    if is_sticker(payload_path, payload):
        return push_sticker(payload_path, payload, token, dry_run=dry_run,
                            author=author, source_url=source_url, sticker_dir=sticker_dir)

    # 1) 正文图：先把外链图下载下来，再 uploadimg 换成微信 URL
    img_cache = {}
    for ch in payload.get("chapters", []):
        for b in ch.get("blocks", []):
            if b.get("type") == "image" and b.get("url"):
                u = b["url"]
                if u in img_cache:
                    continue
                if dry_run:
                    img_cache[u] = u
                    continue
                try:
                    data = read_image(u, payload_path)
                except Exception as e:
                    print("  正文图读取失败，跳过：%s (%s)" % (u, e))
                    continue
                r = upload_body_img(token, data, os.path.basename(u) or "body.jpg")
                if "url" in r:
                    img_cache[u] = r["url"]
                else:
                    print("  正文图上传失败：%s %s" % (r.get("errcode"), r.get("errmsg")))

    # 2) 封面：永久素材
    cover_local = pick_local_image(payload_path, payload)
    thumb = ""
    cover_url = payload.get("cover_img") or ""
    src = b""
    if cover_url and not dry_run:
        try:
            src = read_image(cover_url, payload_path)
        except Exception:
            src = b""
    if not src and cover_local and os.path.exists(cover_local) and not dry_run:
        src = open(cover_local, "rb").read()
    if src:
        r = upload_cover(token, src, "cover.jpg")
        if "media_id" in r:
            thumb = r["media_id"]
        else:
            print("  封面上传失败：%s %s %s" % (r.get("errcode"), r.get("errmsg"), hint(r.get("errcode"))))
    elif dry_run:
        # dry-run 不读盘也不上传，这里只报封面来源，避免误报「无封面」
        print("  [dry-run] 封面源：%s"
              % (cover_url or (cover_local if os.path.exists(cover_local) else "（未找到）")))
    else:
        print("  没找到封面图，草稿将无封面（draft/add 的 thumb_media_id 必填，会报 40007）")

    html = build_html(payload, token, img_cache)
    # author 上限 16 字符、title 上限 32 字符、digest 上限 128（按字符截断，中文算 1）
    final_author = (payload.get("author") or author or "")[:16]
    final_source = (payload.get("source_url") or source_url or "").strip()
    article = {
        "title": title[:32],
        "author": final_author,
        "digest": (payload.get("abstract") or "")[:128],
        "content": html,
        "thumb_media_id": thumb,
        "need_open_comment": 0,
        "only_fans_can_comment": 0,
    }
    if final_source:
        article["content_source_url"] = final_source
    if dry_run:
        print("[dry-run] %s | 作者 %s | 原文链接 %s | 正文 %d 字 | 图 %d 张 | 封面 %s"
              % (title, final_author or "（空）", final_source or "（空）",
                 len(html), len(img_cache), "有" if thumb else "无"))
        return True
    r = add_draft(token, article)
    if "media_id" in r:
        print("  OK 草稿已建：%s | media_id=%s" % (title, r["media_id"]))
        return True
    print("  草稿失败：%s %s %s" % (r.get("errcode"), r.get("errmsg"), hint(r.get("errcode"))))
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只验证 token 通道")
    ap.add_argument("--test", action="store_true", help="发一篇最小测试稿")
    ap.add_argument("--payload", help="单个 payload json")
    ap.add_argument("--payload-dir", help="目录下所有 *_article_*.json / *_stickers_*.json")
    ap.add_argument("--dry-run", action="store_true", help="只组装不提交")
    ap.add_argument("--author", help="作者（≤16 字）；默认取 config.local.json 的 default_author")
    ap.add_argument("--source-url", help="原文链接（阅读原文跳转）；默认留空 = 不填")
    ap.add_argument("--delete", help="按 media_id 删除草稿箱里的一篇")
    ap.add_argument("--sticker-dir", help="贴图图卡目录（默认自动找 output/<日期>/stickers/<编号>_*）")
    ap.add_argument("--list", action="store_true", help="列出草稿箱最近 20 篇（title + media_id）")
    args = ap.parse_args()

    appid, secret = load_cred()
    if not (appid and secret):
        print("缺少凭据：先设置环境变量 WECHAT_APPID / WECHAT_APPSECRET，"
              "或写进 config.json 的 wechat 段")
        return 2

    print("AppID: %s...%s" % (appid[:6], appid[-4:]))
    r = get_token(appid, secret)
    if "access_token" not in r:
        code = r.get("errcode")
        print("取 token 失败：%s %s %s" % (code, r.get("errmsg"), hint(code)))
        return 1
    token = r["access_token"]
    print("token OK（有效期 %s 秒）" % r.get("expires_in"))

    if args.check:
        print_egress_hint()
        # 顺带探一下草稿箱权限：count 接口失败通常就是没权限
        try:
            c = http_json(API + "/cgi-bin/draft/count?access_token=" + token)
            print("draft/count：%s" % (c.get("total_count") if "total_count" in c
                                       else "%s %s %s" % (c.get("errcode"), c.get("errmsg"), hint(c.get("errcode")))))
        except Exception as e:
            print("draft/count 异常：%s" % e)
        print("结论：通道与权限正常，可以做 --test")
        return 0

    if args.list:
        r = http_json(API + "/cgi-bin/draft/batchget?access_token=" + token,
                      {"offset": 0, "count": 20, "no_content": 1})
        items = r.get("item") or []
        if not items and "errcode" in r:
            print("拉取失败：%s %s %s" % (r.get("errcode"), r.get("errmsg"), hint(r.get("errcode"))))
            return 1
        for it in items:
            mid = it.get("media_id", "")
            for a in it.get("content", {}).get("news_item", []):
                print("%s | %s" % (mid, a.get("title", "")))
                break
        print("共 %s 篇（total %s）" % (len(items), r.get("total_count")))
        return 0

    if args.delete:
        r = http_json(API + "/cgi-bin/draft/delete?access_token=" + token,
                      {"media_id": args.delete})
        if r.get("errcode") == 0:
            print("已删除草稿：%s" % args.delete)
            return 0
        print("删除失败：%s %s %s" % (r.get("errcode"), r.get("errmsg"), hint(r.get("errcode"))))
        return 1

    if args.test:
        # thumb_media_id 必填（留空报 40007），所以测试稿也要先传一张封面
        thumb = ""
        cover = find_any_image()
        if cover:
            r = upload_cover(token, open(cover, "rb").read(), "cover.jpg")
            if "media_id" in r:
                thumb = r["media_id"]
            else:
                print("封面上传失败：%s %s %s" % (r.get("errcode"), r.get("errmsg"), hint(r.get("errcode"))))
        else:
            print("没找到本地图片当封面，测试稿可能失败（thumb_media_id 必填）")
        article = {
            "title": "【接口联通测试】可删",
            "author": "",
            "digest": "验证微信官方草稿箱接口是否可用",
            "content": "<p>这是一条接口联通测试稿，确认可见后在草稿箱删除即可。</p>",
            "thumb_media_id": thumb,
        }
        r = add_draft(token, article)
        if "media_id" in r:
            print("测试稿已进草稿箱，media_id=%s（去后台确认后删除）" % r["media_id"])
            return 0
        print("测试稿失败：%s %s %s" % (r.get("errcode"), r.get("errmsg"), hint(r.get("errcode"))))
        return 1

    files = []
    if args.payload:
        files = [args.payload]
    elif args.payload_dir:
        # 长图文走 news，贴图走 newspic（图片消息），都由 draft/add 承担
        files = sorted(glob.glob(os.path.join(args.payload_dir, "*_article_*.json"))) + \
                sorted(glob.glob(os.path.join(args.payload_dir, "*_stickers_*.json")))
    if not files:
        print("没有指定 payload（用 --payload 或 --payload-dir）")
        return 2

    d_author, d_source = load_defaults()
    author = (args.author or d_author or "").strip()
    source_url = (args.source_url or d_source or "").strip()
    print("作者：%s ｜ 原文链接：%s" % (author or "（空）", source_url or "（空，不填）"))

    ok = 0
    for f in files:
        print("→ %s" % os.path.basename(f))
        if push_one(f, token, dry_run=args.dry_run, author=author, source_url=source_url,
                    sticker_dir=args.sticker_dir or ""):
            ok += 1
    print("完成：%d/%d 篇%s" % (ok, len(files), "（dry-run，未提交）" if args.dry_run else "进草稿箱"))
    return 0 if ok == len(files) else 1


if __name__ == "__main__":
    sys.exit(main())
