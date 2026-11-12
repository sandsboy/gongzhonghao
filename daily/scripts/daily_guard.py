# -*- coding: utf-8 -*-
"""每日推稿幂等闸门（2026-11-11 新增）

用途：自动化每次被唤起时先问一句「今天推过了吗」，推过就直接退出，
没推过才跑完整链路。这样软件一打开、调度器恢复，就会自动检测并补跑，
不需要用户喊，也不会重复推。

状态文件：state/daily_state.json（按日期存 history）

用法：
  python scripts/daily_guard.py check  --date 2026-11-11
      DONE / RUNNING  -> 退出码 0，本次应直接结束
      DUE / STALE     -> 退出码 10，本次应执行
  python scripts/daily_guard.py begin  --date 2026-11-11          # 占坑，防并发
  python scripts/daily_guard.py done   --date 2026-11-11 --count 2 --ids "id1,id2"
  python scripts/daily_guard.py reset  --date 2026-11-11          # 人工强制重跑
  python scripts/daily_guard.py status                            # 看最近 7 天

running 超过 90 分钟视为僵死锁（上次跑到一半崩了），check 返回 STALE 允许重跑。
"""
import argparse
import json
import os
from datetime import date, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "state", "daily_state.json")
STALE_MIN = 90


def load():
    if not os.path.exists(STATE):
        return {"schema": 1, "history": {}}
    try:
        with open(STATE, encoding="utf-8") as f:
            d = json.load(f)
            d.setdefault("history", {})
            return d
    except Exception:
        return {"schema": 1, "history": {}}


def save(d):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    tmp = STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE)


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["check", "begin", "done", "reset", "status"])
    ap.add_argument("--date", default=date.today().isoformat())
    ap.add_argument("--count", type=int, default=0)
    ap.add_argument("--ids", default="")
    ap.add_argument("--note", default="")
    a = ap.parse_args()

    d = load()
    h = d.setdefault("history", {})
    rec = h.get(a.date, {})
    st = rec.get("status")

    if a.action == "check":
        if st == "done":
            print("DONE %s count=%s at=%s" % (a.date, rec.get("count"), rec.get("finished_at")))
            return 0
        if st == "running":
            try:
                t = datetime.strptime(rec.get("started_at", ""), "%Y-%m-%d %H:%M:%S")
                age = (datetime.now() - t).total_seconds() / 60
            except Exception:
                age = STALE_MIN + 1
            if age < STALE_MIN:
                print("RUNNING %s started=%s age=%.0fmin -> 跳过" % (a.date, rec.get("started_at"), age))
                return 0
            print("STALE %s age=%.0fmin -> 允许重跑" % (a.date, age))
            return 10
        print("DUE %s（今天还没执行，需要立即补跑）" % a.date)
        return 10

    if a.action == "begin":
        if st == "done":
            print("BLOCKED %s 已 done，先用 reset 才能重跑" % a.date)
            return 1
        h[a.date] = {"status": "running", "started_at": now(), "note": a.note}
        d["updated"] = now()
        save(d)
        print("BEGIN %s" % a.date)
        return 0

    if a.action == "done":
        h[a.date] = {
            "status": "done",
            "started_at": rec.get("started_at", now()),
            "finished_at": now(),
            "count": a.count or rec.get("count", 0),
            "info_ids": [x for x in a.ids.split(",") if x] or rec.get("info_ids", []),
            "note": a.note or rec.get("note", ""),
        }
        d["updated"] = now()
        save(d)
        print("DONE %s count=%s" % (a.date, h[a.date]["count"]))
        return 0

    if a.action == "reset":
        h.pop(a.date, None)
        d["updated"] = now()
        save(d)
        print("RESET %s" % a.date)
        return 0

    if a.action == "status":
        for k in sorted(h.keys())[-7:]:
            r = h[k]
            print("%s  %-8s count=%-3s %s" % (k, r.get("status"), r.get("count", "-"), r.get("finished_at", r.get("started_at", ""))))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
