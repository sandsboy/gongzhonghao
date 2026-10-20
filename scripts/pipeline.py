# -*- coding: utf-8 -*-
"""
云端流水线总入口：抓取 → 合并 → 选题 → 改写 → 配图 → 渲染 → 出产物清单。

GitHub Actions 定时任务：抓取高分选题 → 改写 → 配图 → 排版 HTML/图卡 → 回写仓库。
人工发布：打开 output/<日期>/ 下 HTML，全选复制到公众号编辑器即可。

每一步都容错：单源抓取失败不影响其它源；没有 LLM 通道就只出候选清单（降级不假成功）。
"""
import datetime
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import llm  # noqa: E402
import image_gen  # noqa: E402
import select_topics  # noqa: E402

DAILY_SOURCES = ["rmrb", "jkb", "kp", "wx"]     # 逐天抓（按 --date）
WINDOW_SOURCES = ["ct"]                          # 自带窗口参数，一次抓 8 天
WINDOW_DAYS = 8
MAX_BACKFILL = 7                                 # 最多往前补 7 天

LOG_LINES = []


def log(msg):
    print(msg, flush=True)
    LOG_LINES.append(str(msg))


def run(args, timeout=900):
    """跑一个脚本，返回 (ok, 输出尾部)。失败不抛异常。"""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    cmd = [sys.executable] + args
    try:
        p = subprocess.run(cmd, cwd=ROOT, env=env, timeout=timeout,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = p.stdout.decode("utf-8", "replace")
        ok = (p.returncode == 0)
        return ok, out
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT after %ss" % timeout
    except Exception as e:
        return False, "%s: %s" % (type(e).__name__, e)


def step(tag, args, timeout=900, tail=6):
    ok, out = run(args, timeout=timeout)
    lines = [l for l in out.splitlines() if l.strip()]
    for l in lines[-tail:]:
        log("    | " + l[:160])
    log("%s %s：%s" % ("✓" if ok else "✗", tag, args[0].split("/")[-1]))
    return ok


def merge_count(date):
    p = os.path.join(ROOT, "candidates_merged", "%s.json" % date)
    if not os.path.exists(p):
        return 0
    try:
        return json.load(open(p, encoding="utf-8")).get("total", 0)
    except Exception:
        return 0


def selection_ready(date):
    p = os.path.join(ROOT, "output", date, "selection.json")
    if not os.path.exists(p):
        return 0, 0
    try:
        d = json.load(open(p, encoding="utf-8"))
        return len(d.get("articles", [])), len(d.get("stickers", []))
    except Exception:
        return 0, 0


def fetch_loop(base, date, want_articles, want_stickers):
    """先抓当天，选题凑不满就按天往前补（最多 MAX_BACKFILL 天）。返回失败清单。"""
    fail = []
    for k in range(MAX_BACKFILL + 1):
        d = (base - datetime.timedelta(days=k)).strftime("%Y-%m-%d")
        for s in DAILY_SOURCES:
            ok, _ = run(["scripts/%s_fetch.py" % s, "--date", d], timeout=600)
            if not ok:
                fail.append("%s@%s" % (s, d))
        if k == 0:
            for s in WINDOW_SOURCES:
                ok, _ = run(["scripts/%s_fetch.py" % s, "--date", date,
                             "--days", str(WINDOW_DAYS)], timeout=600)
                if not ok:
                    fail.append(s)
        step("合并候选", ["scripts/merge_candidates.py", "--date", date,
                          "--days", str(WINDOW_DAYS)], timeout=300, tail=2)
        step("选题", ["scripts/select_topics.py", "--date", date,
                      "--articles", str(want_articles),
                      "--stickers", str(want_stickers)], timeout=120, tail=8)
        na, ns = selection_ready(date)
        log("    → 第 %d 轮（抓到 %s）：候选 %s 条，选题 %s+%s"
            % (k + 1, d, merge_count(date), na, ns))
        if na >= want_articles and ns >= want_stickers:
            break
    return fail


def main():
    date = os.environ.get("RUN_DATE") or datetime.date.today().strftime("%Y-%m-%d")
    want_articles = int(os.environ.get("WANT_ARTICLES", "3"))
    want_stickers = int(os.environ.get("WANT_STICKERS", "3"))
    degraded = []

    log("=" * 60)
    log("人民日报周更 · 云端流水线 | 运行日期 %s" % date)
    log("=" * 60)

    base = datetime.date.fromisoformat(date)

    # ---- 1. 抓取 ----
    # SKIP_FETCH=1 时跳过抓取与合并，直接用已有的 candidates_merged/<日期>.json
    # （本地复现/调试用；云端不设这个变量）
    if os.environ.get("SKIP_FETCH") == "1":
        log("\n[1/7] 抓取：SKIP_FETCH=1，复用已有候选")
        step("选题", ["scripts/select_topics.py", "--date", date,
                      "--articles", str(want_articles),
                      "--stickers", str(want_stickers)], timeout=120, tail=8)
        fetch_fail = []
    else:
        log("\n[1/7] 抓取（五源，窗口 = 当天 + 前 7 天，达标即停）")
        fetch_fail = fetch_loop(base, date, want_articles, want_stickers)
    if fetch_fail:
        degraded.append("部分抓取失败（不影响其它源）：" + ", ".join(fetch_fail[:8]))

    na, ns = selection_ready(date)
    if na == 0 and ns == 0:
        log("\n!! 没有任何选题，流水线终止（请检查源站可达性）")
        write_manifest(date, 0, 0, 0, True, None, degraded + ["无选题"])
        return 1
    if na < want_articles or ns < want_stickers:
        degraded.append("素材凑不满：长图文 %s/%s，贴图 %s/%s（按规则少写，不硬凑）"
                        % (na, want_articles, ns, want_stickers))

    step("标题技法学习", ["scripts/title_playbook.py", "--harvest", date], timeout=180, tail=3)

    # ---- 2. 改写 ----
    log("\n[2/7] 改写（LLM）")
    channel = llm.pick_channel()
    if not channel:
        degraded.append("未配置 LLM 通道，未改写（只出候选清单，供本机改写）")
        log("    !! 无 LLM 通道：LLM_API_BASE+LLM_API_KEY / CURSOR_API_KEY / GITHUB_TOKEN")
        write_manifest(date, na, ns, 0, True, None, degraded)
        write_summary(date, na, ns, 0, 0, degraded)
        return 0
    log("    通道：%s / %s" % (channel[0], channel[3]))
    ok, out = run(["scripts/rewrite.py", "--date", date], timeout=1800)
    log("    改写 %s" % ("完成" if ok else "失败"))
    if not ok:
        degraded.append("改写步骤失败")

    n_art = count_articles(os.path.join(ROOT, "drafts", "%s.json" % date))
    n_stk = count_articles(os.path.join(ROOT, "drafts", "%s-stickers.json" % date))
    # 关键：run() 会吞掉子进程输出，零产出时必须回显，否则失败原因完全不可见
    if not ok or (n_art == 0 and n_stk == 0):
        lines = [l for l in out.splitlines() if l.strip()]
        log("    ---- rewrite.py 输出尾部（最多 25 行）----")
        for l in lines[-25:]:
            log("    | " + l[:200])
        log("    ------------------------------------------")
    if n_art == 0 and n_stk == 0:
        degraded.append("改写后无成稿")
        write_manifest(date, na, ns, 0, True,
                       {"name": channel[0], "model": channel[3]}, degraded)
        write_summary(date, na, ns, 0, 0, degraded)
        return 0

    # ---- 3. 配图（可选）----
    log("\n[3/7] 配图（可选，未配则标记待本机补图）")
    cfg = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
    n_img = 0
    if image_gen.pick_channel():
        n_img = image_gen.run_for_drafts(date, cfg, bg_per_article=3)
        log("    生成 %s 张图" % n_img)
    else:
        degraded.append("未配置配图（IMAGE_API_* 或 CURSOR_API_KEY 自动 Pollinations）")
        log("    !! 无配图通道，跳过")

    if n_img:
        step("压缩图片", ["scripts/compress_images.py", "--date", date], timeout=900, tail=3)

    # ---- 4. 渲染 ----
    log("\n[4/7] 渲染")
    if n_art:
        step("长图文 HTML", ["scripts/build_html.py",
                             "--drafts", "drafts/%s.json" % date], timeout=300, tail=3)
    if n_stk:
        step("贴图图卡", ["scripts/build_stickers.py",
                          "--drafts", "drafts/%s-stickers.json" % date], timeout=900, tail=3)

    # ---- 5. 重叠自检（不通过只告警，产物照出）----
    log("\n[5/7] 重合自检")
    ok, out = run(["scripts/_overlap_check.py", "--date", date], timeout=300)
    log("    " + ("PASS" if ok else "FAIL：存在 ≥15 字连续重合，发布前建议改稿"))
    if not ok:
        degraded.append("重合自检未通过（发布前建议改稿）")

    # ---- 5b. 文章模式质量闸门（决定这篇能不能被微信自动插广告，用户 2026-10-19）----
    if n_art:
        log("\n[5b/7] 文章模式质量闸门（文字为主，广告自动插入的前提）")
        ok, out = run(["scripts/check_article_quality.py", "--date", date], timeout=300)
        log("    " + ("PASS：均为图文并茂的图文消息(news)" if ok else "FAIL：有图片拼接/字数段落不达标，见输出"))
        if not ok:
            degraded.append("质量闸门未通过（文章模式不是文字为主的图文消息，微信自动插广告不会生效）")

    # ---- 6. 去重回写 ----
    log("\n[6/7] 回写去重历史")
    try:
        seen = select_topics.load_seen()
        sel = json.load(open(os.path.join(ROOT, "output", date, "selection.json"),
                             encoding="utf-8"))
        for key in ("articles", "stickers"):
            for c in sel.get(key, []):
                if c.get("url"):
                    seen.setdefault("urls", []).append(c["url"])
                if c.get("title"):
                    seen.setdefault("titles", []).append(c["title"])
        select_topics.save_seen(seen)
        log("    seen_topics 累计 %s 条" % len(seen.get("urls", [])))
    except Exception as e:
        log("    回写失败：%s" % e)

    # ---- 7. 产物清单 + 仓库索引 ----
    log("\n[7/7] 写产物清单与 LATEST.md")
    needs_images = (n_img == 0)
    write_manifest(date, n_art, n_stk, n_img, needs_images,
                   {"name": channel[0], "model": channel[3]}, degraded)
    write_summary(date, n_art, n_stk, n_img, merge_count(date), degraded)
    step("更新 LATEST.md", ["scripts/update_latest_index.py", "--date", date], timeout=60, tail=2)
    log("\n完成：长图文 %s 篇 + 贴图 %s 篇，图片 %s 张" % (n_art, n_stk, n_img))
    if degraded:
        log("降级说明：")
        for d in degraded:
            log("  - " + d)
    return 0


def count_articles(path):
    if not os.path.exists(path):
        return 0
    try:
        return len(json.load(open(path, encoding="utf-8")).get("articles", []))
    except Exception:
        return 0


def write_manifest(date, n_art, n_stk, n_img, needs_images, llm_info, degraded):
    outdir = os.path.join(ROOT, "output", date)
    os.makedirs(outdir, exist_ok=True)
    m = {
        "date": date,
        "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "articles": n_art,
        "stickers": n_stk,
        "images": n_img,
        "needs_images": needs_images,
        "llm": llm_info,
        "degraded": degraded,
        "artifacts": {
            "html_index": "output/%s/index.html" % date,
            "stickers_index": "output/%s/stickers/index.html" % date,
            "drafts": ["drafts/%s.json" % date, "drafts/%s-stickers.json" % date],
        },
    }
    p = os.path.join(outdir, "manifest.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(m, fh, ensure_ascii=False, indent=2)
    log("    清单 → %s" % p)


def write_summary(date, n_art, n_stk, n_img, n_cand, degraded):
    outdir = os.path.join(ROOT, "output", date)
    os.makedirs(outdir, exist_ok=True)
    lines = [
        "人民日报周更 · 云端产出 %s" % date,
        "",
        "长图文 %s 篇 ｜ 贴图 %s 篇 ｜ 配图 %s 张 ｜ 候选 %s 条" % (n_art, n_stk, n_img, n_cand),
    ]
    for name, is_stk in (("%s.json" % date, False), ("%s-stickers.json" % date, True)):
        p = os.path.join(ROOT, "drafts", name)
        if not os.path.exists(p):
            continue
        try:
            doc = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        lines.append("")
        lines.append("【%s】" % ("贴图稿" if is_stk else "长图文"))
        for a in doc.get("articles", []):
            lines.append("  · [%s] %s" % (a.get("theme", ""), a.get("title", "")))
    if degraded:
        lines.append("")
        lines.append("【备注】")
        for d in degraded:
            lines.append("  - " + d)
    lines.append("")
    lines.append("复制发布：仓库根目录 LATEST.md → output/%s/ 下各篇 HTML。" % date)
    txt = "\n".join(lines)
    with open(os.path.join(outdir, "run_summary.txt"), "w", encoding="utf-8") as fh:
        fh.write(txt)
    with open(os.path.join(ROOT, "run_summary.txt"), "w", encoding="utf-8") as fh:
        fh.write(txt)


if __name__ == "__main__":
    sys.exit(main())
