# -*- coding: utf-8 -*-
"""保真直推：把 gzh-design 排版 HTML 原样推进公众号草稿箱（样式 100% 保留）。

背景（2026-12-16 实测）：
  言序导入 HTML 会把内联样式全部剥掉、拆成 {type,content} 纯文本块，
  再用言序主题(neon 等)重渲染 —— 排版 HTML 经过言序必然变样，架构性无解。
  唯一保真路径 = 微信官方 draft/add 接口，正文 content 直接吃排版 HTML 原文，
  不经任何拆解/重渲染。微信编辑器原生保留内联 style + <span leaf>。

用法：
  python push_faithful.py --check                         # 只验凭证通道
  python push_faithful.py --html A.html --title 标题 --cover 封面.jpg
  python push_faithful.py --batch batch.json              # 批量
  python push_faithful.py --html A.html --title 标题 --dry-run   # 只预览不提交

凭证： WECHAT_APPID / WECHAT_APPSECRET 环境变量，或仓库 config.local.json 的 wechat 段。
"""
import argparse, json, os, sys, urllib.request
sys.path.insert(0, "/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d96-2f2b71661001/repo/gongzhonghao/scripts")
import wechat_draft_push as wx

def push(html_path, title, cover_path, author="吃喝玩乐GOO", digest="", dry=False, token=None):
    content = open(html_path, encoding="utf-8").read().strip()
    # 保真关键：content 原样提交，绝不 build_html / 不拆解
    if token is None:
        appid, secret = wx.load_cred()
        if not (appid and secret):
            print("  ✗ 缺凭证：请设 WECHAT_APPID/WECHAT_APPSECRET 或 config.local.json 的 wechat 段")
            return False
        tk = wx.get_token(appid, secret)
        token = tk.get("access_token")
        if not token:
            print(f"  ✗ 取token失败: {tk} | {wx.hint(tk.get('errcode'))}")
            return False
    thumb = ""
    if cover_path and os.path.exists(cover_path):
        r = wx.upload_cover(token, open(cover_path, "rb").read(), os.path.basename(cover_path))
        thumb = r.get("media_id", "")
        if not thumb:
            print(f"  ✗ 封面上传失败: {r} | {wx.hint(r.get('errcode'))}")
            return False
    article = {
        "title": title[:32], "author": author[:16], "digest": digest[:128],
        "content": content, "thumb_media_id": thumb,
        "need_open_comment": 0, "only_fans_can_comment": 0,
    }
    print(f"  正文 {len(content)} 字 | 内联style {content.count('style=')} | span leaf {content.count('leaf=')} | 封面 {'有' if thumb else '无'}")
    if dry:
        print("  [dry-run] 未提交")
        return True
    r = wx.add_draft(token, article)
    if "media_id" in r:
        print(f"  ✅ 保真草稿已建：{title} | media_id={r['media_id']}")
        return True
    print(f"  ✗ 草稿失败: {r} | {wx.hint(r.get('errcode'))}")
    return False

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--html")
    ap.add_argument("--title")
    ap.add_argument("--cover")
    ap.add_argument("--author", default="吃喝玩乐GOO")
    ap.add_argument("--digest", default="")
    ap.add_argument("--batch", help="JSON:[{html,title,cover,digest},...]")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.check:
        appid, secret = wx.load_cred()
        if not (appid and secret):
            print("✗ 无凭证"); return
        tk = wx.get_token(appid, secret)
        print("token OK" if tk.get("access_token") else f"token FAIL {tk} | {wx.hint(tk.get('errcode'))}")
        return
    token = None
    if a.batch:
        items = json.load(open(a.batch, encoding="utf-8"))
        for it in items:
            print(f"\n>>> {it['title']}")
            push(it["html"], it["title"], it.get("cover", ""), a.author,
                 it.get("digest", ""), a.dry_run, token)
    elif a.html and a.title:
        push(a.html, a.title, a.cover or "", a.author, a.digest, a.dry_run)
    else:
        ap.print_help()

if __name__ == "__main__":
    main()
