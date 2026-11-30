# 爆款标题 Skill（吃喝玩乐 GOO）

> 成稿结构、开头五拍、发布后注意 → 见 **[viral-writing/SKILL.md](../viral-writing/SKILL.md)**。

供改写 Agent、言序推送前润色、或人工审稿时使用。**只模仿写法，不抄袭原文。**

## 目标

- 提升 `wx_title` / `title` / `subtitle` 的点击欲：具体数字、地域、反差、设问。
- **补充公式（2026-10-26）**：**人群 + 痛点 + 数字 + 结果** —— 标题两任务：让人看懂、让人想点；忌文艺腔。
- 持续从**本仓库候选池**归纳抽象技法，写入 [`data/title_playbook.json`](../../../data/title_playbook.json)。
- 合规：成稿标题与人民日报等**素材标题**连续相同字符 **< 10**；正文与素材连续相同 **< 15**（见 `rewrite.py`）。

## 数据从哪来

| 文件 | 作用 |
|------|------|
| `data/title_playbook.json` | 槽位模板 `patterns`、本号 `own_hits`（可选登记） |
| `candidates_merged/<日期>.json` | harvest 只读标题列表，**不写入 playbook 原文** |
| `output/<日期>/selection.json` | 本期实际选题与 `best_score` |
| `drafts/<日期>.json` | 成稿 `title` / `wx_title` / `subtitle` |

## 流水线中的位置

1. 合并候选 → **`title_playbook.py --harvest <日期>`**（Actions 自动，失败不阻断）
2. **`rewrite.py`** 注入 playbook + 成稿后 **`refine_titles`** 二次润色标题
3. 配图 → HTML → 入库

## 手动命令

```bash
# 看当前注入 LLM 的 playbook 文本
python scripts/title_playbook.py --show

# 单独补一轮学习（需 LLM / CURSOR_API_KEY）
python scripts/title_playbook.py --harvest 2026-10-16

# 某篇推送后数据好，登记「结构」而非抄别家标题
python scripts/title_playbook.py --record "30分钟快走，银发族筑健康防线" "知识大学"
```

## 给其他 AI（言序 / 本机）的指令片段

```
读仓库 data/title_playbook.json 与 drafts/<日期>.json。
推送顺序见 LATEST.md；标题以 drafts 内 wx_title 为准，勿改用素材原标题。
若需改标题：只改修辞，与 source.title 连续相同 <10 字，与正文素材 <15 字重合。
参考 patterns 里的 template 槽位，禁止复制候选池或他人公众号整句标题。
```

## 侵权红线（必须遵守）

1. **不转载**素材正文；标题也不连续抄 10 字以上。
2. harvest 只保存 **template 槽位**，不保存 `forbidden_verbatim` 以外的他人整句（脚本不自动写 forbidden 列表，靠 LLM 指令约束）。
3. 政策、领导人、社论类素材：本仓库 `select_topics` 已排除，不改写。

## 迭代建议

- 公众号后台有打开率/分享数据后，用 `--record` 把**本号**高表现标题的结构记入 `own_hits`。
- 调 `config.json` → `voice.title_formula` 与 playbook 保持一致，避免两套口径。
