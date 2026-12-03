# 每日 2 篇流水线 · 可移植配置（当前生效）

> 这是**当前生效**的公众号自动推稿配置。在另一台电脑 `git clone` 本仓库后，按下面 4 步就能直接跑。
> 仓库根目录下其它内容（`weekly.yml`、旧 `scripts/`、历史 `drafts/`、`output/`）是 2026-10 月的
> **周更成稿入库**旧流水线与存档，保留不动。**不要照旧 README / 旧 workflow 跑本链路。**

## 链路一句话

言序连接器 → 公众号「**测试**」草稿箱 → 每天 **2 篇**长图文（每篇独立封面）→ 只进草稿箱、不群发。
WorkBuddy 自动化每小时巡检一次，当天没推就自动补跑，不需要人喊；已推过就秒退。

| 项 | 值 |
|---|---|
| 推送通道 | 言序连接器（`yanxu`），唯一通道 |
| 目标账号 | 「测试」`4020260929892700078802757632` |
| 主题 | `blackgold`（曜金） |
| 频率 | 每天 2 篇；自动化 `FREQ=HOURLY;INTERVAL=1` 巡检补跑 |
| 规范 | `docs/写作与交付规范-V2.md`（V2.2，五套 skill 合并） |
| 唯一配置真源 | `config.json → publish` |

> `config.json → account.name = 吃喝玩乐GOO` 只是**内容人设定位**，不是推送目标号。
> 历史规则「推送账号 = 吃喝玩乐GOO / 禁止推测试号 / 没绑定就停下」**已废止**。
> 不走微信官方接口（出口 IP 白名单 40164），不搞云主机 / runner / 代理 / 自建图床。

---

## 新电脑 4 步

### 1. 拉仓库

```bash
git clone https://github.com/sandsboy/gongzhonghao.git
cd gongzhonghao/daily
```

### 2. 装依赖

- Python **3.10+**（Windows 可用 `py -3`）
- Node.js **18+**（`scripts/_yx*.js` 用到内置 `fetch`）
- Pillow：`python -m pip install Pillow`

其余脚本只用标准库，抓取走 `urllib`，不需要 requests/bs4。

### 3. 授权言序连接器（**无法自动化，必须人做一次**）

安装 WorkBuddy → 在左下角连接器里授权「**言序**」→ 确认该账号已绑定公众号「测试」。
`scripts/_yx.js` 会自动在 `~/.workbuddy/connectors/*/.credentials.v3.json` 里定位并解密凭据，
**凭据不入库、也不要手工写进任何配置文件**。换电脑就是换一份本机凭据，代码不用改。

### 4. 自检 + 建自动化

```bash
python bootstrap.py          # 全 [OK] 才能跑；[MISS] 会给出具体修复命令
```

然后按 [`automation/README.md`](automation/README.md) 建一个 WorkBuddy 自动化，
prompt 直接复制 [`automation/prompt.md`](automation/prompt.md) 里的代码块，`cwds` 指向本 `daily/` 目录。

---

## 目录说明

| 路径 | 作用 |
|---|---|
| `config.json` | 推送目标唯一真源 + 板块/配平/广告等长期配置 |
| `docs/写作与交付规范-V2.md` | **V2.2 生效规范**：优先级裁决、五拍、5A 说人话保真、五道质检 |
| `docs/流水线硬规则.md` | 硬规则与变更记录 |
| `docs/写作与交付规范-合并版.md` | V1 存档，不作执行依据 |
| `docs/skills/` | 项目自有 `viral-title` / `viral-writing` |
| `skills/shuorenhua/` | vendor 的说人话 v2.7（4 个官方运行时文件），**不依赖目标电脑另装 skill** |
| `scripts/` | 生效链路脚本（31 个，白名单，已排除一次性修复脚本与凭据临时文件；含去重库合并/校验 `sync_pushed_articles.py`） |
| `data/used_topics.json` | 历史素材原题去重表（选题阶段排除） |
| `data/pushed_articles.json` | 已推标题去重库（`_yx_push.js` 发布前硬闸门） |
| `state/daily_state.example.json` | 每日幂等状态空模板；真实状态不入库 |
| `templates/sample_2articles.json` | 2 篇成稿结构样例，写稿时照抄字段 |
| `automation/prompt.md` | 可直接粘贴的自动化 prompt（全相对路径） |
| `bootstrap.py` | 新电脑环境自检 |

### 生效链路脚本（按执行顺序）

```
七源抓取   rmrb_fetch / jkb_fetch / kp_fetch / wx_fetch / ct_fetch / cn_fetch / ccdy_fetch  (--date D)
合并候选   merge_candidates.py --date D --days 5
五道质检   _overlap_check.py → check_style.py → check_v2.py → check_shuorenhua.py
           → build_html.py + check_article_quality.py --daily2
配图封面   _rename_images.py → compress_images.py → make_covers.py
上传       _yx_upload.js --skip-stickers → _yx_upload_covers.js
建稿       build_yanxu_payload.py → apply_covers.py
推送       _yx_push.js
幂等       daily_guard.py check / begin / done / reset
```

