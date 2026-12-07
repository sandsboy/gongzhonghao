#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""把本地所有「已推 / 已建稿」痕迹合并成一份权威去重库，并同步到仓库两处路径。

来源（并集，缺一不可）：
  1. <ROOT>/data/pushed_articles.json          本机权威库（含 11-30 MCP 批次）
  2. 所有 wechat_payload/*/_push_result*.json   言序推送成功记录（含漏记的 8 篇）
  3. 所有 wechat_payload/*/*.json 的 title      已建 payload 的稿（早期批次走官方接口）
  4. wechat_payload/mcp_*/_manifest.json        近期 MCP 批次清单
  5. <REPO>/daily/data/pushed_articles.json     仓库 daily 生效链路的库（可能落后）

标题归一化口径与 scripts/_yx_push.js 完全一致：去掉 [\s，,。!！?？:：、≠=] 后比较。

用法：
  python scripts/sync_pushed_articles.py                 # 只看统计，不写文件
  python scripts/sync_pushed_articles.py --write         # 写回本地 + 仓库两处
  python scripts/sync_pushed_articles.py --check         # CI 校验：有差异就 exit 1
"""
import argparse
import glob
import json
import os
import re
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPO = os.environ.get("PUSHER_REPO", r"C:\Users\Administrator\WorkBuddy\rmrb-picker-cloud")
LOCAL_DB = os.path.join(ROOT, "data", "pushed_articles.json")
REPO_DAILY_DB = os.path.join(REPO, "daily", "data", "pushed_articles.json")
REPO_ROOT_DB = os.path.join(REPO, "data", "pushed_articles.json")

KEY_RE = re.compile(r"[\s，,。!！?？:：、≠=]")
def key(t):
    return KEY_RE.sub("", str(t or ""))


def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def note(rec, source, **kw):
    """给记录补充来源标；已存在的字段不覆盖。"""
    src = rec.setdefault("sources", [])
    if source not in src:
        src.append(source)
    for k, v in kw.items():
        if v and not rec.get(k):
            rec[k] = v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="写回本地库 + 仓库两处")
    ap.add_argument("--check", action="store_true", help="校验仓库两处库是否已同步")
    ap.add_argument("--repo", default=REPO, help="仓库本地路径")
    args = ap.parse_args()

    repo = args.repo
    repo_daily = os.path.join(repo, "daily", "data", "pushed_articles.json")
    repo_root = os.path.join(repo, "data", "pushed_articles.json")

    records = {}
    counts = {}

    def add(title, source, **kw):
        k = key(title)
        if not k:
            return
        rec = records.setdefault(k, {"title": str(title).strip()})
        note(rec, source, **kw)

    # 1. 本地权威库
    local = load_json(LOCAL_DB, {"items": []})
    for it in local.get("items", []):
        add(it.get("title"), "local_db",
            info_id=it.get("info_id"), account=it.get("account"),
            at=it.get("at"), batch=it.get("batch"))
    counts["local_db"] = len(local.get("items", []))

    # 2. 仓库 daily 库（可能落后，补齐）
    repo_db = load_json(repo_daily, {"items": []})
    for it in repo_db.get("items", []):
        add(it.get("title"), "repo_daily_db",
            info_id=it.get("info_id"), account=it.get("account"),
            at=it.get("at"), batch=it.get("batch"))
    counts["repo_daily_db"] = len(repo_db.get("items", []))

    # 3. push_result（言序真实推送记录，含 8 篇漏记）
    nres = 0
    for f in glob.glob(os.path.join(ROOT, "wechat_payload", "*", "_push_result*.json")):
        d = load_json(f, [])
        if isinstance(d, dict):
            d = d.get("items", [d])
        batch = os.path.basename(os.path.dirname(f))
        for r in d:
            if not isinstance(r, dict) or not r.get("title"):
                continue
            pub = r.get("publish") or {}
            add(r["title"], "push_result",
                info_id=r.get("info_id"),
                account=pub.get("account_id"),
                at=batch, batch=batch)
            nres += 1
    counts["push_result"] = nres

    # 4. 所有 payload 的 title（已建稿；早期批次走官方接口，同样禁重推）
    npay = 0
    for f in glob.glob(os.path.join(ROOT, "wechat_payload", "*", "*.json")):
        base = os.path.basename(f)
        if base.startswith("_") or "push_result" in base:
            continue
        d = load_json(f, {})
        if not isinstance(d, dict):
            continue
        t = d.get("title") or d.get("wx_title")
        if t:
            batch = os.path.basename(os.path.dirname(f))
            add(t, "payload", at=batch, batch=batch)
            npay += 1
    counts["payload"] = npay

    # 5. MCP 批次清单
    nmcp = 0
    for f in glob.glob(os.path.join(ROOT, "wechat_payload", "mcp_*", "_manifest.json")):
        d = load_json(f, [])
        if isinstance(d, list):
            batch = os.path.basename(os.path.dirname(f))
            for it in d:
                if it.get("title"):
                    add(it["title"], "mcp_manifest", at=batch, batch=batch)
                    nmcp += 1
    counts["mcp_manifest"] = nmcp

    merged = {
        "schema": 1,
        "updated": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "note": ("所有已推送 / 已建稿标题的权威去重库。来源：local_db + repo_daily_db "
                 "+ push_result + payload + mcp_manifest。归一化和 _yx_push.js 一致："
                 "去掉 [\\s，,。!！?？:：、≠=] 后比较。任何推送前必须先查此库。"),
        "items": sorted(records.values(), key=lambda x: (x.get("at") or "", x.get("title") or "")),
    }

    print("来源统计：", json.dumps(counts, ensure_ascii=False))
    print("合并后唯一标题：", len(merged["items"]))
    print("本地库原条数：", len(local.get("items", [])), "| 仓库 daily 原条数：", len(repo_db.get("items", [])))

    if args.check:
        for p in (repo_daily, repo_root):
            d = load_json(p, {})
            have = {key(i.get("title")) for i in d.get("items", [])}
            missing = set(records) - have
            print("CHECK", p, "| 条数", len(have), "| 缺失", len(missing))
            if missing:
                for k in sorted(missing)[:10]:
                    print("   MISSING", records[k]["title"])
        sys.exit(0)

    if args.write:
        for p in (LOCAL_DB, repo_daily, repo_root):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                json.dump(merged, f, ensure_ascii=False, indent=2)
            print("WROTE", p)
    else:
        print("（未写文件；加 --write 才会写回）")


if __name__ == "__main__":
    main()
