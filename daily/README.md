# 每日 2 篇流水线 · 可移植配置（当前生效 · 2026-12-05 全量同步）

> 这是**当前生效**的公众号自动推稿配置。在另一台电脑 `git clone` 本仓库后，按下面 4 步就能直接跑。
> 仓库根目录下其它内容（旧 `weekly.yml`、旧 `scripts/`、历史 `drafts/` / `output/`、根 `config.json`）
> 是 2026-10 月的**周更成稿入库**旧流水线与存档，保留不动；**不要照旧 README / 旧 workflow 跑本链路**。
> **唯一权威规则** = 仓库根 [`docs/流水线硬规则.md`](../docs/流水线硬规则.md)
> （`daily/docs/流水线硬规则.md` 是同步副本，两份内容一致，改规则先改根版）。

## 链路一句话

言序连接器 → 公众号「**吃喝玩乐GOO**」草稿箱 → 每天 **2 篇**长图文（每篇独立封面）→ 只进草稿箱、不群发。
WorkBuddy 自动化每小时巡检一次，当天没推就自动补跑，已推过就秒退。

| 项 | 值 |
|---|---|
| 推送通道 | 言序连接器（`yanxu`），唯一通道 |
| 目标账号 | **吃喝玩乐GOO**（`list_wechat_accounts` 按名字实时解析，找不到就停；禁止推「测试」号，见硬规则 §7.5） |
| 主题 | `blackgold`（曜金） |
| 频率 | 每天 2 篇；自动化 `FREQ=HOURLY;INTERVAL=1` 巡检补跑 |
| 篇幅 | **1100–1400 字**（软上限只提醒），纯正文 ≥1100 字 + **2 个合规文中广告位**（§8.8） |
| 质检 | 六道质检 + **每篇低创审核**（v3 R1–R16 机械扫描 + 十问语义复审）全过才许推 |
| 作者 | 推送后必跑 `fix_draft_author.py`，草稿作者统一为 **吃喝玩乐GOO** |
| 权威规则 | `docs/流水线硬规则.md`；写作规范 `docs/写作与交付规范-V2.md`（V2.2） |
| 唯一配置真源 | `daily/config.json` |

> 历史遗留澄清：`config.json → publish.account_id` 是言序绑定通道的兜底记录，
> **不是**「推测试号」的依据；旧文档里「目标账号=测试 / 禁止推吃喝玩乐GOO 已废止」的说法**已作废**。
> 用户抱怨的「作者显示测试」指的是草稿作者字段，用第 8.5 步修，不是换账号。

---

## 新电脑 4 步

### 1. 拉仓库

```bash
git clone https://github.com/sandsboy/gongzhonghao.git
cd gongzhonghao/daily
```

> 仓库是**私有**的：另一台电脑需要 PAT 或把账号加进协作者，匿名拉不到。

### 2. 装依赖

- Python **3.10+**（Windows 可用 `py -3`），`python -m pip install Pillow`
- Node.js **18+**（言序脚本用到内置 `fetch`）

其余脚本只用标准库，抓取走 `urllib`，不需要 requests/bs4。

### 3. 授权言序连接器（**无法自动化，必须人做一次**）