`_yx_upload_batch.js`（单篇独立封面）、`build_stickers.py`（贴图模式）、`insert_ads.py`、
`check_due.py`（旧周更）为兼容保留，每日 2 篇链路不会调用。
**`wechat_draft_push.py` 未纳入本目录**：官方接口通道已废弃，不要再启用。

---

## 去重与状态（多电脑共用仓库时最要紧）

三层防重复：

1. `data/used_topics.json` —— 选题阶段排除历史素材原题；
2. `data/pushed_articles.json` —— `_yx_push.js` 按归一化标题发布前硬跳过，成功即写库；
3. `state/daily_state.json` —— 当天 `DONE` / `RUNNING` 秒退，`running` 超 90 分钟视为死锁可重入。

> **多电脑注意**：前两层在仓库里。某台电脑推完 2 篇后，应把更新后的
> `data/used_topics.json`、`data/pushed_articles.json` **commit + push**，
> 另一台电脑先 `git pull` 再跑，否则可能重复推同一选题。
> 第三层状态是本机文件、不入库，所以换电脑不会误判「今天已推过」；
> 若确实要在本机当天重跑，用 `python scripts/daily_guard.py reset --date <今天>`。

**2026-12-03 补充（用户硬要求）：言序里已有的文章一律视为已推，不许重复推。**

- 去重库已扩成五源并集（本机库 + 仓库 daily 库 + 全部 `push_result` + 全部 payload 标题 + MCP 清单），
  共 **166 条**，并同时写入仓库根 `data/pushed_articles.json` 和本目录 `daily/data/pushed_articles.json`。
- 换电脑先 `git pull`；写稿/推送前跑 `python scripts/sync_pushed_articles.py --check`，两处「缺失」必须为 0；
  有缺失先 `--write` 再 commit + push。**绝不要从零开始重建去重库**（那会把 166 篇已推稿重新变成「可推」）。
- 标题归一化与 `_yx_push.js` 一致：去掉 `[\s，,。!！?？:：、≠=]` 后比较。
- 言序没有删除/改稿工具：重复 `publish_article` 会让草稿箱多一条。确需重推必须改标题加后缀并说明原因，旧稿由用户自行删。

---

## 规范要点（写稿前读 V2.2 全文）

- **五套 skill 优先级**：本号红线 > rmrb 硬指标 > wechat-mp-pipeline > 外部爆款/质检 > 说人话（第 6 层）。
- **说人话只在改稿阶段生效**：它是「最小必要修改」的编辑器，套到写新稿阶段会跟五拍、≥1200 字冲突。
  回改按 `bounded`（不删整句、不并句、不重排），改完跑 `check_shuorenhua.py --before/--after` 确认数字、否定、条件、引文没丢。
- **五道质检全 PASS 才许推送**：重合 / V1 文字层 / V2 / 说人话保真 / 渲染后质量闸门。
- **封面必须独立生成**，不许拿正文首图顶替；`make_covers.py` 已支持 Windows / macOS / Linux 中文字体，
  也可用 `RMRB_FONT_BOLD=/path/to/中文.ttf` 指定。
- 文末不写来源说明、不塞私域；与素材正文连续相同不得 ≥15 字；只进草稿箱不群发。

---

## 两件不能自动化的事

1. **言序连接器首次授权**（需人在 WorkBuddy 里点一次，凭据不入库）。
2. **发布前在公众号后台手动勾选「内容由 AI 生成」** —— 接口不支持代勾。

---

## 排障（本机实测踩过的坑）

- **言序上传/建稿返回 401**：几乎都是连接器 token 过期（约几小时一轮）。
  在 WorkBuddy 连接器面板对「言序」点**重连授权**，不要改脚本、不要换通道；
  恢复后只需重跑第 7 步上传链路（该步是纯上传、无副作用），**不要**从头重跑写稿或重复建稿。
  自检方式：`node scripts/_yx.js list`，能列出 6 个工具即已恢复。
- **追加批次用带后缀日期**（如 `2026-11-12-2`）：`_yx_upload.js` 与 `_overlap_check.py` 已支持，
  其余脚本通用。当天已有正批时，用 `--out wechat_payload/<带后缀日期>` 单独放 payload，
  避免 `_yx_push.js` 把两批一起推。重合检查对旧原文要加 `--days 14` 回溯。
- **`compress_images.py` 只认 drafts 里的 `.png` 路径**：如果写稿时把 `images[].src` 预写成 `.jpg`，
  压缩会「0 张」静默跳过，后续上传拿到不存在的图。归位后先确认 drafts 指向 `.png`，
  脚本裁水印转 JPG 时会自动把 drafts 回写成 `.jpg`。
- **ImageGen 429 限流**：按配置从同板块已有 JPG 池复用补齐，每篇至少 2 张，不要卡住不推；
  单张重试通常仍 429，别死等。
- **多电脑共用**：某台推完必须把 `data/used_topics.json`、`data/pushed_articles.json`
  commit + push；另一台先 `git pull` 再写，否则可能重写同一选题。

---

## 安全边界

不入库：任何 token / 凭据 / `config.local.json`、`output/` 图片、`wechat_payload/`、
`state/daily_state.json`、每日状态与日志。
`scripts/yanxu_token.tmp` 这类本机临时凭据文件**严禁**复制进仓库。
`bootstrap.py` 只判断凭据文件是否存在，不解密、不打印任何 token 内容。
