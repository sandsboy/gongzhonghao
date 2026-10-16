# 人民日报周更 · GitHub 成稿入库

GitHub Actions **定时**跑一条流水线：从多源抓取素材 → 按**选题分（best_score）**挑最有流量潜力的题 → LLM 改写成稿 → 可选配图 → 渲染**可直接复制到公众号编辑器**的 HTML 与贴图图卡 → **自动 commit 到本仓库**。

**不做**远程推公众号草稿箱；你本地打开 HTML，Ctrl+A 复制粘贴即可发布。

---

## 仓库里怎么看最新一期

| 路径 | 说明 |
|------|------|
| **[LATEST.md](LATEST.md)** | 最新一期索引（Actions 跑完自动更新） |
| `output/<日期>/index.html` | 长图文目录，点进单篇 HTML 复制排版 |
| `output/<日期>/stickers/` | 贴图图卡（按序号上传公众号「图片消息」） |
| `drafts/<日期>.json` | 成稿结构化数据 |
| `data/seen_topics.json` | 跨周去重（避免重复选题） |

选题规则见 [`scripts/select_topics.py`](scripts/select_topics.py)：排除时政敏感词、按 `best_score` 降序、主栏「美食探店」优先，同一主题最多 2 篇。

爆款标题持续学习：[`docs/skills/viral-title/SKILL.md`](docs/skills/viral-title/SKILL.md) · 数据 [`data/title_playbook.json`](data/title_playbook.json)（只存抽象技法，不存他人整句标题；标题与素材连续相同 &lt;10 字）。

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
