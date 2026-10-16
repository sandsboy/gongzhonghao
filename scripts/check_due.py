# -*- coding: utf-8 -*-
"""周更幂等检查：判断「本周该不该跑」流水线。

设计目的（用户 2026-09-29 要求：每次打开就看是不是到了执行时间，是就执行）：
本地定时任务是「到点触发」，电脑关机/没开客户端就**错过且不补跑**。
本脚本把「该不该跑」的判断从调度器里剥离出来，做成可随时调用的幂等检查：
任何一次运行（定时任务、手动补跑、巡检任务）都先问它一次，
本周已经产出过就直接结束，绝不重复产出。

判定规则（以 config.json → account.schedule 为准，缺省每周一 08:30）：
  DONE     本周已经跑过（state.last_run_week == 本周）        → 退出码 1
  NOT_YET  还没到本周的执行时点                               → 退出码 2
  DUE      已过本周执行时点，且本周还没跑过（含关机错过的补跑）→ 退出码 0

用法:
  python scripts/check_due.py                                  # 人读输出
  python scripts/check_due.py --json                           # 机器可读
  python scripts/check_due.py --mark --articles 3 --stickers 3 # 标记本周已完成
  python scripts/check_due.py --mark --note "手动补跑"          # 只写备注
"""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, "config.json")
STATE = os.path.join(ROOT, "state", "weekly_state.json")

# ISO weekday：1=周一 … 7=周日
DEFAULT_SCHEDULE = {"weekday": 1, "hour": 8, "minute": 30}


def load_schedule():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception:
        return dict(DEFAULT_SCHEDULE)
    sch = (cfg.get("account", {}) or {}).get("schedule") or {}
    out = dict(DEFAULT_SCHEDULE)
    for k in ("weekday", "hour", "minute"):
        if k in sch:
            try:
                out[k] = int(sch[k])
            except (TypeError, ValueError):
                pass
    return out


def week_id(d):
    y, w, _ = d.isocalendar()
    return "%d-W%02d" % (y, w)


def target_of(now, sch):
    """本周的执行时点（本周一 + weekday 偏移 + 时:分）。"""
    monday = now.date() - timedelta(days=now.weekday())
    day = monday + timedelta(days=max(0, sch["weekday"] - 1))
    return datetime.combine(day, time(sch["hour"], sch["minute"]))


def next_target(now, sch):
    """下一次该跑的时点：本周已过则给下周同一时点。"""
    t = target_of(now, sch)
    return t if now < t else t + timedelta(days=7)


def load_state():
    if not os.path.exists(STATE):
        return {}
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(data):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mark", action="store_true", help="把本周标记为已跑")
    ap.add_argument("--articles", type=int, default=0, help="本次产出的长图文篇数")
    ap.add_argument("--stickers", type=int, default=0, help="本次产出的贴图篇数")
    ap.add_argument("--note", default="", help="备注（写进 state）")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    sch = load_schedule()
    now = datetime.now()
    wk = week_id(now.date())
    target = target_of(now, sch)
    state = load_state()

    if args.mark:
        state["last_run_week"] = wk
        state["last_run_at"] = now.strftime("%Y-%m-%d %H:%M:%S")
        state["articles"] = args.articles
        state["stickers"] = args.stickers
        if args.note:
            state["note"] = args.note
        save_state(state)
        print("已标记：本周 %s 完成（%s，长图文 %d 篇 / 贴图 %d 篇）"
              % (wk, state["last_run_at"], args.articles, args.stickers))
        print("下次该跑：%s" % (target + timedelta(days=7)).strftime("%Y-%m-%d %H:%M"))
        return 0

    if state.get("last_run_week") == wk:
        verdict, code = "DONE", 1
        reason = "本周 %s 已经跑过（%s）" % (wk, state.get("last_run_at", "?"))
    elif now < target:
        verdict, code = "NOT_YET", 2
        reason = "还没到本周执行时点 %s" % target.strftime("%Y-%m-%d %H:%M")
    else:
        verdict, code = "DUE", 0
        if state.get("last_run_week"):
            reason = "已过本周执行时点 %s，本周还没跑（上次：%s，%s）" % (
                target.strftime("%Y-%m-%d %H:%M"),
                state.get("last_run_week"), state.get("last_run_at", "?"))
        else:
            reason = "已过本周执行时点 %s，且无历史运行记录" % target.strftime("%Y-%m-%d %H:%M")

    payload = {
        "verdict": verdict,
        "week": wk,
        "now": now.strftime("%Y-%m-%d %H:%M:%S"),
        "target_this_week": target.strftime("%Y-%m-%d %H:%M"),
        "next_target": next_target(now, sch).strftime("%Y-%m-%d %H:%M"),
        "state": state,
        "reason": reason,
    }

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("周更检查：%s" % verdict)
        print("  本周：%s（执行时点 %s）" % (wk, payload["target_this_week"]))
        print("  现在：%s" % payload["now"])
        print("  判定：%s" % reason)
        print("  下次该跑：%s" % payload["next_target"])
        if verdict == "DUE":
            print("  → 现在就跑全流程；跑完执行：python scripts/check_due.py --mark "
                  "--articles <篇数> --stickers <篇数>")
        elif verdict == "DONE":
            print("  → 本周已产出，直接结束，不要重复跑。")
        else:
            print("  → 未到点，直接结束。")
    return code


if __name__ == "__main__":
    sys.exit(main())
