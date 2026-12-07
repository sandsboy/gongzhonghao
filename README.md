# 人民日报周更 · GitHub 成稿入库

> **⚠️ 当前生效的链路是 [`daily/`](daily/README.md) —— 每日 2 篇 · 独立封面 · 言序连接器自动推「测试」号草稿箱。**
> 本 README 及根目录其余内容描述的是 2026-10 月的**周更成稿入库**旧流水线与历史存档
> （GitHub Actions 生成 HTML / 贴图后入库、人工复制发布），已不再作为日常推稿链路。
> **换电脑要直接跑现在的自动推稿，请从 [`daily/README.md`](daily/README.md) 开始**：
> `git clone` → 装 Python/Node/Pillow → 授权言序连接器 → 建 WorkBuddy 自动化。
> 旧 `.github/workflows/*` 仅保留存档，不要用它推公众号草稿箱（出口 IP 白名单 40164 已弃用该通道）。
>
> **2026-12-05 全量同步**：`daily/` 已同步到最新规则（1100–1400 字 / 2 个文中广告位 /
> 六道质检 / 每篇低创十问 / 作者改「吃喝玩乐GOO」/ 去重库 196 篇），
> 用户级 skill 镜像在 [`docs/skills/`](docs/skills/README.md)，换电脑先看那里。
> **根目录的 `config.json`、`scripts/` 是旧周更存档，不要拿来跑当前链路**；唯一生效配置是 `daily/config.json`。

---

GitHub Actions **定时**跑一条流水线：从多源抓取素材 → 按**选题分（best_score）**挑最有流量潜力的题 → LLM 改写成稿 → 可选配图 → 渲染**可直接复制到公众号编辑器**的 HTML 与贴图图卡 → **自动 commit 到本仓库**。

**不做**远程推公众号草稿箱；你本地打开 HTML，Ctrl+A 复制粘贴即可发布。

---

## ⚠️ 动手前先读：流水线硬规则

**[`docs/流水线硬规则.md`](docs/流水线硬规则.md)** 是本流水线的唯一权威规则（模式区分、广告机制、
配图与水印、选题、合规红线、文风指纹）。**任何 AI 接手本仓库，先读它再改代码/出稿。**

四条最容易踩的：

0. **🔴 低创作度防线（2026-12-03 起、2026-12-05 加固，最高优先级）**：账号已被微信判「低创作度内容」5 篇。
   **任何新稿推送前必读 [`docs/skills/low-creation-guard/SKILL.md`](docs/skills/low-creation-guard/SKILL.md)**
   并跑 `check_creation_originality.py` → `check_low_creation_v3.py --check`（R1–R16 机械风险信号）
   → `low_creation_review.py prepare/fill/check`（十问语义复审，含⑩推流适配问）。**每篇必须过审，任一闸门退出码非 0 不许推**。
   核心：每篇至少一处可核验的增量信息、标题禁数字堆砌、素材用过不复用、
   段落长短不齐（段长 CV≥0.40）、`ending_style` 同批 ≥3 种避免全批同骨架。
   依据微信推荐运营规范 §5.3/§6/§7/§8/§9 + 运营规范 3.27，
   并吸收 GitHub 开源检测方法（xiangsi / lieflat-less-ai-tone / AIGC Detector Toolkit / AiSniff / dsh-style-detector）。
   这是账号健康度红线，优先级高于爆款标题公式。详见 [`docs/流水线硬规则.md`](docs/流水线硬规则.md) §8.8。
   2026-12-07 加固：新增五类推流友好选题（解决方案/省钱防坑/搜一搜长尾/时令养生/第一手实测，见 §8.9）、官方《推荐功能与内容创作指引》四真对齐，九问扩为十问。
1. **文章模式 ≠ 贴图模式**：文章模式是图文并茂的正常文章（`article_type=news`，每篇 3 张图），
   贴图模式才是整篇图片（`newspic`）。文章模式**绝不能**做成图片拼接的长图。
