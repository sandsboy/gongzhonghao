# 人民日报周更 · 云端备料

把「人民日报周更选题 → 公众号成稿」里**不依赖本机**的那一段搬到 GitHub Actions：
抓取 → 选题 → 改写 → 配图 → 渲染，每周一自动跑一次，产物发邮件 + 存构件。

最后一步**推公众号草稿仍然回本机**，原因有两个，都绕不过去：

1. 言序是 MCP 连接器，凭据由客户端加密托管（`~/.workbuddy/app/connector-keys/`，
   AES-256-GCM），脚本和云端都取不到，它也没有对外发放明文 API。
2. 绕开言序走微信官方接口也不行：官方要求调用 IP 进公众号后台白名单，
   而 GitHub Actions 是动态出口 IP，不可能每次跑前改白名单。

所以分工是：**云端出内容，本机点发送。**

| 环节 | 云端 | 本机 |
|---|---|---|
| 五源抓取 + 8 天窗口合并 | ✅ | — |
| 选题（3 长图文 + 3 贴图） | ✅ | — |
| LLM 改写 | ✅ | — |
| 配图 | 可选 | 未配时本机补 |
| 渲染 HTML / 贴图图卡 | ✅ | — |
| 出言序 payload、发布图床 | — | ✅ |
| 建稿 + 推草稿箱 | — | ✅ |

---

## 三步上手

### 1. 建仓库并推送

```bash
cd C:/Users/Administrator/WorkBuddy/rmrb-picker-cloud
git init && git add -A && git commit -m "init: 云端备料"
# GitHub 上建一个空仓库（建议私有），然后：
git remote add origin https://github.com/<你的账号>/rmrb-picker-cloud.git
git branch -M main && git push -u origin main
```

### 2. 配 Secrets（Settings → Secrets and variables → Actions → New secret）

**必填（至少一套 LLM）：**

| Secret | 说明 |
|---|---|
| `LLM_API_BASE` | 任意 OpenAI 兼容 `/chat/completions` 端点，如 DeepSeek、通义、Kimi、或 Cursor 的中转地址 |
| `LLM_API_KEY` | 对应的 key |
| `LLM_MODEL` | 模型名，如 `gpt-4o-mini`、`deepseek-chat` |

**或者只填 `CURSOR_API_KEY`** 走 Cursor Cloud Agents API（详见下）。
**或者什么都不填**，用仓库自带的 `GITHUB_TOKEN` 走 GitHub Models（`openai/gpt-4o-mini`，
OpenAI 兼容 chat completions，免费额度，需 workflow 里的 `permissions: models: read`，已配好）。

> ⚠️ **GitHub Models 实测不可用（2026-09-29）**：Actions 里 `POST
> https://models.github.ai/inference/chat/completions` 返回 **HTTP 200 + 纯文本 `OK`**
> （`Content-Type: text/plain`），不是 JSON，解析直接失败，导致改写零产出。
> 更坑的是**本机探测也一样返回 `OK`**——本机代理会伪造 200 响应，所以**本地测出来的"能通"是
> 假的**，必须以 Actions 里的结果为准。结论：GitHub Models 这条路在本环境不可用，
> 请用 Cursor 或自有 OpenAI 兼容端点。

三档优先级：**自定义 LLM > Cursor > GitHub Models**。

> ⚠️ **关于 Cursor API**：你给的官方文档（`cursor.com/cn/docs/cloud-agent/api/endpoints`）
> 是**云端智能体编排 API**，不是对话接口——没有 `/chat/completions`。
> 本工程已按真文档实现：`POST https://api.cursor.com/v1/agents`（Basic 认证 `-u KEY:`，
> 创建代理并立即跑首轮）→ 轮询 `GET /v1/agents/{id}/runs/{runId}` 直到 `FINISHED` → 读 `result`。
> 注意两点：
> 1. 它**异步**、且每次生成会在你 Cursor 账号里新建一个代理（少量 clutter）；
> 2. `result` 字段在正常文本问答时是最终产出，但若是「摘要」而非完整正文，长文会不完整——
>    这时**别用 Cursor 通道**，改用 GitHub Models（不设置 `CURSOR_API_KEY` 即自动回落，最稳）。
> 可选：`CURSOR_API_BASE`（默认 `https://api.cursor.com`）、`CURSOR_MODEL`（默认 `composer-2`，
> 可改 `claude-4-6-sonnet-thinking` 提质）。

