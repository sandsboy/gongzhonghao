# -*- coding: utf-8 -*-
"""生成"言序友好稿"：保留md实质内容，把关键句标成引用金句(>)、并列信息标成列表(-)，
让言序导入时正确识别 quote/list/heading2 块类型，自动套用其内置引用卡/列表卡样式。

言序块识别实测：#→intro, ##→heading2, >→quote, -→list, 普通段→paragraph
"""
import os, re

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "knowledge_univ")

# 每篇：把指定"整段"变成引用金句块；把指定段拆成列表
# 用段落的首若干字做锚点精确匹配
CONFIG = {
    "1_腊八粥.md": {
        "quote": [
            "日子一固定，“腊”才从一场祭祀",
            "我更愿意把“八”当丰盛讲",
            "我倒觉得，非遗归非遗",
        ],
        "list": {
            "真要问哪八样，答案从来不统一": [
                "北方多用小米、红枣，煮得稠",
                "江南有人加莲子、桂圆，图个清甜",
                "四川一些地方做咸口，搁肉和菜",
                "闽粤靠海，有人往粥里丢干贝、蚝豉",
            ],
        },
    },
    "2_数九消寒图.md": {
        "quote": [
            "我倒觉得，真正管用的不是阴阳道理",
            "消寒图聪明就聪明在",
            "数九数的是天，数的是耐心",
        ],
        "list": {
            "归纳起来大概三类：梅花、图案、文字": [
                "梅花图：一枝八十一朵，每天涂红一瓣",
                "图案图：如铜钱图，比文人样式更接地气",
                "文字图：挑九个各九划的字，每天描一划",
            ],
        },
    },
}

def convert(src_text, cfg):
    lines = src_text.splitlines()
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        # 段内换行属于同一段：言序把连续非空行当一个paragraph。逐行处理即可。
        stripped = line.strip()
        matched = False
        # 引用：整段命中
        for anchor in cfg.get("quote", []):
            if stripped.startswith(anchor):
                out.append("> " + stripped)
                matched = True; break
        if matched:
            i += 1; continue
        # 列表：命中段 → 用给定列表项替换
        for anchor, items in cfg.get("list", {}).items():
            if stripped.startswith(anchor):
                out.append(anchor.rstrip("。") + "：")
                for it in items:
                    out.append("- " + it)
                matched = True; break
        if matched:
            i += 1; continue
        out.append(line)
        i += 1
    return "\n".join(out)

def main():
    for fn, cfg in CONFIG.items():
        src = os.path.join(BASE, fn)
        if not os.path.exists(src):
            print("跳过（不存在）", fn); continue
        txt = open(src, encoding="utf-8").read()
        dst = os.path.join(BASE, fn.replace(".md", "_言序友好.md"))
        result = convert(txt, cfg)
        open(dst, "w", encoding="utf-8").write(result)
        # 统计块类型
        q = sum(1 for l in result.splitlines() if l.startswith("> "))
        li = sum(1 for l in result.splitlines() if l.startswith("- "))
        h2 = sum(1 for l in result.splitlines() if l.startswith("## "))
        print(f"{fn} → {os.path.basename(dst)} | 引用金句{q} 列表项{li} 章节{h2}")

if __name__ == "__main__":
    main()
