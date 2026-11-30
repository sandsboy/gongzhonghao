#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
bootstrap.py — 新电脑拉取仓库后的环境自检（只读，不改任何文件、不推送）。

    python bootstrap.py           # 检查并给修复建议
    python bootstrap.py --strict  # 有缺失时退出码 1，可用于 CI/自动化前置

检查项：Python / Node / Pillow / 中文字体 / 言序连接器凭据 / 目录结构 /
config.json 推送目标 / 去重库。凭据只检查「存在」，绝不读取或打印 token 内容。
"""
import argparse
import io
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
OK, MISS, WARN = [], [], []


def ok(msg):
    OK.append(msg)


def miss(msg, fix):
    MISS.append((msg, fix))


def warn(msg, fix=""):
    WARN.append((msg, fix))


def check_python():
    v = sys.version_info
    if v >= (3, 9):
        ok("Python %d.%d.%d" % (v.major, v.minor, v.micro))
    else:
        miss("Python 版本过低（%d.%d）" % (v.major, v.minor), "安装 Python 3.10+")


def check_node():
    exe = shutil.which("node")
    if not exe:
        miss("未找到 node", "安装 Node.js 18+（言序脚本依赖）")
        return
    try:
        out = subprocess.check_output([exe, "--version"], stderr=subprocess.STDOUT,
                                      timeout=10).decode().strip()
        major = int(out.lstrip("v").split(".")[0])
        if major >= 18:
            ok("Node %s" % out)
        else:
            miss("Node 版本过低 %s" % out, "升级到 Node 18+（需内置 fetch）")
    except Exception as e:
        warn("node --version 调用失败：%s" % e)


def check_pillow():
    try:
        import PIL  # noqa
        ok("Pillow %s" % getattr(PIL, "__version__", "?"))
    except ImportError:
        miss("未安装 Pillow", "python -m pip install Pillow")


def check_font():
    try:
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from make_covers import font  # noqa
        f = font(20)
        if type(f).__name__ == "FreeTypeFont":
            ok("中文字体可用")
        else:
            warn("没找到中文字体，封面会显示方块",
                 "设置 RMRB_FONT_BOLD=/path/to/中文.ttf 或安装 Noto Sans CJK")
    except Exception as e:
        warn("字体检查跳过：%s" % e)


def check_yanxu_cred():
    """只判断凭据文件与密钥文件是否存在，不解密、不输出任何 token。"""
    base = os.path.join(os.path.expanduser("~"), ".workbuddy", "connectors")
    if not os.path.isdir(base):
        miss("未找到 WorkBuddy 连接器目录", "安装 WorkBuddy 并授权「言序」连接器")
        return
    found = False
    for u in os.listdir(base):
        d = os.path.join(base, u)
        f = os.path.join(d, ".credentials.v3.json")
        if not os.path.isfile(f):
            continue
        try:
            j = json.load(io.open(f, encoding="utf-8"))
        except Exception:
            continue
        if any(k.lower().startswith("yanxu") for k in (j.get("mcpOAuth") or {})):
            found = True
            if not os.path.isfile(os.path.join(d, ".master.key")):
                miss("言序凭据存在但缺 .master.key", "重新授权言序连接器")
            break
    if found:
        ok("言序连接器凭据已就绪（未读取内容）")
    else:
        miss("未找到言序连接器凭据",
             "在 WorkBuddy 左下角连接器里授权「言序」，并确认已绑定公众号「测试」")


def check_files():
    need = [
        "config.json", "docs/写作与交付规范-V2.md", "docs/流水线硬规则.md",
        "scripts/daily_guard.py", "scripts/check_shuorenhua.py",
        "scripts/make_covers.py", "scripts/_yx.js", "scripts/_yx_push.js",
        "scripts/build_yanxu_payload.py", "skills/shuorenhua/SKILL.md",
        "templates/sample_2articles.json", "automation/prompt.md",
    ]
    absent = [p for p in need if not os.path.exists(os.path.join(ROOT, p))]
    if absent:
        miss("缺文件：%s" % "、".join(absent), "重新 git pull 或检查 clone 是否完整")
    else:
        ok("关键配置/脚本/skill/样例齐全（%d 项）" % len(need))


def check_config():
    p = os.path.join(ROOT, "config.json")
    if not os.path.exists(p):
        return
    try:
        c = json.load(io.open(p, encoding="utf-8"))
        pub = c.get("publish") or {}
        if (pub.get("channel") == "yanxu" and pub.get("account_name") == "测试"
                and pub.get("mode") == "draft_only"):
            ok("推送目标：言序 →「测试」→ 草稿箱（blackgold）")
        else:
            warn("config.json → publish 与预期不一致，请核对", "以 daily/README.md 为准")
    except Exception as e:
        miss("config.json 解析失败：%s" % e, "检查 JSON 格式")


def check_dedup():
    for f in ("data/used_topics.json", "data/pushed_articles.json"):
        p = os.path.join(ROOT, f)
        if not os.path.exists(p):
            miss("缺去重库 %s" % f, "从仓库恢复，不要空库运行（会重复推历史选题）")
            continue
        try:
            j = json.load(io.open(p, encoding="utf-8"))
            items = j.get("items", j) if isinstance(j, dict) else j
            ok("%s：%d 条" % (os.path.basename(f), len(items)))
        except Exception as e:
            miss("%s 解析失败：%s" % (f, e), "检查 JSON 格式")


def check_state():
    p = os.path.join(ROOT, "state", "daily_state.json")
    if not os.path.exists(p):
        ok("每日状态未初始化（首次运行会自动创建）")
        return
    try:
        j = json.load(io.open(p, encoding="utf-8"))
        dates = j.get("history", {}) if isinstance(j, dict) else {}
        warn("state/daily_state.json 已有历史记录：%s" % list(dates)[-3:],
             "若希望本机当天立刻补跑，执行 python scripts/daily_guard.py reset --date <今天>")
    except Exception:
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()

    check_python()
    check_node()
    check_pillow()
    check_font()
    check_yanxu_cred()
    check_files()
    check_config()
    check_dedup()
    check_state()

    print("=" * 62)
    print("每日 2 篇流水线 · 环境自检   ROOT = %s" % ROOT)
    print("=" * 62)
    for x in OK:
        print("  [OK]   " + x)
    for m, fix in WARN:
        print("  [WARN] " + m + (("\n          → " + fix) if fix else ""))
    for m, fix in MISS:
        print("  [MISS] " + m + "\n          → " + fix)
    print("-" * 62)
    if MISS:
        print("结论：还不能跑，按上面 [MISS] 逐项补齐后再执行 python bootstrap.py")
    elif WARN:
        print("结论：可以跑（有非阻断提示）。继续看 daily/README.md 建自动化。")
    else:
        print("结论：环境齐全，可以跑。继续看 daily/README.md 建自动化。")
    return 1 if (MISS or (args.strict and WARN)) else 0


if __name__ == "__main__":
    sys.exit(main())