2. **广告由微信流量主自动插入正文，我们不手动插**；只有文字节点够
   （≥12 段 / **1100–1400 字** / ≤3 图 / 纯正文 ≥1100 字 / **2 个合规文中广告位**）的图文消息才插得进去。
   发布前必须跑 `python scripts/check_article_quality.py --date <date>` **和**
   `python scripts/check_ad_space.py --drafts <稿路径> --date <date>`（按段落累计校验前≥300/间距≥500/后≥300），
   **任一退出码非 0 就不许推**。微信在段落之间而非小节之后插广告，
   禁止把第二个插点放在最后一节之后（后面 0 字 = 插不进）。详见硬规则 §8.8。
3. **AI 配图右下角有「AI生成」水印**，`compress_images.py` 会自动裁掉底部 8.5%；已压缩的图用
   `strip_ai_watermark.py` 补裁，裁完要重渲染。

---

## 仓库里怎么看最新一期

| 路径 | 说明 |
|------|------|
| **[LATEST.md](LATEST.md)** | 最新一期索引（Actions 跑完自动更新） |
| `output/<日期>/index.html` | 文章模式目录，点进单篇 HTML 复制排版 |
| `output/<日期>/stickers/` | 贴图图卡（按序号上传公众号「图片消息」） |
| `output/<日期>/ad_slots.json` | 每篇的文字节点位置清单（适合插广告的位置，供人参考） |
| `drafts/<日期>.json` | 成稿结构化数据 |
| `data/seen_topics.json` | 跨周去重（避免重复选题） |

选题规则见 [`scripts/select_topics.py`](scripts/select_topics.py)：排除时政敏感词、按 `best_score` 降序、主栏「美食探店」优先，同一主题最多 2 篇。

爆款写法 Skill：[`docs/skills/viral-writing/SKILL.md`](docs/skills/viral-writing/SKILL.md)（结构五拍 + 开头三要素）· 标题 [`viral-title/SKILL.md`](docs/skills/viral-title/SKILL.md) · [`data/title_playbook.json`](data/title_playbook.json) · 手册 [`docs/爆款写法手册.md`](docs/爆款写法手册.md)。

---

## 配置 Secrets

**LLM（至少一套，否则只出候选清单）：**

| Secret | 说明 |
|--------|------|
| `LLM_API_BASE` / `LLM_API_KEY` / `LLM_MODEL` | OpenAI 兼容对话接口 |
| 或 `CURSOR_API_KEY` | Cursor Cloud Agents（异步，长文可能偏短） |

> GitHub Models（仅靠 `GITHUB_TOKEN`）在本仓库环境曾返回非 JSON，**不建议**作为唯一通道。

**可选：**

| Secret | 说明 |
|--------|------|
| `IMAGE_API_*` | 配图（OpenAI 兼容 `/images/generations`） |
| `CURSOR_API_KEY` | 已配且未配 `IMAGE_API_*` 时，自动用 Pollinations 出图 + 裁剪（Cursor 无图像 REST API） |
| `SMTP_*` / `MAIL_TO` | 跑完邮件摘要 |

---

## 手动触发

Actions → **「人民日报周更·成稿入库」** → Run workflow，可填 `run_date`。

默认定时：**每周一 08:30（北京时间）**（cron `30 0 * * 1` UTC）。

---

## 本地调试

```bash
pip install -r requirements.txt
python tests/mock_llm.py 8765   # 可选：假 LLM
SKIP_FETCH=1 RUN_DATE=2026-10-05 \
  LLM_API_BASE=http://127.0.0.1:8765/v1 LLM_API_KEY=x LLM_MODEL=mock \
  python scripts/pipeline.py
```

---

## 目录结构

```
.github/workflows/weekly.yml   # 定时成稿入库
scripts/pipeline.py            # 总编排
scripts/select_topics.py       # 高分选题
scripts/build_html.py          # 公众号可复制 HTML
scripts/build_stickers.py      # 贴图图卡
scripts/update_latest_index.py # 写 LATEST.md
config.json                    # 账号定位、栏目权重、排除词
output/<日期>/                   # 排版产物（入库）
drafts/                        # 成稿 JSON（入库）
```

---

## 说明

- 重合自检：与原文连续重合 ≥15 字会告警，建议发布前改稿。
- 历史 workflow `weekly-selfhosted.yml`、脚本 `wechat_draft_push.py` 等为**可选遗留**，主流程不再依赖。