安装 WorkBuddy → 左下角连接器里授权「**言序**」→ 确认已绑定公众号「吃喝玩乐GOO」。
`scripts/_yx.js` 会在 `~/.workbuddy/connectors/*/` 里自动定位并解密凭据，
**凭据不入库、也不要手工写进任何配置文件**。
本机专用的 `scripts/_yanxu_mcp.js` 需要 `yanxu_token.tmp`（跑 `node scripts/_yanxu_token.js` 生成），
换电脑优先用 `_yx.js` 链路。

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
| `config.json` | 推送目标唯一真源 + 板块/配平/广告/改写等长期配置（12-05 版） |
| `docs/写作与交付规范-V2.md` | **V2.2 生效规范**：优先级裁决、五拍、5A 说人话保真、质检口径 1100–1400 字 |
| `docs/流水线硬规则.md` | 硬规则副本（§8.7 未来事件日历、§8.8 篇幅收短 + 低创审核加固、§9 更新记录） |
| `docs/写作与交付规范-合并版.md` | V1 存档，不作执行依据 |
| `docs/skills/` | 项目自有 `viral-title` / `viral-writing`（不需装到用户级目录） |
| 仓库根 `docs/skills/` | **用户级 skill 的仓库镜像**（主 skill + 低创/选题/封面/写作链路，见其 `README.md`） |
| `skills/shuorenhua/` | vendor 的说人话 v2.7，不依赖目标电脑另装 skill |
| `scripts/` | 生效链路脚本（含 12-05 新增的质检/低创/作者/收口脚本） |
| `data/used_topics.json` | 历史素材原题去重表（选题阶段排除） |
| `data/pushed_articles.json` | 已推标题去重库（**当前 196 篇**，`_yanxu_push.js` 发布前硬闸门） |
| `state/daily_state.example.json` | 每日幂等状态空模板；真实状态不入库 |
| `templates/sample_2articles.json` | 2 篇成稿结构样例，写稿时照抄字段 |
| `automation/prompt.md` | 可直接粘贴的自动化 prompt（全相对路径，12-05 版） |
| `bootstrap.py` | 新电脑环境自检 |

### 生效链路脚本（按执行顺序）

```
开机自检   daily_guard.py check / begin
七源抓取   rmrb_fetch / jkb_fetch / kp_fetch / wx_fetch / ct_fetch / cn_fetch / ccdy_fetch  (--date D)
合并候选   merge_candidates.py --date D --days 5
写稿       drafts/D.json  (1100–1400 字、ending_style、每篇一句可核验增量)
六道质检   _overlap_check.py → check_style.py → check_v2.py → check_shuorenhua.py
           → build_html.py + check_article_quality.py --daily2
           → check_ad_space.py --drafts drafts/D.json --date D   (2 个文中广告位)
低创审核   check_creation_originality.py → check_low_creation_v3.py --check
           → low_creation_review.py prepare / fill / check   (十问，退出码 0 才许推)
配图封面   _rename_images.py → compress_images.py（裁 AI 水印）→ make_covers.py（多风格随机）
上传       _yx_upload.js --skip-stickers → _yx_upload_covers.js
建稿       build_yanxu_payload.py（按 ending_style 出 4 种收尾形态）→ apply_covers.py
推送       _yanxu_push.js（按名字解析 吃喝玩乐GOO）
改作者     fix_draft_author.py --apply + --dry-run 复查
收口       daily_guard.py done → after_push_sync.py（三处去重库合并 + commit/push）
```

`_yx_push.js`（按 account_id，旧版兼容）、`_yx_upload_batch.js`（单篇独立封面）、
`build_stickers.py`（贴图模式）、`insert_ads.py`、`check_due.py`（旧周更）为兼容保留，日常链路不调用。
**`wechat_draft_push.py` 未纳入本目录**：官方接口通道已废弃，不要再启用（仅 `fix_draft_author.py` 用官方接口改作者）。

---

## 去重与状态（多电脑共用仓库时最要紧）

三层防重复：

1. `data/used_topics.json` —— 选题阶段排除历史素材原题；
2. `data/pushed_articles.json` —— 发布前按归一化标题硬跳过，成功即写库（当前 **196 篇**）；
3. `state/daily_state.json` —— 当天 `DONE` / `RUNNING` 秒退，`running` 超 90 分钟视为死锁可重入。

> **多电脑注意**：前两层在仓库里。任何一台电脑推完后，
> `scripts/after_push_sync.py` 会把已推记录合并进本机 / 仓库根 / `daily/` 三处去重库并 commit + push。
> 另一台电脑**先 `git pull` 再跑**，否则可能重复推同一选题。
> 第三层状态是本机文件、不入库；若确实要在本机当天重跑，用
> `python scripts/daily_guard.py reset --date <今天>`。

---

## 写稿与质检硬指标（2026-12-05 起，用户明确要求）

- **篇幅收短但不丢广告位**：1100–1400 字（闸门口径含 tips/ending/tags，超 1400 只提醒），
  纯正文 ≥1100 字、段 ≥12、单段 ≤120 字（建议 ≤90 字）、小节 ≥4、图 ≤3；
  `check_ad_space.py` 按段落累计校验 2 个文中广告位（前 ≥300 / 间距 ≥500 / 后 ≥300）。
  微信在**段落之间**插广告，不是在**小节之后**；禁止把第二个插点放在最后一节之后。