**选填：**

| Secret | 说明 |
|---|---|
| `IMAGE_API_BASE` / `IMAGE_API_KEY` / `IMAGE_MODEL` | 图像生成（OpenAI 兼容 `/images/generations`）。不配就跳过配图，产物标 `needs_images`，本机补 |
| `SMTP_USER` / `SMTP_PASS` / `MAIL_TO` | 跑完发汇总邮件（QQ 邮箱用授权码，不是登录密码） |

### 3. 手动跑一次验收

仓库页面 → Actions → 选「人民日报周更·云端备料」→ Run workflow。
跑完看构件 `weekly-<编号>` 里的 `output/<日期>/index.html` 和 `stickers/index.html`。

之后就是自动的：**每周一 00:30 UTC = 北京时间 08:30**，与本机主任务同一时点。
谁先跑出来算谁的——两边共用同一套幂等判据（本机 `state/weekly_state.json`），不会重复产出。

---

## 本机收尾（云端跑完后）

1. 从 Actions 构件下载并解压，假设解压到 `D:\dl\weekly-1`
2. 执行（把产物搬回本地项目，并生成言序 payload）：

```bash
cd C:/Users/Administrator/WorkBuddy/rmrb-picker-cloud
python scripts/finalize_local.py ^
    --cloud D:\dl\weekly-1 ^
    --date 2026-10-05 ^
    --local-root "C:\Users\Administrator\WorkBuddy\2026-09-11-17-19-28\人民日报日报"
```

3. 然后在 WorkBuddy 会话里说一句「推送今天的稿子」，剩下的由我完成：
   发布图床 → 抽查图片 200 → 言序建稿 → 推草稿箱（只进草稿，不群发）。

若云端没配图（manifest 里 `needs_images: true`），先由我用 ImageGen 补图、
跑 `compress_images.py`，再重跑第 2 步。

---

## 目录结构

```
.github/workflows/weekly.yml   # 定时 + 手动触发、发邮件、回写仓库
scripts/
  pipeline.py                  # 总入口：七步编排
  llm.py                       # 统一 LLM 客户端（三档通道：OpenAI 兼容 / Cursor 异步代理 / GitHub Models，仅标准库）
  rewrite.py                   # LLM 改写 + 硬性自检（字数/重合/禁用词）
  select_topics.py             # 选题（排除时政、跨周去重、主题分布）
  image_gen.py                 # 可选配图（OpenAI 兼容图像接口）
  finalize_local.py            # 本机收尾：搬产物 + 出 payload
  rmrb_fetch.py  jkb_fetch.py  kp_fetch.py  wx_fetch.py  ct_fetch.py   # 五源抓取
  merge_candidates.py          # 8 天窗口合并
  build_html.py  build_stickers.py  compress_images.py  build_yanxu_payload.py
  _overlap_check.py            # 连续 15 字重合自检
config.json                    # 与本地项目同一份（文风指纹、栏目权重、排除词）
assets/bg/                     # 贴图通用背景池（缺图时兜底）
data/seen_topics.json          # 跨周选题去重（Actions 自动回写）
tests/mock_llm.py              # 本地冒烟用的假 LLM 服务，不进 Actions
requirements.txt               # 只有 Pillow
```

## 自检与降级

改写结果必须过这几关，不过就重生成（最多 3 次），仍不过则跳过该篇并在汇报里写明：

- 与原文**连续重合 < 15 字**
- 长图文 1000–1800 字、贴图 600–1200 字
- `wx_title` ≤ 30 字（贴图 post_text 标题 ≤ 20 字）
- 不出现「AI」「人工智能」「选题灵感来自」等字样

降级一律**如实标记**，不伪装成功：无 LLM 通道就只出候选清单；无图像通道就标
`needs_images`；某源抓取失败不影响其它源；凑不满 6 篇就少写并写明缺在哪个模式。

## 本地复现/调试

```bash
# 起一个假 LLM（不消耗真 key）
python tests/mock_llm.py 8765
# 跳过抓取，用已有 candidates_merged/<日期>.json 跑全流程
SKIP_FETCH=1 RUN_DATE=2026-09-29 \
LLM_API_BASE=http://127.0.0.1:8765/v1 LLM_API_KEY=x LLM_MODEL=mock \
  python scripts/pipeline.py
```

> Windows 本机有代理时，`127.0.0.1` 也会被代理拦，需加 `NO_PROXY=127.0.0.1,localhost`。
