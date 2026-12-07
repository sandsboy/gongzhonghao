# -*- coding: utf-8 -*-
"""
把公众号草稿箱里作者不对的草稿，批量改成正确作者（默认「吃喝玩乐GOO」）。

背景：言序 MCP 的 create_article/publish_article 都没有 author 参数，
作者字段由言序按账号名自动填成「测试」，推送时无法覆盖。
微信官方 draft/update 接口可以改已存在草稿的 author，且保留原排版/图片/摘要。

前置：公众号后台 mp.weixin.qq.com → 设置与开发 → 基本配置 → IP 白名单，
      加入本机公网出口 IP（报错 40164 会告诉你是哪个 IP）。

用法：
  python scripts/fix_draft_author.py --dry-run          # 只列出作者=测试的草稿，不改动
  python scripts/fix_draft_author.py --apply            # 把作者=测试的草稿改成目标作者
  python scripts/fix_draft_author.py --apply --limit 3  # 只改最近 3 篇
  python scripts/fix_draft_author.py --apply --from 测试 --to 吃喝玩乐GOO

凭据/默认作者：复用 scripts/wechat_draft_push.py 的 load_cred / load_defaults
（config.local.json：appid/appsecret/default_author）。
"""
import argparse
import sys

from wechat_draft_push import API, get_token, http_json, load_cred, load_defaults

BATCH = 20  # draft/batchget 单次上限 20


def list_all_drafts(token):
    """分页拉全部草稿，返回 [(media_id, index, news_item), ...]。"""
    total = http_json(API + "/cgi-bin/draft/count?access_token=" + token).get("total_count", 0)
    out = []
    for offset in range(0, int(total), BATCH):
        r = http_json(API + "/cgi-bin/draft/batchget?access_token=" + token,
                      {"offset": offset, "count": BATCH, "no_content": 0})
        items = r.get("item") or []
        for it in items:
            mid = it.get("media_id", "")
            for idx, news in enumerate(it.get("content", {}).get("news_item", [])):
                out.append((mid, idx, news))
    return out


def update_author(token, media_id, index, news, author):
    """draft/update：原样带回首图/正文/摘要，只替换 author。"""
    article = {
        "title": news.get("title", "")[:32],
        "author": author[:16],
        "digest": (news.get("digest") or "")[:128],
        "content": news.get("content") or " ",
        "thumb_media_id": news.get("thumb_media_id", ""),
        "need_open_comment": int(news.get("need_open_comment", 0)),
        "only_fans_can_comment": int(news.get("only_fans_can_comment", 0)),
    }
    if news.get("content_source_url"):
        article["content_source_url"] = news["content_source_url"]
    return http_json(API + "/cgi-bin/draft/update?access_token=" + token,
                     {"media_id": media_id, "index": index, "articles": article})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="只列出待改草稿，不改动")
    ap.add_argument("--apply", action="store_true", help="执行改作者")
    ap.add_argument("--from", dest="src_author", default="测试", help="要匹配的当前作者")
    ap.add_argument("--to", dest="dst_author", default="", help="目标作者（默认取 config.local.json）")
    ap.add_argument("--limit", type=int, default=0, help="最多改几篇（0=全部）")
    args = ap.parse_args()

    appid, secret = load_cred()
    if not (appid and secret):
        print("缺少凭据：检查 config.local.json 的 wechat.appid/appsecret")
        return 2
    d_author, _ = load_defaults()
    dst = (args.dst_author or d_author or "吃喝玩乐GOO").strip()[:16]
    r = get_token(appid, secret)
    if "access_token" not in r:
        print("取 token 失败：%s %s" % (r.get("errcode"), r.get("errmsg")))
        print("若是 40164/61004：去公众号后台把本机公网出口 IP 加进白名单")
        return 1
    token = r["access_token"]

    drafts = list_all_drafts(token)
    hits = [x for x in drafts if (x[2].get("author") or "") == args.src_author]
    if args.limit:
        hits = hits[-args.limit:]
    print("草稿共 %d 篇，作者=「%s」的 %d 篇，目标作者=「%s」"
          % (len(drafts), args.src_author, len(hits), dst))
    for mid, idx, news in hits:
        print("  [%s] %s | 作者=%s" % (mid[:12], news.get("title", ""), news.get("author", "")))

    if args.dry_run or not args.apply:
        print("（dry-run，未改动；加 --apply 才会真正修改）")
        return 0

    ok = 0
    for mid, idx, news in hits:
        res = update_author(token, mid, idx, news, dst)
        if res.get("errcode", 0) == 0:
            print("  OK %s → 作者=%s" % (news.get("title", ""), dst))
            ok += 1
        else:
            print("  FAIL %s | %s %s" % (news.get("title", ""), res.get("errcode"), res.get("errmsg")))
    print("完成：%d/%d 篇作者已改" % (ok, len(hits)))
    return 0 if ok == len(hits) else 1


if __name__ == "__main__":
    sys.exit(main())