- **每篇必须过低创审核**：`check_low_creation_v3.py --check`（R1–R16 机械信号）
  + `low_creation_review.py` 十问语义复审（增量/洗稿/数字/正则痕迹/同质/AI味/过时信息/标题诚实/真人主导），
  `check` 退出码非 0 不许推。任一问 `adjusted` 必须改稿后重跑**全部**闸门再复审。
  依据：微信推荐运营规范 §5.3/§6/§7/§8/§9 + 运营规范 3.27 非真人自动化创作。
- **反同质化**：每批 ≥3 种标题句式、段落长短不齐（段长 CV≥0.40）、
  `ending_style` 同批 ≥3 种，禁止全批「划重点 + 最后」6 章骨架一致。
  标题公式 / 五拍 / 「名词：卖点」都只是**参考槽位不是强制模板**。
- **提前布局未来事件**（§8.7）：先列未来 30 天节日/时令/社会事件，优先节前 7–21 天
  （春运/春节 30–45 天），同节主题限 1 篇，日期写明「以届时官方公告为准」。
- **文风与合规**：文末不写来源说明、不塞私域、不出现「AI 生成」字样；与素材正文连续相同不得 ≥15 字；
  数字只取素材原文；不写无源归属、不写导购促销；只进草稿箱不群发。
- **说人话只在改稿阶段生效**：回改按 `bounded`（不删整句、不并句、不重排），
  改完跑 `check_shuorenhua.py --before/--after` 确认数字、否定、条件、引文没丢。
- 五套 skill 优先级：本号红线 > 硬规则 > 主 skill > 外部爆款/质检 > 说人话（第 6 层）。
  **低创防线当前为最高优先级**，与爆款标题公式冲突时先避开低创判定。

---

## 两件不能自动化的事

1. **言序连接器首次授权**（需人在 WorkBuddy 里点一次，凭据不入库）。
2. **发布前在公众号后台手动勾选「内容由 AI 生成」** —— 接口不支持代勾；
   这是 §7.4 / 3.27 下的合规声明动作，与正文不出现 AI 字样不冲突。

---

## 排障（本机实测踩过的坑）

- **言序上传/建稿返回 401**：几乎都是连接器 token 过期（约几小时一轮）。
  在 WorkBuddy 连接器面板对「言序」点**重连授权**，不要改脚本、不要换通道；
  恢复后只需重跑第 7 步上传链路（纯上传、无副作用），**不要**从头重跑写稿或重复建稿。
  自检：`node scripts/_yx.js list`，能列出工具即已恢复。
- **追加批次用带后缀日期**（如 `2026-11-12-2`）：`_yx_upload.js` 与 `_overlap_check.py` 已支持；
  当天已有正批时用 `--out wechat_payload/<带后缀日期>` 单独放 payload，避免一次推多篇。
  重合检查对旧原文要加 `--days 14` 回溯。
- **`compress_images.py` 只认 drafts 里的 `.png` 路径**：若写稿时把 `images[].src` 预写成 `.jpg`，
  压缩会「0 张」静默跳过。归位后确认 drafts 指向 `.png`，脚本裁水印转 JPG 时会自动回写成 `.jpg`。
- **ImageGen 429 限流**：从同板块已有 JPG 池复用补齐，每篇至少 2 张，不要卡住不推；单张重试通常仍 429。
- **`check_ad_space.py` 失败**：多为第二个插点被放在最后一节之后（后面 0 字）或纯正文不足 1100 字，
  按段落位置调整，不要靠放宽阈值绕过。
- **多电脑共用**：推完必须跑 `after_push_sync.py` 并 push；另一台先 `git pull` 再写。

---

## 安全边界

不入库：任何 token / 凭据 / `config.local.json`、`yanxu_token.tmp`、`output/` 图片、
`wechat_payload/`、`state/daily_state.json`、每日状态与日志、一次性图片映射 `_imagemap_*.json`、
临时工作区 `tmp_work/`。
`bootstrap.py` 只判断凭据文件是否存在，不解密、不打印任何 token 内容。
