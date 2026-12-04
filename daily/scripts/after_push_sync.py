#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""推送后一键收口（用户 2026-12-04 硬规则）：回写去重库三处 + git 提交推送仓库。

【为什么必须跑】去重库不同步仓库，别的电脑 pull 不到已推记录，就会重复推送，
  用户还得手动去草稿箱删。所以每次推送批次的最后一步永远是这条命令。

用法：
  1) MCP 链路推送后（compose/publish 不写本地库），先补录再同步：
     python scripts/after_push_sync.py --add '[["标题","info_id"],...]' --batch 2026-12-04-b3
  2) 本机直连 _yx_push.js 推送后（已自动写本地库），只做合并+同步：
     python scripts/after_push_sync.py

流程：
  a) --add 有值时，把 (title, info_id) 补进三处去重库（本地 + 仓库根 + 仓库 daily）；
  b) 调 sync_pushed_articles.py --write 做五源并集合并（兜底捞漏记）；
  c) git fetch → add 两份库文件 → commit → push；无变化则跳过提交。
"""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.normpath(os.path.join(ROOT, "..", "..", "rmrb-picker-cloud"))
ACCOUNT_DEFAULT = "4020260929892700078802757632"

DB_PATHS = [
    os.path.join(ROOT, "data", "pushed_articles.json"),
    os.path.join(REPO, "data", "pushed_articles.json"),
    os.path.join(REPO, "daily", "data", "pushed_articles.json"),
]


def norm_title(t):
    return re.sub(r"[\s，,。!！?？:：、≠=]", "", str(t or ""))


def add_entries(items, batch, account):
    """把新条目补进三处去重库。items = [[title, info_id], ...]"""
    now = datetime.now().isoformat(timespec="seconds")
    added_total = 0
    for p in DB_PATHS:
        d = json.load(open(p, encoding="utf-8"))
        exist = {norm_title(x.get("title")) for x in d.get("items", [])}
        added = 0
        for title, info_id in items:
            if norm_title(title) in exist:
                continue
            d["items"].append({
                "title": title,
                "account": account,
                "info_id": info_id or "",
                "at": now,
                "batch": batch,
                "sources": ["mcp_publish", "after_push_sync"],
            })
            exist.add(norm_title(title))
            added += 1
        d["updated"] = now
        json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        tag = "local" if "rmrb-picker" not in p else os.path.basename(os.path.dirname(os.path.dirname(p)))
        print(f"  {tag}: +{added} -> {len(d['items'])} 条")
        added_total += added
    return added_total


def run_git(args, cwd=REPO):
    r = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def git_sync():
    # fetch 远端，避免直接 push 被拒
    code, out = run_git(["fetch", "origin", "main"])
    print("fetch:", (out.strip().splitlines() or ["(up to date)"])[-1])
    code, out = run_git(["status", "--porcelain", "--",
                         "data/pushed_articles.json", "daily/data/pushed_articles.json"])
    changed = [l for l in out.strip().splitlines() if l.strip()]
    if not changed:
        print("两份去重库无变化，跳过提交。")
        return
    run_git(["add", "data/pushed_articles.json", "daily/data/pushed_articles.json"])
    code, out = run_git(["commit", "-m",
                         f"去重库收口: 推送批次记录回写({datetime.now().strftime('%Y-%m-%d %H:%M')})"])
    print("commit:", out.strip().splitlines()[0] if out.strip() else "(empty)")
    code, out = run_git(["push", "origin", "main"])
    tail = [l for l in out.strip().splitlines() if l.strip()]
    print("push:", tail[-1] if tail else "(no output)")
    if "rejected" in out or "!" in out:
        print("!! push 可能失败，请手动检查 git 状态")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--add", default="",
                    help='JSON 数组字符串 [["标题","info_id"],...]，MCP 推送后补录用')
    ap.add_argument("--batch", default=datetime.now().strftime("%Y-%m-%d") + "-push",
                    help="批次标记，默认当天日期")
    ap.add_argument("--account", default=ACCOUNT_DEFAULT)
    args = ap.parse_args()

    if args.add:
        items = json.loads(args.add)
        if not isinstance(items, list) or (items and not isinstance(items[0], (list, tuple))):
            raise SystemExit("--add 需要 JSON 数组，如 [[\"标题\",\"info_id\"],...]")
        print(f"[1/3] 补录 {len(items)} 条 -> batch={args.batch}")
        add_entries([tuple(x) for x in items], args.batch, args.account)
    else:
        print("[1/3] 无 --add，跳过补录")

    print("[2/3] 五源并集合并（sync_pushed_articles.py --write）")
    sync = os.path.join(ROOT, "scripts", "sync_pushed_articles.py")
    r = subprocess.run([sys.executable, sync, "--write"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    print((r.stdout or "").strip() or "(no output)")
    if r.returncode != 0:
        print("!! 合并脚本失败：", (r.stderr or "")[:300])
        sys.exit(1)

    print("[3/3] git 提交推送仓库")
    git_sync()
    print("收口完成。")


if __name__ == "__main__":
    main()
