---
name: rmrb-wechat-daily
description: 抓取《人民日报》版面内容，从中筛选与「知识大学 / 美食探店 / 美食教程 / 游玩攻略」主题相关的选题，改写成口语轻松风格的自媒体文章，配 AI 原创配图，输出可直接复制到微信公众号编辑器的 HTML，并推公众号草稿。定时任务为**周更**（每周一 08:30），每次固定 3 篇长图文 + 3 篇贴图。当用户提到「人民日报选题」「人民日报改写」「公众号周更」「生成公众号 HTML」时使用。
agent_created: true
---

# 人民日报选题 → 公众号成稿（周更）

把《人民日报》内容当**选题灵感来源**，产出用户自己风格的公众号文章 + 排版 HTML。

## 账号档案（吃喝玩乐GOO，改写必须贴这套指纹）

> **写稿前先读 `references/爆款写法手册.md`**（标题公式/开头钩子/结构模板/反例，持续迭代）；
> 用户 2026-10-16 要求：不断学习爆款文章的标题、排版与抓人写法，沉淀成 skill 并同步到 sandsboy/gongzhonghao 仓库，
> 后续有空就自己跑对标数据，把结论回写进该手册。
> **候选池见底 / 要参考热门或同领域公众号补选题时，走自有 skill `wechat-hot-topics`**（`~/.workbuddy/skills/wechat-hot-topics/`），
> 它固化了"热门+公众号对标→去重→筛选→成稿"，去重脚本 `scripts/hot_topics_scan.py` 必须以 `data/pushed_articles.json` 为权威库先跑一遍。
>
> **🔴 低创作度防线（2026-12-03 新增、2026-12-05 加固，最高优先级）**：写稿与推送前必须加载自有 skill
> **`wechat-low-creation-guard`**（`~/.workbuddy/skills/wechat-low-creation-guard/`），
> 并依次跑 `scripts/check_creation_originality.py` 与 `scripts/check_low_creation_v3.py --drafts <稿路径> --check`
> （v3 机械性风险信号 R1–R16：句长突发性/段落对称性/对举密度/固定双章骨架等，依据微信官方
> §5.3/§6/§7/§8/§9 + 运营规范 3.27，吸收 GitHub 开源方法），退出码非 0 不许推送。
> 该 skill 固化微信官方四类低创判定 + 5 篇被判稿复盘 + 私人信息增量硬规则
> + 2026-12-05 对已推 10 篇的实测排查结论；与爆款标题公式冲突时，**先避开低创判定**。
> 所有稿件必须含至少一处第一手信息（实地/实测/比价或合规四型）。
>
> **🔴🔴 发布前语义复审闸门（2026-12-04 用户硬要求、2026-12-05 六问扩九问、2026-12-07 扩十问，最高优先级，不可跳过）**：
> 机械自检只查数字/字数/正则/统计特征，**做不了语义判断**。每篇生成后、推送草稿箱前，必须再走一遍
> **v3 机械扫描 → 十问语义复审 → 有风险就微调 → 复审通过才推送**（详见执行流程 §5.5）：
> ```
> python scripts/check_low_creation_v3.py --drafts drafts/<date>.json --check
> python scripts/low_creation_review.py prepare --drafts drafts/<date>.json --date <date>
> # 逐篇读正文，填十问结论（pass/adjusted/na，adjusted 必写微调内容；第⑩问为推流适配问）
> python scripts/low_creation_review.py fill --date <date> --result <结论.json>
> python scripts/low_creation_review.py check --date <date>   # 退出码 0 才许推送
> ```
> `check` 未通过（有 pending / adjust 未复跑）就 `create_article` / `publish_article` = 违规。
> **每篇必须过审才许推送，未过审不许推**。定时任务 prompt 第 4.5 步已固化该闸门。
>
> **📏 篇幅规则（2026-12-05 用户要求「收短一点但不能短到没广告空间」）**：
> 闸门口径 1100–1400 字、纯正文（lead+各节 p）≥1100 字；
> `scripts/check_ad_space.py --drafts <稿路径> --date <date>` 按**段落**累计自动校验
> 2 个合规文中广告位（前≥300 / 间距≥500 / 后≥300）。微信是在段落之间插广告，
> 不是小节之后；ad_slots.json 只是人工参考。详见 §5.4 指标表。

- **定位**：城市吃喝玩乐。主栏美食探店，文末固定挂「🧠 知识大学」「🏝️ 游玩攻略」两个栏目。
- **更新节奏**：**周更**（2026-09-29 起，原为日更）。定时任务每周一 08:30 运行一次，目标产出
  **文章模式 3 篇 + 贴图模式 3 篇 = 6 篇**互不重叠的选题；当天素材不足就少写，**不回溯历史归档**。
- **标题公式（仅参考槽位，禁全批套用）**：数字/价格 + 地域 + 情绪词。
  例：`4块钱热干面5块钱豆皮，武汉人把早餐吃出了江湖气`
  **⚠️ 反低创约束（优先级高于本公式）**：数字钩子 ≤2 组为佳；3 组限"比价/实测"且有可核验来源；
  4 组直接阻断；禁纯数字+结论式；每批至少 3 种标题句式。与 `wechat-low-creation-guard` §3.2 冲突时以低创为准。
- **导语钩子**：从一个词或反差点切入，两三句内抛问题，不绕弯子。
- **正文五拍（2026-10-26 起，参考槽位，可拆可合）**：长图文可按「痛点 → 场景故事 → 逻辑与硬数字 → 1-2-3 动作 → 避坑」组织；导语前 300 字内必须完成「冲突 + 数字 + 悬念」，禁长背景铺垫。**五拍不是强制模板**，按当天素材决定结构；每批至少 2 篇换成时间线/问答/场景叙事（7.1 反同质化）。标题另可用补充公式「人群 + 痛点 + 数字 + 结果」。完整槽位与红线见 `docs/skills/viral-writing/SKILL.md`、`data/title_playbook.json`（已从最新 main 同步进项目根）。
- **小标题格式（非强制）**：`名词：卖点` 可用，但**每批至少 2 篇换成时间线/问答/场景叙事**，不得全批统一。例：`热干面：日均600万碗的灵魂担当`、`锁鲜：笋脯和笋干是怎么来的`
- **数据密度（参考而非强制）**：每个小节 1–2 个硬数字为宜，全部可核验（官方发布/素材原文/自行折算并注明），**绝不编造**；禁为凑数字改写事实。
- **语言**：敢用网络语和生活化比喻（碳水炸弹、C位、扶墙出、XX版YY、江湖气、烟火气），多用"你"。
- **实操建议揉进正文**：第一次吃建议…、地铁X站直达、人均XX块——不单独成段说教。
- **结尾金句升华**：一句有画面感的话收束，回扣标题情绪词。
  例：`一碗面拌开的不是芝麻酱，是整座城市的精气神`
- **文末三件套（顺序固定，2026-09-29 起改为两件套）**：
  1. `📌 今日还有这些精彩内容：` 列当天其他栏目文章（drafts 顶层 `related` 数组）
  2. 话题标签 6–9 个，`#xxx` 连排
  3. ~~选题来源声明~~ **已停用（用户 2026-09-29 起，长期有效）**：「选题灵感来自…公开报道，
     内容为本号原创改写」这类文案一律**不进任何面向用户的产出**——长图文 HTML、贴图卡面、
     post_text.txt、公众号 payload 全部去掉，避免被平台误判为 AI 采集/洗稿内容。
     `source` / `source_note` 仅留在 drafts 里做内部溯源，渲染脚本已全部停用该段落
     （build_html.py 文末小字、build_stickers.py 尾卡与 post_text、build_yanxu_payload.py
     的来源段落均已移除；drafts 里仍要求写 source.page 供内部备查）。
- **AI 字样禁令（用户 2026-09-18 要求，长期有效）**：任何面向用户的产出——长图文、贴图卡面、
  post_text.txt——都不得出现「本文图片由AI生成」等 AI 相关表述（用户担心被平台限流）。
  drafts 的 `disclaimer` 字段保留但填空字符串；来源声明正常保留。
- **配图风格**：写实人文美食摄影、暖色侧光、街边店/乡土场景、常有人物劳作与蒸汽；
  画面里可带少量**中文招牌字样**（参考其历史配图「蔡林记」「老通城」「武汉热干面」）。
  生成时 prompt 写明 `画面中有中文招牌『XXX』`；若文字出现错字，去掉文字重出一次。
  生成的图自带右下角「AI生成 / WORKBUDDY>」水印，**必须裁掉**（用户 2026-10-19 要求，长期有效）——
  见下面压缩步骤，`compress_images.py` 转 JPEG 前会自动裁底部 8.5%。

## 写作规范（2026-11-06 起合并 wechat-mp-pipeline，优先级高于本文其它文风条目）

> 完整条文：`<ROOT>/docs/写作与交付规范-合并版.md`（写稿前必读）。
> 触发：用户「结合新安装的 skill 合并到原来的要求，让文章更好更规范」。以下 7 条是硬约束：

1. **去 AI 味七刀**：砍人设铺垫、砍导游式过渡（先说结论/值得单独点名/还有两处细节）、
   砍元评论（翻译成人话/真正该看的是）、判词只说一次、砍假设性互动、清时间词（昨天/今天→X 月 X 日）、碎段合并。
2. **去元叙事**：判断直接落地（删「我的判断是」）、段落不报幕、核查动作不进正文、
   不树靶子、不自述结构、不口号收束。
3. **术语首现必括注**：`中文（英文原词，一句解释）`，≤25 字；有日常义的专业词必须括；跨学科借词慎用。
4. **小标题**：可用 `名词：卖点`；禁俏皮/价值判断词（老实话/成绩单/真香/翻车/值不值）。**每批至少 2 篇换成时间线/问答/场景叙事，不得全批统一**（7.1 反同质化，优先级高于本节）。
5. **标题平实化**：数字+地域+情绪词，直给信息；**禁第一人称卖关子**（「我读了 X 年才知道」式）。**数字钩子 ≤2 组为佳，3 组须比价/实测且可核验，4 组阻断；禁纯数字+结论式，每批 ≥3 种句式**（低创规则优先）。
6. **转化四件套**：文首埋点（全文约 X 字、N 张图，建议先收藏）＋文末系列目录/下一篇预告＋
   领取钩子（`回复【关键词】领取…`，**资产必须先建好**才写）＋一句场景化转发语。
7. **新增闸门 `scripts/check_style.py`**：交付前必跑，✗ 清零才许推送：

   ```bash
   & '<PY>' '<ROOT>\scripts\check_style.py' --drafts '<ROOT>\drafts\<date>.json,<ROOT>\drafts\<date>-stickers.json'
   ```

- **封面改为双张**（横版 900×383 + 方版 1080×1080，母版 1800×766）：黑白灰 + 单一强调色（Wong 色板），
  超大字、照片出血、不对称、一图一概念、主角锚定；缩到 200px 主标仍可读。封面独立于正文图，
  推送时作为 `cover_img`（不再拿正文首图凑）。
- **封面风格必须随机防重（2026-11-20 用户硬要求）**：不再全篇套同一套「黑底金标」模板——
  详细规范见独立 skill `wechat-cover-styles`（本机 `~/.workbuddy/skills/wechat-cover-styles/SKILL.md`，
  仓库 `docs/skills/cover-styles/SKILL.md`）。执行：默认 `python scripts/make_covers.py --date <D>` 随机选风格
  （8 选 1，避开最近 3 次用过的，旧「曜金黑金」截图风格 id=`gold_noir` 仅是可选之一）→
  `node scripts/_yx_upload_covers.js --date <D>` → `python scripts/apply_covers.py --date <D>` → 推送。
  渲染后按 skill 验收清单逐张 ViewImage 检查，杜绝 AI 模板感（用户明确担心被微信判定封号）。
- **篇数按用户当次要求**：默认周更 3+3，用户指定 6+6 时按 6+6 执行，三族仍须均匀（6+6 → 4/4/4）。

## 固定路径

- 项目根目录：`C:\Users\Administrator\WorkBuddy\2026-09-11-17-19-28\人民日报日报`
- 配置：`<ROOT>/config.json`（账号名、文风、主题关键词、产出上限、合规排除词）
- 抓取脚本：`<ROOT>/scripts/rmrb_fetch.py`
- 渲染脚本：`<ROOT>/scripts/build_html.py`
- Python（managed，必须用绝对路径）：`C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\python.exe`

> Windows 环境下 Bash 工具不可靠（PATH 缺失、无 `ls`/`dirname`），一律用 PowerShell 工具执行命令。
> PowerShell 工具不回显 stdout，因此命令必须 `*> 日志文件`，再用 Read 工具看日志。
> 注意：若某天 Bash 工具恢复可用，`*>` 语法在 bash 下会把当前目录内容 glob 展开成参数传给脚本
> （argparse 报 unrecognized arguments）。bash 环境一律改用 `> 日志文件 2>&1`。

## 执行流程

### 0. 幂等检查：**先问「本周该不该跑」，再决定动不动手**（2026-09-29 起，最高优先级）

用户要求「每次打开就看看是不是到了任务执行时间，是的话就执行」——
本地定时任务是到点触发，**关机/客户端没开就错过且不补跑**，所以判断逻辑不能只靠调度器，
必须落在脚本上：**任何时候跑本流水线，第一件事就是执行下面这条命令。**

```powershell
& 'C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\python.exe' '<ROOT>\scripts\check_due.py'
```

三种返回（退出码 0/1/2，脚本也会打印中文结论）：

| 判定 | 含义 | 该做什么 |
|------|------|----------|
| **DUE** | 已过本周执行时点（周一 08:30）且本周还没产出 | **立刻跑完整流程**（这就是关机错过后的补跑） |
| **DONE** | 本周已经产出过 | **直接结束**，一句话汇报「本周已于 X 产出 N 篇，跳过」。**绝不重复产出** |
| **NOT_YET** | 还没到本周执行时点 | **直接结束**，汇报下次该跑的时间 |

- 判据存在 `<ROOT>/state/weekly_state.json`（`last_run_week` 用 ISO 周，如 `2026-W40`）；
  时点读 `config.json → account.schedule`（缺省每周一 08:30）。
- 全流程**成功产出后必须标记**，否则下次还会被判成 DUE 而重复产出：

  ```powershell
  & '<PY>' '<ROOT>\scripts\check_due.py' --mark --articles <长图文篇数> --stickers <贴图篇数> --note "备注"
  ```

- 只在**流水线真的跑完并产出成稿**后才 `--mark`；中途失败不要标记，下次会自然补跑。
- 用户说「检查/补跑/跑一下」时，同样先跑这一步：DUE 就跑，DONE 就如实告知本周已产出。

### 1. 抓取 + 匹配（五个来源）
```powershell
# 来源一：人民日报数字报
& '<PY>' '<ROOT>\scripts\rmrb_fetch.py' --date <YYYY-MM-DD> *> '<ROOT>\fetch_<date>.log'
# 来源二：健康中国（替代源=健康报网 jkb.com.cn，与公众号同属健康报社）
& '<PY>' '<ROOT>\scripts\jkb_fetch.py' --date <YYYY-MM-DD> *> '<ROOT>\jkb_<date>.log'
# 来源三：科普中国（中国科协官方，2026-09-23 接入）
& '<PY>' '<ROOT>\scripts\kp_fetch.py' --date <YYYY-MM-DD> *> '<ROOT>\kp_<date>.log'
# 来源四：中国天气网（中国气象局，2026-09-23 接入）
& '<PY>' '<ROOT>\scripts\wx_fetch.py' --date <YYYY-MM-DD> *> '<ROOT>\wx_<date>.log'
# 来源五：中国旅游报（文化和旅游部主管，2026-09-29 接入）
& '<PY>' '<ROOT>\scripts\ct_fetch.py' --date <YYYY-MM-DD> *> '<ROOT>\ct_<date>.log'
# 来源六：中国新闻网（中国新闻社主办，2026-10-28 接入）
& '<PY>' '<ROOT>\scripts\cn_fetch.py' --date <YYYY-MM-DD> *> '<ROOT>\cn_<date>.log'
# 来源七：中国文化报数字报（文旅中国，文化和旅游部主管，2026-10-28 接入）
& '<PY>' '<ROOT>\scripts\ccdy_fetch.py' --date <YYYY-MM-DD> *> '<ROOT>\ccdy_<date>.log'
```
- 人民日报数据源：`http://paper.people.com.cn/rmrb/pc/layout/YYYYMM/DD/node_XX.html`（当日全部版面，通常 20 版 / 100+ 篇）
  正文页：`<ROOT>/raw/<date>.json`；匹配候选：`<ROOT>/candidates/<date>.json`
- 健康中国数据源：`https://www.jkb.com.cn`（列表接口 `/static/data/appjson/m_index.json` 约 100 条 + 首页 HTML）
  正文页：`<ROOT>/raw_jkb/<date>.json`；匹配候选：`<ROOT>/candidates_jkb/<date>.json`
  健康科普关键词加权在 jkb_fetch.py 的 `JKB_THEME_KW`（口腔/近视/睡眠/营养…→ 知识大学）。
  周末健康报网更新很少，近两日常只有个位数文章，候选为空属正常，不硬凑。
- 科普中国数据源（用户 2026-09-23 要求接入）：`https://www.kepuchina.cn`（中国科协主办，国家级科普平台）
  抓健康/生活百科/应急科普/推荐头条 4 个频道列表页（`/list/listinfo?at_id=<ID>`，每频道约 32 条），
  正文在文章页 `<article class="wang-editor-content">` 容器内（服务端渲染；注意该字符串首次出现是 CSS 引用，别误取）。
  另抓旗下「科学辟谣」`https://piyao.kepuchina.cn`（用户 2026-09-23 追加）：列表页 `/rumor/rumorlist?type=0&page=N`（抓 3 页），
  条目含 `rumor-list_item-date` / `rumor-list_item-title`；详情页正文在 `<div class="rumor-content">`。
  辟谣稿标题话题性强，脚本给来源加权 `PIYAO_BONUS=10`；正文过短（<300 字）的短评辟谣自动剔除。
  正文页：`<ROOT>/raw_kp/<date>.json`；匹配候选：`<ROOT>/candidates_kp/<date>.json`（约需 1-2 分钟，150 链接左右）。
  适合「知识大学」（健康/生活科普、辟谣）与「美食教程」（食品安全/营养辟谣）；`KP_EXCLUDE_TITLE` 滤掉征集/大赛/通知类。
- 中国天气网数据源（用户 2026-09-23 要求接入）：`http://www.weather.com.cn`（中国气象局公共气象服务中心主办）
  抓生活 / trip 旅游 / news.weather.com.cn 天气新闻 3 个列表页；URL 只含年月不含日，按文章页内发布时间过滤近 7 日。
  正文在 `class="articleBody"` 容器内（服务端渲染）。
  正文页：`<ROOT>/raw_wx/<date>.json`；匹配候选：`<ROOT>/candidates_wx/<date>.json`。
  适合「游玩攻略」（赏秋/赏花/出游地图）与「知识大学」（节气养生）；`WX_EXCLUDE_TITLE` 滤掉天气公报/预警通报类。生活类频道更新慢，候选偏少属正常，不硬凑。
- 中国旅游报数据源（用户 2026-09-29 要求接入，来源五）：`https://www.ctnews.com.cn`
  （中国旅游报社主办，文化和旅游部主管）——**「游玩攻略」的主要加厚来源**，也覆盖「知识大学」
  （文物/非遗/考古/古村）与「美食探店」（美食街/老字号/夜市）。
  抓聚焦/动态/文化/红色/乡村/环球/人物 7 个频道列表页（`/<栏目>/node_NNNN.html`，每页约 10 条）；
  正文 URL 自带发布日期（`/<栏目>/content/2026-09/24/content_NNN.html`），脚本按该日期过滤
  （默认仅运行当天，`--days N` 可放宽）。正文在 `article-info` 后的 `<div class="content">`
  容器内（注意：class 属性在开标签之后，脚本已用 rfind 回找开标签，勿改回 find）。
  正文页：`<ROOT>/raw_ct/<date>.json`；匹配候选：`<ROOT>/candidates_ct/<date>.json`。
  `CT_EXCLUDE_TITLE` 滤掉通知/公示/招标/会议部署类；频道里 时政/产业/监管/报告 未抓。
- 中国新闻网数据源（用户 2026-10-28 要求接入，来源六）：`https://www.chinanews.com.cn`
  （中国新闻社主办）——只抓 **生活频道 `/life/`**（健康·生活稿，→「知识大学」「美食教程」，
  如「中新健康」系列）与 **文娱频道 `/wy/`**（文化·旅游稿 + 「寻味中华」美食系列，→「美食探店」「游玩攻略」）。
  **注意：`/sh/`、`/cj/` 等其他频道列表页有 WAF（403），勿加**；文章详情页不受限。
  文章 URL 自带发布日期（`/<频道缩写>/2026/10-28/NNN.shtml`），脚本按该日期过滤（默认当天，`--days N` 放宽）。
  正文容器新版 `content_maincontent_more` / 旧版 `left_zw`（脚本自动探测，兜底 `class="content"`）。
  正文页：`<ROOT>/raw_cn/<date>.json`；匹配候选：`<ROOT>/candidates_cn/<date>.json`。
- 中国文化报数字报数据源（用户 2026-10-28 要求接入，来源七）：`https://npaper.ccmapp.cn/zh-CN/?date=YYYY-MM-DD`
  （中国文化报社主办，「文旅中国」客户端同源；文化和旅游部主管）。
  **一次请求返回当天全部版面文章的标题+全文**，内嵌在页面 `window.__NUXT__` 变量里；
  **每个版面存成一个独立 JS 数组（C[]/K[]/N[]/T[]/_[]/aa[]……），解析须全量扫描所有 `\w+\[\d+\]=\{` 块**，
  字符串值用 json.loads 还原（含 \u002F 等转义）。无需逐篇抓正文，速度最快。
  数字报按期出版，可回抓历史日期；时政集中在第1版要闻，`CCDY_EXCLUDE_TITLE` 标题硬滤
  （习近平/中央/国务院/致电/会见等）+ `config.json → exclude.patterns` 双保险。
  正文页：`<ROOT>/raw_ccdy/<date>.json`；匹配候选：`<ROOT>/candidates_ccdy/<date>.json`。
  适合「游玩攻略」（旅游专列/红色文旅/民宿）、「知识大学」（非遗/文博/古建）、「美食探店」（美食文化深度稿）。
- 七个脚本都自动剔除时政/政策/领导人相关文章（人民日报用 `config.json → exclude.patterns`；
  健康报网/科普中国/天气网/旅游报/中新网/文化报各有额外的行政/通报类标题正则），这些**不得改写**

### 2. 选题（两种模式必须拆成两批、互不重叠）
合并读 `candidates/<date>.json`、`candidates_jkb/`、`candidates_kp/`、`candidates_wx/`、
`candidates_ct/`、`candidates_cn/`、`candidates_ccdy/` 七份（2026-10-28 起加入中新网与文化报；
**周更 8 天窗口时直接用
`scripts/merge_candidates.py --date <运行日期> --days 8` 合成 `candidates_merged/<运行日期>.json`，
选题只读这一份**），
按 `best_score` 排序取前若干条（阈值 `config.json → account.min_score_to_write`），
再人工判断哪几篇能真正撑起四个主题。人民日报来源优先；健康报网/科普中国/中新网生活频道适合
「知识大学」「美食教程」，天气网与**中国旅游报**适合「游玩攻略」，
旅游报的文化/乡村频道也常出「知识大学」「美食探店」好题；
**中国新闻网**文娱频道的「寻味中华」系列是「美食探店」新富矿，
**中国文化报**补「游玩攻略」（旅游专列/红色文旅）与「知识大学」（非遗/文博）深度稿。

**选题分配硬规则（用户 2026-09-21 起，长期有效；2026-09-29 起篇数固定）**：
- 文章模式用稿 `drafts/<date>.json`，贴图模式用稿 `drafts/<date>-stickers.json`
- 同一个选题只允许出现在其中一份稿里：贴图写了 A，文章模式就绝不能再写 A，必须另找一篇（反之亦然）
- **周更目标 6 篇：文章模式 3 篇 + 贴图模式 3 篇**，两份稿的 articles 标题零重复
  （旧的「素材多各 2-3 篇、素材少各 1 篇」浮动规则已停用）
- **三大板块均匀分布（用户 2026-10-21 起，长期有效，最重要的一条）**：
  每批 = 文章模式 + 贴图模式**两份稿合计**，「美食（探店+教程）/ 游玩攻略 / 知识大学」
  三族要均匀，**不许某一族扎堆、其他族空缺**（用户 2026-10-21 原话：「文章要均匀，
  不要都是一类，其他都类型都没有」）。
  - 判定口径：两份稿 articles 合计计数，**每族至少 2 篇，且任一族的篇数不超过总篇数的一半**。
    例：一批 12 篇目标 4/4/4；允许 4/4/5（如用户点名要的热点稿恰好都属同一族，不可删）。
    周更 6 篇时按 2/2/2 配平。
  - 配平手段：先统计各族计数 → 缺哪族就从 `candidates_merged` 里补哪族；
    某族富余就删掉该族里最弱的一篇（硬事实最少、数据密度最低的那篇）。
  - 素材来源对照：**中国旅游报 ct 源是「游玩攻略」富矿**（乡村/文化频道尤其多）；
    人民日报与健康报网 jkb 适合「知识大学」；科普中国 kp 适合「美食教程」+「知识大学」。
    只写单一来源的批次最容易偏科，配平时优先跨源补。
  - 用户点名的热点稿（如钟南山抗衰、流浪狗咬伤）即使同族也不删，靠补其他族配平。
- **6 篇是目标不是硬指标（用户 2026-09-29 决定，长期有效）**。
- **素材窗口 = 运行当天 + 往前 7 天，共 8 天（用户 2026-09-29 13:55 起，长期有效）**：
  周更 7 天才跑一次，只用一天太薄。顺序是：先抓运行当天五源 → 达标候选不足 6 个时
  按「前一天 → 前两天 → … → 前 7 天」依次补抓（rmrb/jkb/kp 用 `--date <该日期>`；
  **wx 自带近 7 日过滤、ct 用 `--days 8`，这两源一次就覆盖窗口，不用按天补抓**）
  → **凑够 6 个可写选题即停**，别无谓抓满 8 天（kp 单日约 2 分钟）。
  窗口用完仍不足就按实际数量写，绝不降低标准凑数（不把一篇拆成两篇、不用缺硬事实的
  短稿充数）；缺口必须在汇报里写明缺在哪个模式、缺几篇、为什么缺。
- **多日合并用脚本**：`scripts/merge_candidates.py --date <运行日期> --days 8`
  把窗口内「每天 × 五源」的候选去重、按 `best_score` 降序合成
  `candidates_merged/<运行日期>.json`，选题只读这一个文件。
  选题时优先挑时效性不强的（科普/文化/非遗/常识类）旧素材；榜单、活动预告、
  假期数据这类强时效稿尽量只用最近 2 天的。
- 目录名/文件前缀**统一用运行日期**（不是见报日期）；该篇 `source.page` 里保留
  真实见报日期供溯源；精读原文要取**见报日期**那份 `raw_*/<见报日期>.json`。

挑选题前先 dump 原文全文精读（**关键词直接从命令行传，不要维护 `_pick.json`**）：

```bash
& '<PY>' '<ROOT>\scripts\_dump.py' --date <日期> --kw "关键词1,关键词2" [--out <ROOT>\_pickbody.txt]
```

> 注意（2026-10-09 修）：`_dump.py` 的 `SRC_DIRS` / `--src` 默认值**曾漏掉第五源 `ct`（中国旅游报）**，
> 导致旅游报候选无法 dump 精读。已补入，默认值现为 `rmrb,jkb,kp,wx,ct`。若发现旅游报 dump 不到内容，
> 先查这里。另外 `_dump` 是**标题包含匹配**，关键词要与标题原文完全一致（如「呼伦贝尔」能命中、
> 「呼伦贝尔赏秋」可能命中不到）；一次可多传几个词，未命中的静默跳过，看输出行数确认。
> 关键词写进 `--kw` 时含逗号会截断，词里别带标点。

要挑「有具体人物、具体地点、具体数字」的稿子，改写才有细节可写。

### 3. 改写（核心）
写入两份文件：文章模式 `<ROOT>/drafts/<date>.json`、贴图模式 `<ROOT>/drafts/<date>-stickers.json`，结构相同（两份的选题按上面硬规则错开；顶层 `related` 填当天另一份稿的标题，互相导流）：

```json
{
  "date": "YYYY-MM-DD",
  "account": "吃喝玩乐GOO",
  "disclaimer": "",
  "source_note": "选题灵感来自{page}当日《人民日报》公开报道，内容为本号原创改写。（仅内部留档，不渲染进任何成稿——用户 2026-09-29 起）",
  "related": ["🏝️ 游玩攻略：…", "🧠 知识大学：…"],
  "articles": [{
    "theme": "美食探店|知识大学|美食教程|游玩攻略",
    "title": "公众号标题（数字+地域+情绪词）",
    "subtitle": "一句话副标题（点出反差，不解释）",
    "lead": ["导语段1", "导语段2"],
    "sections": [{"h": "名词：卖点", "p": ["段落", "- 列表项以 - 开头"]}],
    "tips": ["划重点 1", "2"],
    "ending": "金句收尾",
    "images": [{"src": "output/<date>/images/xx.png", "caption": "AI 生成配图"}],
    "source": {"title": "原标题", "page": "第X版：某某", "url": "..."},
    "tags": ["#话题1", "#话题2"]
  }]
}
```
格式样板：`<ROOT>/drafts/2026-09-11-demo.json`（已按账号指纹写好的成品）。

**每篇必须补 `wx_title`（短标题，≤30 字）**：公众号建稿（言序）标题上限 30 字，比公众号后台更严；
长标题仍写在 `title` 里给长图文 HTML 用。缺 `wx_title` 时 `build_yanxu_payload.py` 会按标点
智能截断并告警——补上更稳妥。

**改写硬规则**（`config.json → rewrite.rules` 是权威版本）：
- 只借用**事实**，句子结构必须完全重写；不得出现与原文连续 15 字以上相同的片段
- 口语轻松：称呼「你」、多用短句和设问、可加生活观察，但**不得编造**数据、人名、机构、研究结论
- 政策原文、领导人表述、社论观点：不改写、不引用、不评论
- 健康类内容（健康报网来源常见）只做生活科普，不写诊疗建议，可提醒「具体问医生」
- 文末**不出现**任何来源声明（规则 F，2026-09-29 起）；`source.page` 仅内部留档，
  格式约定：健康报网写「健康中国·健康报网《标题》」，科普中国写「科普中国·<频道>《标题》」，
  科学辟谣写「科普中国·科学辟谣《标题》」，天气网写「中国天气网《标题》」，
  中国旅游报写「中国旅游报·<频道>《标题》」；
  drafts 顶层 `source_note` 需兼容各种来源表述

**写完必须跑改写重合自检（别凭手感判断）**：

```bash
& '<PY>' '<ROOT>\scripts\_overlap_check.py' --date <日期>
```

逐句比对成稿与原文，报出所有连续 15 字以上重合的片段。FAIL 就逐处改写
（**保留硬数字，换句式**）直到 PASS。历史经验：首跑常有 30+ 处，多集中在专名密集句和
原文短语上；改完一般只剩专名/术语级重合，可接受。日期用 `--date` 传参（旧版硬编码日期是坑）。

### 4. AI 原创配图
用 `ImageGen`（注意：会消耗额度，需提前告知用户）。**两种模式的配图逻辑完全不同（用户 2026-10-19 强调）**：

| 模式 | 形态 | 配图 |
|---|---|---|
| **文章模式**（`drafts/<date>.json`） | 普通公众号长文章，**文字为主、图做点缀** | 每篇 **3 张**：主图 1 张（导语后）+ 文中点缀 2 张（插在小节之间）。**绝不能变成整篇图片拼接** |
| **贴图模式**（`drafts/<date>-stickers.json`） | 图片消息，**整篇全是图卡** | 每篇按卡数配 8-10 张，全部进 `bg_images[]` |

- 文章模式的 3 张图要**内容不同、对应不同小节**：主图给整体场景，点缀图分别给「怎么挑/怎么做」
  「现场什么样」这类能单独成画面的段落；写进 drafts 时给每张点缀图加 `"after": <小节序号(1-based)>`，
  `build_html.py` / `build_yanxu_payload.py` 会照它插到对应小节末尾（不给 `after` 就按小节数均匀落点）。
- `size` = `1536x1024`，`quality` = `high`，`output_dir` = `<ROOT>/output/<date>/images`
- prompt 结尾统一加「画面无任何文字」，避免生成乱码文字
- **贴图稿要配足相关配图（用户 2026-09-22 要求，长期有效）**：张数目标 = 该稿贴图卡数（通常 8-10 张/篇）。
  封面复用该稿 `images[0]`，其余全部写进该文章的 `bg_images[]` 数组（结构与 images 相同）；
  **bg_images 顺序要跟文章叙事/小节内容一一对应**——build_stickers 按顺序轮换铺图，第 N 张卡吃第 N 张背景，
  顺序对了「万楼小节就配万楼图、热线小节就配热线图」。参考成品：`drafts/2026-09-22-stickers.json`。
- 生成后按顺序重命名为 `01_*.png` / `02_*.png` / `03_*.png`，与 drafts 里的 `src` 对应（两份稿共用
  `output/<date>/images/`，文件名别撞车）。**必须按生成时间顺序并逐张核对图片内容再命名**，
  不能按文件名排序（中文长文件名排序不可靠，曾把图和文章对错过）。
- **批量归位用脚本，不要手工改名**：ImageGen 输出的文件名 = prompt 前 ~30 字 + 时间戳，
  所以只要**每个 prompt 开头放一个全组唯一的关键词**（如「花椒鸡」「草原天路」），就能自动归位：

  1. 生成时 prompt 开头写唯一关键词，`output_dir` 指向 `output/<date>/images_raw`
  2. 写一份映射文件 `<ROOT>/_imagemap_<日期>.json`：`{"唯一前缀": "01_jiangjin_huajiao.jpg", ...}`
     （前缀照 ImageGen 实际文件名核对，目标名按 `01_/02_` 顺序前缀排）
  3. 跑 `& '<PY>' '<ROOT>\scripts\_rename_images.py' --src output/<date>/images_raw --dst output/<date>/images --map <ROOT>\_imagemap_<日期>.json`

  2026-09-28 实测 21/21 全中。归位后再对照图片内容抽看一两张，确认映射没错。
- **压缩 + 裁水印（用户 2026-09-18 / 2026-10-19 要求，长期有效）**：生成后跑
  `& '<PYPILLOW>' '<ROOT>\scripts\compress_images.py' --date <日期>`
  把 PNG 压成 JPEG q88（约 2MB→300KB），drafts 的 src 自动改为 .jpg，原 PNG 备份到 `images/src_png/`；
  2026-09-21 起脚本会自动扫 `drafts/<日期>*.json` 全部稿件（文章模式 + 贴图模式两份一起同步），
  也可用 `--drafts a.json,b.json` 显式指定；
  **2026-10-19 起转 JPEG 前会自动裁掉底部 8.5%**（1536x1024 → 1536x937，1024x1536 → 1024x1405），
  去掉 ImageGen 右下角的「AI生成 / WORKBUDDY>」水印。
- **补裁已压缩的历史图（用户 2026-10-19）**：`compress_images.py` 只处理 `.png`，
  已经压成 `.jpg` 的旧图要另跑
  `& '<PYPILLOW>' '<ROOT>\scripts\strip_ai_watermark.py' --date <日期>`
  （`--ratio` 可调，默认 0.085；原图备份在同目录 `_wm_orig/`，重跑幂等，不会越裁越少）。
  **裁完必须重渲染**：`build_html.py`（图片是 base64 内嵌的，不重渲染 HTML 里还是旧图）
  与 `build_stickers.py`（图卡用背景图）；payload 走本地路径，不用重建。
- **TinyPNG 二次压缩（可选增强）**：config.json 的 `tinypng_api_key` 有值时，compress_images.py 会自动把
  每篇的 AI 配图再过一遍 tinypng.com 智能压缩（再省 20-40%）；免费档 500 张/月，只给 AI 配图用，
  图卡不走去 API（周更 6 篇约 40+ 张卡必超额）。无密钥/超额/断网自动退回本地结果，流水线不中断。
  用户在 https://tinypng.com/developers 免费注册拿 key，发给助手或自己填进 config.json 即可。

### 5. 渲染 HTML
```powershell
& '<PY>' '<ROOT>\scripts\build_html.py' --drafts '<ROOT>\drafts\<date>.json' *> '<ROOT>\build.log'
```
产出 `<ROOT>/output/<date>/`：
- `index.html`（当日目录）
- `N_栏目_标题.html`（每篇一个，图片 base64 内嵌）

注意：渲染前检查 `output/<date>/` 有没有**旧的选题 HTML**（比如选题换过、或旧流水线留下的同日文件），
有就先删掉——build_html 只新增不清理，残留文件会混进交付目录。

#### 微信官方排版规范校验（2026-12-07 新增，推送前强制）

依据微信开放文档《公众号编辑器插件开发规范》（2026-08-26）+ 官方校验仓库 `wechatjs/verify-article-structure-spec`。
`build_html.py` 已按官方规范生成（正文不设 font-family、img 带 data-w、不用 !important/固定宽度/pre/start-end、
div 小圆点带 data-ignore-width 豁免）。渲染后**必须**跑本地校验：

```powershell
python scripts/check_wx_layout.py --date <date>   # 退出码非 0 = 命中官方阻断项，不许推送
```

校验项：font-family / !important / text-align:start,end / `<pre>` / line-height<font-size / 固定 width /
img 缺 data-w / height:0 / DOM 嵌套>15 层。命中阻断 → 改 `build_html.py` 模板重渲染后重跑；
提示项（如装饰元素固定宽度）不阻断但应尽快清零。详细规则见 `wechat-viral-article` SKILL 第六步。

#### 文章模式必须「文字为主」——这是微信能不能自动插广告的前提（用户 2026-10-19 强调）

**流量主的广告是微信自动插入正文的，不是我们手动插**；它只在图文消息（`article_type=news`、
有真实文字段落）里有机会出现。整篇图片拼接（文字烤进图里）或图片消息 `newspic` 没有文字节点，
**广告插不进去**。所以文章模式有硬指标，渲染后必须跑闸门脚本：

```powershell
& '<PY>' '<ROOT>\scripts\check_article_quality.py' --date <date>
& '<PY>' '<ROOT>\scripts\check_ad_space.py' --drafts '<ROOT>\drafts\<date>.json' --date <date>
```

| 指标 | 要求 | 不达标怎么办 |
|---|---|---|
| 段数 | **≥ 12**（每小节 2-4 段） | 回炉把小节拆细 |
| 单段长度 | ≤ 120 字（**建议 ≤90 字 / 手机 3 行**） | 拆段；段落长短要不齐（段长 CV≥0.40），别全写成 50–70 字齐整块 |
| 每篇字数 | **1100–1400 字**（闸门口径含 tips/ending/tags，软上限只提醒） | 精简到 1100–1400；低于 1100 补细节/实操建议 |
| 纯正文 | **≥ 1100 字**（lead + 各节 p，不含 tips/ending/tags） | 补正文，别靠标签凑字数 |
| 文中广告位 | **2 个合规**（前≥300 / 间距≥500 / 后≥300 字，按段落自动落点） | 跑 `check_ad_space.py` 看建议落点；微信在段落之间插广告，**禁止把第二个插点放在最后一节之后**（后面 0 字=插不进） |
| 每篇图片 | **≤ 3 张**（主图 1 + 文中 2，带 after 落点，上下留空行） | 多余的挪去贴图模式当背景图 |
| 小节数 | ≥ 4 | 重排结构 |
| 消息类型 | article_type=news（**不能是 newspic**） | 检查走的是文章模式还是贴图模式 |

**两个闸门都 FAIL（退出码 1）就不许推送**，必须回炉重写/重渲染。
微信官方门槛：正文 ≥600 字可插 1 个文中广告、≥1000 字可插 2 个；广告卡片前后各 ≥300 字、
两广告位间距 ≥500 字；单篇最多 2 个文中广告 + 1 个底部广告。篇幅收短后仍须满足这些条件。

### 5.5 发布前低创审核：v3 机械扫描 + 十问语义复审（2026-12-04 用户硬要求、2026-12-05 加固、2026-12-07 扩十问，推送前强制，不可跳过）

机械自检（`check_creation_originality.py` / `check_low_creation_v3.py`）和数字/段落闸门只查**格式与统计特征**：
数字组数、字数、正则命中、句长 CV、段落对称性、结构签名。
它们查不出「这篇哪句话是网上搜不到的」「有没有为命中正则而硬塞的别扭句子」「读起来像不像 AI 批量货」
「标题有没有夸大或隐藏关键信息」「未来日期有没有写官方公告口径」。
**每批生成后、推送前，必须再做一遍逐篇语义复审，发现风险就地微调，复审通过才推。每篇必须过审才许推送。**

```powershell
# 0. v3 机械风险扫描（R1–R18），退出码非 0 先改到过
& '<PY>' '<ROOT>\scripts\check_low_creation_v3.py' --drafts '<ROOT>\drafts\<date>.json' --check

# a. 生成逐篇复审卡（含自动抓取的核验线索：第一手候选句、含数字句、开头3句、小节标题、source、traffic_type）
& '<PY>' '<ROOT>\scripts\low_creation_review.py' prepare --drafts '<ROOT>\drafts\<date>.json' --date <date>

# b. 逐篇读正文，对十问逐项作答，写成结论 JSON（路径任意，如 output/<date>/review_result.json）
#    十问：①增量问 ②洗稿问 ③数字问 ④正则痕迹问 ⑤同质问 ⑥AI味问
#          ⑦过时信息问 ⑧标题诚实问 ⑨真人主导问 ⑩推流适配问（详见 low-creation-guard §4.5）
#    status：pass=通过 / adjusted=已微调（必须写 note 说明改了什么）/ na=不适用（须在 note 说明理由）
& '<PY>' '<ROOT>\scripts\low_creation_review.py' fill --date <date> --result '<ROOT>\output\<date>\review_result.json'

# c. 校验：有 pending、或 adjusted 未复跑机械闸门 → 退出码 1，不许推送
& '<PY>' '<ROOT>\scripts\low_creation_review.py' check --date <date>
```

**微调闭环（关键）**：任一问标 `adjusted`，先改 `drafts/<date>.json`，然后**依次重跑**
`check_creation_originality.py` → `check_low_creation_v3.py` → `check_article_quality.py` → `check_ad_space.py`
→ `build_html.py` → `build_yanxu_payload.py`，
全部通过后再重跑 `low_creation_review.py check`。微调后不复跑闸门 = 视为没复审。

**十问判定参考**（详见 `~/.workbuddy/skills/wechat-low-creation-guard/SKILL.md` §4.5）：

| 问 | 通过标准 | 不通过怎么微调 |
|---|---|---|
| ①增量问 | 能指出一句「网上搜不到但可核验」的话，属四型之一（反向增量/二次计算/多源交叉/清单化） | 补一句可核验的折算/劝退信息/清单，禁止编造亲历 |
| ②洗稿问 | 与 source 无连续 ≥15 字相同，未保留原文核心逻辑只换词 | 按场景重排，改叙事视角，不逐句对译 |
| ③数字问 | 每个数字有「据…发布」来源或自行折算并注明，无编造 | 补来源；查不到出处的数字删掉 |
| ④正则痕迹问 | 无为命中 FIRST_HAND 正则而硬塞的别扭句 | 删掉改成人话，宁可留 ⚠ 复核也不造句子 |
| ⑤同质问 | 同批开头3句/小节结构/标题句式/跑道互不雷同；**无全批统一「划重点+最后」双章骨架**；段落长短不齐 | 换结构（时间线/问答/场景）、换标题句式、给每篇写 ending_style |
| ⑥AI味问 | 无套话、夸饰、无源归属、密集「不是A而是B」对举；句长 CV≥0.35、段长 CV≥0.40 | 删套话，补具体场景/口语，改说人话，拆长句/并短句 |
| ⑦过时信息问 | §8：未来日期、票价、放假、停运写明「以届时官方公告为准」；无已失效口径/价值衰减旧闻 | 补公告口径；删除失效政策引用 |
| ⑧标题诚实问 | §5.3.3/5.3.4：标题不夸大严重程度、不隐藏关键信息制造悬念、与正文中心思想相符 | 改成具体场景/第一人称式，标题里的数字正文须有来源 |
| ⑨真人主导问 | 运营规范 3.27：AI 只做选题/框架/资料，核心观点与主体内容人工深加工；不做脚本托管批量群发；不虚构人设；不靠技术手段规避检测 | 人工重写核心段落、补独立判断；发布走人工确认；裁水印/去 AI 字样合规靠提高信息增量而非隐藏来源 |
| ⑩推流适配问 | 官方《推荐功能与内容创作指引》四真：有具体痛点/可执行方案（非纯情绪）、标题前15字含真实搜索词、有「转给家里人」的理由（省钱/防坑/家人）；traffic_type 已标注且全批单类不过半；无导购语 | 补一个可执行动作/清单；标题前半句埋搜索词；补家人场景句；删导购语 |

**自检 0/0 ≠ 一定安全**：脚本通过只是入场券，十问逐项的人工语义判断才是防线。
`check_low_creation_v3.py` 只是「机械性风险检测器，不是 AI 鉴定器」（借鉴 dsh-style-detector 的定位声明），
分数低不等于能通过平台判定。

- `build_html.py` 另会在小节之间埋 `<!-- AD_SLOT_n -->` 注释锚点并输出 `output/<date>/ad_slots.json`，
  那只是「文字节点位置清单」，方便人参考或日后对接自营/互选广告；**日常不需要手动插广告**。
- `scripts/insert_ads.py` 是**可选**的手动插广告工具（自营/互选广告位），正常流水线不用跑。
- 贴图模式（整篇图片）插不了广告，定位是纯内容分发/拉新，营收靠文章模式。

### 6. 交付
用 `present_files` 打开当天的 HTML 让用户预览（优先 `index.html`）。
告知用户：打开后全选复制 → 粘贴进公众号编辑器；图片若未带上，从 `output/<date>/images/` 手动插入。

### 7. 贴图模式（与长图文同一套流程，但用独立稿、选题错开）
**每次运行都要产出长图文和贴图两种模式**——这是定时任务的固定要求（周更，每周一 08:30），不要等用户开口。
**长图文固定 3 篇、贴图固定 3 篇，两者选题必须互不重叠（用户 2026-09-21 硬要求，2026-09-29 起固定篇数）**：
贴图用 `drafts/<date>-stickers.json`，文章模式用 `drafts/<date>.json`，同一个选题只能出现在其中一份里。
把贴图稿渲染成公众号「图片消息」的一组竖版图卡（不消耗 AI 额度，本地 Pillow 绘制）：

```powershell
& 'C:\Users\Administrator\.workbuddy\binaries\python\envs\default\Scripts\python.exe' `
  '<ROOT>\scripts\build_stickers.py' --drafts '<ROOT>\drafts\<date>-stickers.json' *> '<ROOT>\stickers.log'
```

- Pillow 已装在 venv `C:\Users\Administrator\.workbuddy\binaries\python\envs\default`（系统 Python 没有装）
- 产出：`<ROOT>/output/<date>/stickers/<序号>_<主题>/01.jpg...`（1080x1440，3:4，JPEG q88 压缩存储，均张约 200KB，方便上传；脚本会自动清理旧 PNG 卡）+ `post_text.txt`（发布文案）
  脚本 main 会自动在 `stickers/` 下生成总预览页 `index.html`（图卡 + 发布文案直接内嵌 HTML，file:// 双击即可看，无 fetch/CORS 问题）。不要手写预览页。
- **背景规则（用户 2026-09-21/09-22 要求，长期有效）**：
  - **所有卡片（不只封面）的背景都必须是与文章内容相关的图片**：封面用该稿 `images[0]`，
    其余卡片由 build_stickers 自动轮换铺 `images[] + bg_images[]`，禁止再默认铺通用纹理背景。
  - bg_images 张数以凑满卡数、每卡一图为目标（通常 8-10 张/篇）；确实配不齐时允许复用（脚本轮换保证不相邻重复）；
    完全无相关图才回退通用背景池。
  - **禁黑底**：金句卡和尾卡也不用深色底，与正文卡一样走浅色奶白蒙版（alpha=168，背景能看清轮廓）+ 深色文字。
  - **封面必有图**：配图缺失时回退通用背景图池并压暗色渐变保证白字可读，绝不许纯黑/纯色底。
  - 渲染完成后抽查每组 01.jpg（封面）、中间一张和最后两张卡，确认背景是相关图片、无黑底。
  - 通用背景图池 `<ROOT>/assets/bg/bg_*.png` 仅作兜底；背景图裁剪用 `align="top"`（裁掉 AI 水印所在的底部）。
  - 新增通用背景图要求：竖版 1024x1536、完全虚化/材质纹理、无文字无人物、低对比大面积留白。
- 卡片序列：封面（AI 配图铺底+标题）→ 开唠（导语）→ 正文卡（每节约 1-2 张，数字自动高亮）→ 划重点 → 尾卡（关注+标签，**无来源说明**）
  - **不出金句卡（用户 2026-09-28 起，长期有效）**：`card_quote` 调用已在 build_stickers.py 中停用——
    一张卡只放一句话、零新增信息。收束金句只保留在长图文文末。收尾固定为
    **划重点卡 + 尾卡**两卡，这两张必须保留（干货汇总 / 涨粉钩子 + 话题标签）。
- **贴图视觉升级（P0 + P1 + P2，2026-10-26 落地，默认生效）**：参考小红书/微信小绿书爆款设计，已在 `build_stickers.py` 实现并默认开启，**新稿无需额外操作**：
  - **P0 封面钩子 + 角标**：每篇贴图稿可选填 `cover_hook`（标题上方金色高亮数字/结果短句，如"29家免门票·72条公交0元"）与 `corner_tag`（左上主题色胶囊角标，如"秋日限定"）；不填则沿用旧封面。
  - **P0 清单卡**：划重点卡升级为「◆ 收藏清单」卡——主题色方框 + 白色对勾 + 大字号 + 宽松行距，便于读者截图收藏。
  - **P1 内页序号徽标**：每节正文卡标题前自动生成主题色圆形 + 中文圈号 ①②… 序号徽标（续卡同号），替代模糊页码水印，明确"第几节"。
  - **P1 路标符号**：每节标题前加主题色几何符号 ◆ 作视觉路标（替代彩色 emoji——PIL 字体渲染彩色 emoji 易成方块，几何符号视觉等价且稳定）。
  - **P1 字号三级拉大**：封面主标题 62 / 副标题 34 / 角标 27，与小标题 40 形成明显层级。
  - **P2 封面占位比控制**：封面文案带落在下半部「安全带」（画面高度 0.50~0.895）内垂直居中、长标题自动降档（62→56→50→46→42），保证文字块占封面 ≤40%、留白充足；超限时脚本打印 `[cover-ratio]` 告警供复盘。
  - **P2 设计规范文档**：完整视觉规范沉淀在 `docs/贴图视觉规范.md`（画布/安全区/配色/字号/水印/标签/卡片序列），与脚本顶部 `SPEC` 常量同步，作为改版单一真相源。
  - 向后兼容：未填 `cover_hook`/`corner_tag` 的旧稿渲染结果仍正常（仅缺钩子/角标）；P0/P1/P2 的通用改进（序号/路标/字号/占位比）对所有贴图稿统一生效。
- **AI 字样禁令（用户 2026-09-18 要求，长期有效，含全链路）**：长图文、贴图卡面、post_text.txt
  全部不得出现「本文图片由AI生成」等 AI 相关字样（build_stickers.py 尾卡与 post_text、
  build_html.py 文末均已不渲染；config.json 与 drafts 的 disclaimer 字段填空字符串）。
- **来源说明禁令（用户 2026-09-29 要求，长期有效）**：「选题灵感来自…公开报道，内容为本号原创改写」
  一律不进任何面向用户的产出（长图文、图卡、post_text、公众号 payload），避免被平台误判为
  AI 采集/洗稿。三个渲染脚本的来源段落已全部移除；drafts 的 source/source_note 仅内部留档。
- **post_text 首行短标题（用户 2026-09-18 要求，长期有效）**：公众号图片消息标题有长度限制，
  post_text.txt 第一行必须用 short_title() 压缩到 20 字以内（按标点切分贪心拼接，不硬截出病句）；
  完整长标题只用于长图文 HTML，不进图片消息文案。
- **排版自适应**（用户要求页面不能下半空白）：fit_text() 按 48→28 六档字号自动选档、段间距 26-96px 动态撑开、内容块在页内垂直居中；划重点/金句/尾卡同理。改排版时不要退回固定字号+顶部对齐。
- **贴图排版/文案新规（用户 2026-09-30 要求，长期有效）**：
  ① **不要章节标题**——「一图一句，往下翻」这类引导语 AI 味太重，贴图章节标题一律留空
  （build_yanxu_payload 贴图模式已改为 `title: ""`）。
  ② **尾卡默认不再生成**（`build_stickers.py`）：尾卡上的 @账号 与「#话题标签」画在**图片里
  没有流量推荐效果**，平台只认**文案里的 #标签**。图卡序列到「划重点」为止，
  需要旧尾卡才加 `--with-tail-card`。
  ③ **标签走文案**：`tags` 作为 paragraph 块跟在图卡后面（post_text 末尾同样保留标签行）。
  同类模板句（如「👉 左滑看图，带你看懂门道👇」）也不要写进 intro，改用内容本身的钩子。
  （2026-10-09 修：`build_stickers.py` 的 post_text 生成里曾残留硬编码的「👉 左滑看图，带你看懂门道👇」，
  与本条规则冲突；已删除该行。改完记得清旧卡重渲，只删 `0*.jpg` 会漏掉 10 号以后的残件。）
- 预览：`present_files` 一次展示 `output/<date>/index.html`（长图文）和 `output/<date>/stickers/index.html`（贴图）两个预览页

#### 「一张图讲透」特辑公式（用户 2026-10-30 定调，源自 10w+ 爆款参考）

用户发来的爆款参考：小红书「逐梦九零」的**《一张图学会买猪肉》**——单单一张图，
图上直接标注猪各部位叫什么，配标题+简短文字，破 10w 阅读。知识大学板块可以复刻这个公式：

- **形态 = 一张标注图 + 标题 + 简短文字**，重点全部画在图上（分割线直接画在食材身上、
  或箭头标在包装标签上），文字只做钩子和导读，不写长文。
- **选题标准 = 「天天见却记不清」**：人人买过/用过，但站在柜台前叫不出名、分不清差别。
  门槛越低、痛点越准、收藏率越高。
- **先罗列、后动笔**：候选主题先列表给用户挑（用户明确要求「罗列我来参考要写哪几个，
  你再进行文章编写」），不要自作主张直接写。

**候选题库**（已列给用户，按爆点排序）：
① 牛肉部位图解（牛腩/牛腱/西冷/眼肉/菲力…对应做法）② 羊肉部位图解（秋冬刚需）
③ 整鸡部位图解 ④ 虾的种类图解（基围虾/白虾/罗氏虾…价格差一倍）
⑤ 螃蟹部位能吃 vs 不能吃（蟹黄蟹膏/蟹腮蟹心蟹胃）⑥ 一瓶酱油的标签（生抽老抽/酿造配制/等级/钠）
⑦ 一盒酸奶的标签（发酵乳 vs 风味发酵乳 vs 乳酸菌饮料）⑧ 一袋牛奶的标签（巴氏/常温/复原乳）
⑨ 面粉筋度图解（高筋中筋低筋→面包馒头蛋糕）⑩ 肥牛卷真假对比（原切 vs 合成）
⑪ 大米图解（籼米/粳米/糯米+新陈辨别）。
推荐组合：牛肉 + 酱油（可与猪肉期组成「买肉系列」「厨房标签系列」让用户追更）。

**技术实现（已有先例，直接复用）**：
- `scripts/make_pig_map.py`（2026-10-28 建）：AI 出干净侧面食材插画 → Pillow 程序化标注
  （**中文文字必须程序画，AI 画中文会糊**）→ 输出 `output/<date>/images/`。
  butcher 图做法：分割线+区块名直接标在食材身上，区块名旁配一句用途小字。
- `build_stickers.py` 支持 `extra_cards` 字段：整图特制卡插在「开唠」之后（kind="extra"，
  盖页脚章、不加大页码水印）。
- 已踩过的坑：① 标注锚点按食材本体 (fx,fy) 定义，裁剪加留白后必须用 crop 前的缩放系数换算；
  ② 分割线要画成蒙版再与轮廓蒙版相乘（ImageChops.multiply），整片 RGB overlay+蒙版 paste 会把
  食材染黑；③ 贴图正文每节最后一段保持**单行短句（≤14字）**，否则会被右下角大页码水印压住。

### 8. 推公众号草稿（长图文 + 贴图都能走官方接口；用户 2026-09-30 选定贴图用言序）

> **【用户 2026-10-16 定调，优先于下面的历史方案】推送一律走言序连接器，不要自建"远程服务器"那一套。**
> 长图文与贴图都用言序 MCP：`list_wechat_accounts` → 图片用 `get_upload_channel` **逐张**换直链
> （ticket 一次性，一个 ticket 只能传 1 张；`curl -F "file=@<图>" "<upload_url>"` → `{"data":{"url":"..."}}`）
> → 直链写进 `--url-map <json>` 喂给 `build_yanxu_payload.py` → `create_article` → `publish_article`
> （`account_id` 实时查，`theme_id=blackgold`）。
> 用户认为云主机 / self-hosted runner / 自建静态图床"反而麻烦"，所以**不要**再把发布 `wechat_site` 当推送前置步骤；
> 微信官方接口通道（`wechat_draft_push.py`）保留作备份即可，不主动用。
> 素材窗口也跟着从宽收窄：用户 2026-10-16 要求"最近三天前到现在"的新闻就够（临时补跑时用 `--days 3`）。
>
> **【用户 2026-10-26 再确认】代理路线不通**：托管 runner 配 `WECHAT_HTTPS_PROXY` 推不进草稿箱
> （已实测），`.github/workflows/push-wechat-drafts.yml` 停用、仅留档。**云端一律不推箱子**，
> 推送只在本机走言序；`wechat_draft_push.py` 只在本机 IP 白名单内作备份。别再试代理、别再买服务器。
>
> **【用户 2026-11-11 最终定调，覆盖下方 10-30 旧规则】唯一通道 = 言序连接器 →「测试」号**
> 草稿箱一律走 **言序连接器**，推到公众号「**测试**」，
> `account_id = 4020260929892700078802757632`，`theme_id = blackgold`（曜金质感），
> **只进草稿箱、不群发**。用户原话：「直接通过言序连接器的测试账号推送就可以了」。
> - 不再要求绑定「吃喝玩乐GOO」；言序列表里没有该号时**不要停下等绑定**，直接用「测试」号。
> - 不走微信官方接口 `wechat_draft_push.py`（出口 IP 不在白名单，报 40164）；
>   不搞云主机 / self-hosted runner / 代理 / 自建静态图床。
> - `config.json → account.name = 吃喝玩乐GOO` 只是**内容人设定位**，不是推送目标号；
>   推送目标以 `config.json → publish` 为准。
> - 主推送脚本 `scripts/_yx_push.js --account 4020260929892700078802757632 --theme blackgold`；
>   图片直链走 `get_upload_channel` 逐张上传（ticket 一次一张）。
>   `_yanxu_push.js` 那套「按名字解析账号、找不到就 exit 2」的旧流程已废弃。
>
> **【用户 2026-11-24 硬规则】推送过的稿子绝不重复推送**（挑稿阶段就要排除，别只靠推送脚本兜底）：
> - **唯一权威去重库 = `data/pushed_articles.json` 的 `items[].title`**（由 `_yx_push.js` 每次推送成功后自动回写）。
>   另外兜底扫所有 `wechat_payload/*/_push_result*.json` 里的 `title`，两处并集才算「已推」。
> - **从历史候选池挑稿时，第一步就要用去重库过滤**：遍历 `drafts/2026-*.json` 的所有文章，
>   用 `wx_title`（短标题）与 `title`（长标题）两个字段做**标点归一化后**匹配去重库，命中即跳过。
>   归一化口径与 `_yx_push.js` 一致：去掉 `[\s，,。!！?？:：、≠=]` 再比。
> - **不要只靠 `_yx_push.js` 的去重兜底**：它只在正式推送时跳过重复标题，
>   但挑稿/合并/上传图床这些前置动作照样白做一遍（还浪费言序上传额度）。挑稿时就排除。
> - **重新推送 = 换标题建新稿**：言序没有删除工具，重复 `publish_article` 只会生成新版本、
>   草稿箱出现重复条目。确需重推必须改标题加后缀（如「2」）并说明原因，由用户自行删旧稿。
> - 实操可复用 `scripts/_analyze_candidates.py`（只读分析：已推排除数 / 未推达标候选 / 板块分布），
>   再据此挑稿合并；合并稿仍需过质量闸门（历史合集稿要先 `build_html.py` 补 `ad_slots.json`）。
>
> **【用户 2026-12-03 硬规则，最高优先级】言序里已有文章一律视为已推 + 去重库必须同步仓库**：
> - **用户原话**：「现在言序里面的文章都是推送过了，你要标记已推送，不要再重复推送了，同步到仓库
>   避免后续别的电脑也重复推送，同时写入到 skill 同步到仓库」。
> - **权威库范围扩大**：不再只靠 `_yx_push.js` 回写的 113 条。现在 `data/pushed_articles.json`
>   是**五源并集**（脚本 `scripts/sync_pushed_articles.py` 生成）：本地库 + 仓库 `daily/` 库 +
>   所有 `wechat_payload/*/_push_result*.json` + 所有 payload 标题 + `mcp_*/_manifest.json`。
>   2026-12-03 合并后共 **166 条**（旧库仅 113 条，仓库 daily 仅 97 条，另补回 8 篇推过但漏记的稿）。
> - **推送前必做**：任何写稿 / 挑稿 / 推送动作开始，先跑
>   `python scripts/sync_pushed_articles.py --check` 确认本地与仓库两处库一致（缺失必须为 0）；
>   若有缺失先 `--write` 再 `git pull/commit/push`。**别的电脑 clone/pull 后即拥有全部 166 条**，
>   不得再从零开始积累去重库。
> - **仓库两处库都要在**：`rmrb-picker-cloud/data/pushed_articles.json`（旧链路）与
>   `rmrb-picker-cloud/daily/data/pushed_articles.json`（当前生效 daily 链路）。
>   只更新其中一处，另一条链路的电脑仍会重复推送。
> - 标题归一化口径不变：去掉 `[\s，,。!！?？:：、≠=]` 后比较，与 `_yx_push.js` 一致。
>
> **【用户 2026-12-04 硬规则，最高优先级】每个推送批次的最后一步 = 去重库收口进仓库**：
> - **用户原话**：「每次提交时候都要记录到仓库，避免后续重复提交，我又要删除」。
> - 任何链路（`_yx_push.js` 直连 / MCP compose_article+publish_article / 其他电脑）推完一批，
>   **收尾必须跑** `python scripts/after_push_sync.py`：
>   a) MCP 推送不写本地库，要先补录：`python scripts/after_push_sync.py --add '[["标题","info_id"],...]' --batch <批次名>`；
>   b) 脚本自动做五源并集合并 → 写三处库（本地 + 仓库根 + 仓库 daily）→ git fetch/add/commit/push。
>   - **不收口 = 别的电脑重复推送 = 用户又要手动去草稿箱删**。收口不可跳过、不可只写本地。
>   - 脚本路径：本地 `人民日报日报/scripts/after_push_sync.py`，仓库 `scripts/` 与 `daily/scripts/` 各一份。
> - **言序无删除工具**：已进草稿箱的稿只能改标题后缀（如「2」）另建新稿，旧稿由用户自行删。
>
> **【用户 2026-12-04 定调】按账号跑道创作**：
> - 用户要求先分析账号的「跑道」，再写对应题材，过程中持续沉淀 skill 并同步仓库。
> - 微信文章搜索引擎搜不全（公开搜索只见单篇链接），**跑道分析以去重库 181 篇全量标题为准**，
>   量化脚本 `scripts/track_analysis.py`（本地项目内），结论文档 `docs/账号跑道分析.md`
>   （本地 + 仓库 docs/ + 本 skill 与 wechat-hot-topics 的 references/ 各一份）。
> - 跑道配比目标：**城市美食文化 30% / 食物真相 25% / 游玩攻略 25% / 知识大学 20%**；
>   名实偏差记录在案：账号自称「美食探店」主栏，实际以「一地一食一产业」的美食文化叙事替代探店
>   （AI 不可亲历、低创红线禁止编造亲历）。
> - **⚠️ 跑道只划选题范围，不是写作公式**（2026-12-04 反低创修订）：`docs/账号跑道分析.md` 的
>   「常见角度」不得批量套用；每篇结构由素材决定，对照 low-creation-guard 的合规信息增量四型
>   （反向增量/二次计算/多源交叉判断/可执行清单化），且不得为命中自检正则而造句子。
> - 选题时按当月时令切换题库（12 月：冰雪、腊味、流感、年终免票、消费避坑）。
>
> ~~【历史，2026-11-11 废止】用户 2026-10-30 曾定调「推送账号 = 吃喝玩乐GOO、禁止推测试号、
> 没有该号就停下让用户绑定」。因言序当前账号实际只绑定了「测试」号，11-05 起改推「测试」，
> 11-11 最终确认。不要再用这条旧规则卡住流程。~~
>
> **【用户 2026-10-30 定调②：两种模式形态，推送前必须核对】**
> - **文章模式 = 图文并茂的正常文章**：文字为主体，配图 ≤3 张（主图 1 + 文中 2），
>   `article_type=news`。**绝不能把文章模式做成整篇图片拼接**——文字烤进图里就没有
>   文字节点，微信流量主的广告插不进去（广告由微信自动插，见上方 2026-10-19 硬指标）。
> - **贴图模式 = 多图**：`newspic` 图卡组（8-10 张/篇），只有贴图模式才允许"每张卡都是图"。
> - 推送前对每个 payload 自查一遍：文章模式 payload 的正文必须是文字段落块、图 ≤3；
>   若发现文章模式被渲染成图片墙，回炉重做，不许推送。
>
> **【2026-10-28 补充】言序限流与直连兜底**：
> ① 言序**一小时窗口内最多 3 条发布任务进行中**（`ret 10001`），第 4 篇起要等任务完成——
>    分批推时每篇间隔几分钟，或轮询重试（`_yanxu_push.js` 支持断点续推）。
> ② 旧会话调不到言序 MCP 工具时，可直连 `https://toolsvip.cn/mcp`（streamable-http，
>    Bearer 用本机 connector 凭据解密，脚本 `人民日报日报/scripts/_yanxu_mcp.js`，图上传 `_yanxu_upload.js`，
>    建稿发布 `_yanxu_push.js`）。言序绑定的账号名以 `list_wechat_accounts` 实时返回为准。
>
> **【2026-12-14 补充】言序工具可用但异步发布不落地 → 官方直连兜底**（与上一条「工具没注册」是不同场景）：
> - `compose_article` 成功、`publish_article` 返回 `async=true, status=0, version_created=true`，
>   但**等满 10 分钟**微信 `draft/batchget` 仍不见新稿（言序无独立发布状态查询工具）→ 判定言序异步队列故障。
> - 改用本机官方直连 `wechat_draft_push.py` 兜底：
>   ① `--check` 验通道；② 用 `_mcp_to_direct_<日期>.py` 把 MCP 扁平 blocks payload 转成
>   `chapters[].blocks[]`（`image.data.url`→`image.url`，图片保持公网 URL 由 `read_image` 下载），
>   payload 里直接写 `author=吃喝玩乐GOO`（直连 draft/add 能设作者，免事后改）；
>   ③ 逐篇 `--payload <直连payload>`，返回 media_id 即落地；④ `draft/batchget` 核验草稿数=旧数+篇数、作者全对。
> - **重复风险**：言序那批 info_id 若稍后异步补落地会同标题重复；兜底前已确认 10+ 分钟未落地，
>   若后续草稿箱出现重复，删作者=「测试」的言序版、留作者=吃喝玩乐GOO 的直连版。
> - 去重库 `after_push_sync.py --add` 照常回写。

**两条通道并存**（用户 2026-09-30 选定）：
- **长图文 → 微信官方接口**（`scripts/wechat_draft_push.py`，不依赖言序、可上云）：
  ```bash
  & '<PY>' '<ROOT>\scripts\wechat_draft_push.py' --payload-dir '<ROOT>\wechat_payload\<日期>'
  # 一条命令同时推 *_article_*.json（图文）和 *_stickers_*.json（图片消息）
  # --check 验通道 / --test 发测试稿 / --dry-run 只组装
  # --list 列草稿（title+media_id） / --delete <media_id> 删草稿
  # --sticker-dir 手工指定图卡目录（默认自动找 output/<日期>/stickers/<编号>_*）
  ```
  前提：① `config.local.json → wechat.appid/appsecret`（或环境变量，
  **不要把 secret 写进 config.json**，它会同步到云端仓库）；② 调用机公网 IP 已进
  公众号后台白名单——**以报错里的 IP 为准，别信 curl ifconfig.me**（代理会给出假出口）。
  坑：`draft/add` 的 `thumb_media_id` **对 news 必填**（留空报 `40007 invalid media_id`），
  对 newspic 不需要；正文图必须先 `media/uploadimg` 换成微信域 URL，外链会被过滤。
  **正文排版硬要求（用户 2026-09-30 提「没段落感、小标题和正文堆在一起」后的定稿）**：
  微信只认**内联 style**——`class`、`h1~h6`、`ul/li` 的默认样式会被压平，裸 `<p>/<h2>`
  推上去就是一坨没分层的纯文本。所以 `wechat_draft_push.build_html` 里每个块都自带
  style，全部用 `<section>`（样式常量 STY_* 在脚本顶部，改样式只动那里）：
  · 小标题 = 左侧 4px 色条 `#c0522f` + 18px 加粗 + 上间距 30px，与正文拉开层级；
  · 正文段落 = 16px / 行高 1.85 / 段间距 18px / 两端对齐；
  · 导语 = 浅米色 `#fbf5ef` 圆角卡片，首句加粗；图片居中 + 灰色小字图注（alt）；
  · 清单 = 逐条 `1. 2. 3.` 编号 section（不用 ul/li）；`#话题标签` 行 = 14px 灰色。
  改样式后可先出本地预览核对再推：
  `& '<PY>' '<ROOT>\scripts\build_wechat_preview.py' --payload-dir '<ROOT>\wechat_payload\<日期>'`
  → 生成 `output/<日期>/wechat_preview.html`（复用同一套样式，模拟手机宽度）。
  **草稿字段（用户 2026-09-30 要求顺便填）**：`author`（≤16 字，显示在标题下方）默认取
  `config.local.json → wechat.default_author`（现为「吃喝玩乐GOO」），可用 `--author` 覆盖；
  `digest` 取 payload 的 abstract；`content_source_url`（= 后台「原文链接」/阅读原文跳转）
  默认**留空**——本号是原创改写不是转载，没有原文可指，要填就设
  `default_source_url` 或 `--source-url`。
  **「创作来源」无法自动化**：微信这个字段（内容由AI生成 / 素材来源官方媒体 /
  剧情演绎 / 个人观点）**没有开放接口字段**，`draft/add` 里根本没有对应参数，
  只能在后台发布前手动勾选，且发布后不可改。**AI 辅助创作的稿子建议发布时勾
  「内容由AI生成」**，这是平台合规要求，需在交付时提醒用户。
- **贴图 → 言序**（用户 2026-09-30 选定，**非技术必需，仅习惯**）：言序是把稿件按
  **图片消息**形态推送，需要它自己的后端出口 IP `47.107.252.81`（言序客户端 →
  设置 →「发布服务器」里显示）在公众号 IP 白名单里，否则报
  `获取接口凭证失败… errcode=40164`。**白名单支持多个 IP，换行分隔一行一个**
  （支持 /8 /16 /24 段，上限 200 个），并可同时放本机 IP 与言序 IP。
  **注意**：`draft/add` 其实支持 `article_type="newspic"`（图片消息，最多 20 张、
  首图即封面、`image_media_id` 必须走 `add_material` 永久素材）——2026-09-30 已实测
  8 张图卡推送成功，所以**贴图不再必须依赖言序**；`wechat_draft_push.py --payload-dir`
  已能一并推贴图。言序那条随时可作备份通道。
  （newspic 的 `author`/`digest` 微信不回填，`draft/get` 里为 null，属正常。）
  **言序排错（2026-09-30 实测，两步坑按序排除）**：
  ① `ret 52004 / errcode 40164` → 言序后端出口 IP `47.107.252.81` 没进白名单；
  ② `ret 52005 / errcode 40125` → 言序客户端存的 AppKey 是**重置前的旧密钥**，
  一个 AppID 同时只有一把有效 AppSecret，**重置后必须同步更新言序**。
  判定法：本机 `--check` token OK 而言序报 40125，就是言序那把过期，不是微信侧问题。
  修好后重推会返回 `status=1`（同步完成）+ `media_id`；图 >2 张则走异步（pending）。

完整细节见 `<ROOT>/公众号草稿推送说明.md`，这里只列要点。

**连接器的 MCP 工具只在会话启动时注册** —— 若 `list_wechat_accounts` 调不到，
说明连接器没在本会话加载（例如刚绑定完），直接结束并说明「草稿未推送」，
**不要反复重试**，让用户新开一个对话即可。

```bash
# a. 出 payload（同时把当天图片同步进图床目录）
#    base-url 带不带 <日期> 都行（脚本 2026-09-29 起自动归一化，统一补日期段）
& '<PY>' '<ROOT>\scripts\build_yanxu_payload.py' --drafts '<ROOT>\drafts\<日期>.json' \
     --mode article --base-url https://goo-wechat-assets.app.workbuddy.host/<日期> --stage-dir '<ROOT>\wechat_site'
& '<PY>' '<ROOT>\scripts\build_yanxu_payload.py' --drafts '<ROOT>\drafts\<日期>-stickers.json' \
     --mode stickers --base-url https://goo-wechat-assets.app.workbuddy.host/<日期> --stage-dir '<ROOT>\wechat_site'
# b. 发布 wechat_site 目录（同一链接复用），再用 curl 抽查图片返回 200
#    （沙箱里 while-read 循环批量 curl 会全部 000，属沙箱限制；逐条 curl 是通的）
# c. list_wechat_accounts 拿 account_id / default_theme_id（一律用实时返回，不用历史 ID）
# d. 逐个 create_article（payload 顶层扁平，勿再包一层）记录 info_id
# e. publish_article 推草稿（多公众号时必须传 account_id）
```

- **MCP 注册时机（2026-09-29 实测更新）**：绑定连接器后**新开的会话**里工具就能用。
  先用 ToolSearch 查 `mcp__yanxu__*`，查得到就直接推；只有当前会话确实查不到时
  才走「让用户新开对话」。同一会话里已用过的 yanxu 工具，**会话重启/摘要后可能再次失效**
  （deferred 索引不保留），此时不要反复 ToolSearch，直接结束本次推送并让用户新开对话。
  确认失效的信号：ToolSearch 返回的全是无关工具（cloudservice / sheetagent 等）。
- **言序没有修改/删除文章的工具**（只有 list_wechat_accounts / list_theme_styles /
  create_article / publish_article）。已进草稿箱的稿子**改不了**，只能重新建稿并发布
  一份新的，标题加后缀（如「2」）便于用户区分，由用户自行删除旧稿。
- **作者字段「测试」问题（2026-12-05 用户要求改「吃喝玩乐GOO」）**：
  言序 MCP 的 create_article / compose_article / publish_article **均无 author 参数**，
  「作者：测试」是言序按绑定账号名自动填的，**推送时无法覆盖**——不要试图在 payload
  塞 author 字段（会被忽略）。真正能改的是微信官方接口 `draft/update`：
  脚本 `scripts/fix_draft_author.py --dry-run`（列出作者=测试的草稿）/ `--apply`（批量改）。
  前置：公众号后台 → 设置与开发 → 基本配置 → IP 白名单，加入本机公网出口 IP，
  否则报 40164（config.local.json 已配 appid/appsecret/default_author=吃喝玩乐GOO，
  该文件本机专用、不入 git）。**2026-12-05 白名单已加、通道实测通（token OK / draft/count=7）**，
  当天 7 篇作者已全改成「吃喝玩乐GOO」，正文/图片完好。
  **🔴 每批推送后必跑（用户 2026-12-05 定调，替代每次手动改作者）**：
  言序 push 完成后 → `<PY> scripts/fix_draft_author.py --apply`（把本批作者从「测试」
  改成「吃喝玩乐GOO」，只改 author 不动正文/图/摘要）→ 跑 `--dry-run` 复查残留 0 篇。
  出口 IP 会变（家用宽带），若报 40164 就把报错里的新 IP 加进公众号白名单再跑。
  draft/update 幂等：已改成目标作者的稿不会被重复处理。
- **publish_article 不存在"查状态"用法**——重复调用会
  生成新版本并再发一次（version+1、新 publish_id），草稿箱会出现重复条目，
  异步发布（正文图 >2 张，status=0 pending）宁可等也不要重发验证。
- **同步 / 异步的分界（2026-09-29 实测）**：正文图 **≤2 张走同步**，直接返回
  `media_id` + `status=1` + `async=false`，当次即可判定成功；**>2 张走异步**，
  返回 `media_id=null` + `status=0` + `async=true`，只能靠 `publish_id` 事后在
  言序后台看发布记录。日报的**长图文**（1 张正文图）属同步，**贴图稿**
  （8 张图卡）属异步——贴图推完当场看不到成功，别因此重试。
- **theme_id**：「测试」公众号没有默认样式，首次 publish 必须传 theme_id，
  本号选定 `blackgold`（曜金质感）。若不传会报 ret=10001。
- **长图文收尾章节标题用「最后」**（脚本已改）；之前推送过的「写在最后」版本不必重推。
- **来源行去重**：drafts 的 `source.page` 常写成「媒体《标题》」全串，脚本
  （build_stickers.source_ref / build_yanxu_payload.source_line）会把内嵌标题剥掉
  再拼一次，包括「（服务窗）」这类前缀变体；若看到《x》《x》连排，先查这里。

- 产出：`<ROOT>/wechat_payload/<日期>/<日期>_article_N.json` 与 `_stickers_N.json`。
- **封面必须用文章自己的图（用户 2026-09-29 要求，长期有效）**：`cover_img` 一律填本篇文章
  自己的配图 URL，**不允许留空**（留空会落到言序系统默认封面，用户已明确不要）。
  - 长图文：用 `images[0]`（脚本已处理）。
  - 贴图：用本组第一张图卡 `stickers/<组号>/01.jpg`（脚本已处理；此前漏传过）。
  - 手工建稿时若发现 cover 为空，先补 `cover_img` 再推送。
- 硬约束：**标题 ≤30 字**（用稿件 `wx_title` 短标题，长标题仍走 `title` 给长图文）、
  **摘要 ≤100 字**、封面 ≤2MB、正文图 ≤1MB。超限会被言序直接拒绝。
- **图片必须是服务端可访问的 http(s) URL**（MCP 在云端，读不到本机路径）→ 用
  `wechat_site/` 静态站当图床。暂存时图卡组目录会改写成纯数字（`stickers/1/`），
  避免中文目录名产生百分号编码 URL。
  备用路径：言序 `get_upload_channel`（scene=cover|body）返回一次性上传 URL，
  `curl -F "file=@<图>" "<upload_url>"` → `{"data":{"url":"https://…/xxx.jpg"}}`，
  拿到直链后给 `build_yanxu_payload.py` 传 `--url-map <json>`（本地路径→直链）即可，
  可不依赖静态站。本地流程默认仍走静态站 `--base-url`。
  **ticket 是真正的一次性**（2026-09-30 实测）：一个 ticket 只能成功传 **1 张**，
  第 2 张起返回 `{"ret":10001,"msg":"上传通道无效或已过期"}`。必须「取一次票 → 传一张」
  循环 N 次，不能拿一个 ticket 跑 `for` 循环。
- 推的只是**草稿箱**（可删、不群发），但仍是真实写入外部系统的动作：建议建稿后先把
  「标题 + info_id + 目标公众号名 + 主题名」复述给用户，再发布；用户已明确说
  「直接推到草稿箱」时可跳过复述。
- **官方通道也会撞 IP 白名单（2026-10-09 实测）**：`wechat_draft_push.py` 在 dry-run 阶段
  就报 `40164 invalid ip 113.88.65.67, not in whitelist` —— 说明**本机出口公网 IP 变了**
  （家宽/办公网 IP 会漂移），原来放行的 IP 已失效。此时不要反复重试，直接：
  ① 把报错里的 IP 加进公众号后台白名单（支持多行/IP 段），或 ② 新开会话让言序连接器注册后走言序。
  报错里的 IP 才是真出口，**不要用 curl ifconfig.me 判断**（代理会造假）。
  - **言序是官方通道故障时的兜底，且能一次吃下全部 6 篇（2026-10-09 实测）**：
    本机 IP 漂移导致官方接口不可用时，3 篇长图文 + 3 篇贴图可以**全部**改走言序，
    参数直接复用 `wechat_payload/<日期>/*.json`（该 payload 本来就是为言序设计的），
    publish 时带上 `theme_id=blackgold` 与 `account_id`。结果：长图文 1 张正文图 →
    同步成功（status=1）；贴图 7/8 张 → 异步 pending（publish_id），别重试。
- **`--mark` 标记「本周完成」必须在推送成功回读之后**（2026-10-09 教训）：产出完就
  `--mark` 会把推送失败的周也写成已完成，下周不会补跑，等于静默丢稿。
- 失败照实记录（体积超限 / 标题超字 / 多账号未指定 / 401 授权失效需重连），
  **不影响**前面已产出的本地 HTML 与图卡。
- 已知坑：
  - **节奏与篇数（2026-09-29 起）**：定时任务为**周更**（每周一 08:30），每次固定
    文章模式 3 篇 + 贴图模式 3 篇。`config.json → account` 里的键已改名：
    `max_articles_per_day` → **`articles_per_mode: 3`**，并新增 `run_cadence: "weekly"`；
    `publish_time` / `signature` 也已从「每天早上8点」改成周更口径。找不到旧键属正常。
  - **`rewrite.rules` 里已删除「必须保留文末选题来源声明」**（与规则 F 冲突），
    若在旧文档/旧笔记里看到这条，以规则 F 为准。
  - drafts **顶层**的 `disclaimer` 空串；`source_note` 仅内部留档，**不渲染**（用户 2026-09-29 起）
  - 微软雅黑无 emoji 字形，卡片文字里不要用 emoji（会渲染成方框）
  - 卡内正文单卡上限约 175 字，超长段落按句号自动拆卡
  - **重跑贴图前必须清空全部旧数字卡**：`glob("0*.jpg")` 只覆盖 01-09，10 以后的旧残件会漏删，
    导致目录里卡数多于本轮生成数、卡数与角标对不上。用 Python `os.remove` 遍历 `[0-9][0-9].jpg`。
  - **drafts 里 `images[].src` / `bg_images[].src` 必须先写 `.png`**：`compress_images.py` 只认 .png
    才转 JPEG 并回写 src；直接写 .jpg 会被整体跳过（日志显示 "nothing to compress"），
    贴图封面随后会因找不到图回退黑底。
    若稿已指 .jpg 而磁盘上还是 PNG（上次压缩中断），跑
    `scripts/_reset_src.py --date <日期>` 还原成 .png 再压。
  - **贴图划重点卡注意标签重复**：tips 里同一规则拆两条时别共用同一前缀
    （2026-09-29 出过「不喂食」×2，已改「不递签」）。
  - **sections 的段落字段名是 `p`**（不是 `paras`）：`{"h": "小标题", "p": ["段1", "段2"]}`。
  - 用 Bash 跑脚本时重定向写 `> log 2>&1`；`*>` 是 PowerShell 语法，在 bash 下会被 glob 展开，
    argparse 会收到乱七八糟的文件名而报错。PowerShell 的 `*>` 日志是 UTF-16，Read 前要转 UTF-8。
  - 删文件一律交给 Python 的 `os.remove`，不要用 shell 删除命令。

## 执行位置：**本机 WorkBuddy 客户端**（2026-09-29：小程序「云上模式」已否决）

桌面端「自动化」是**本地执行**——配置存在本地客户端、以当前登录身份发起任务、只访问
指定工作目录。硬条件是：**电脑开机不休眠 + 客户端运行且已登录 + 网络通**；关机就不跑，
且错过的时间点**不补跑。**

2026-09-29 评估过迁到微信小程序「云上模式」（官方云端执行，不依赖本机开机），
已做到可下载资产包的程度，**最终决定不迁，维持本地跑**，相关产物已清理：

- 已删：`cloud_pipeline_prompt.md`、`scripts/pack_cloud_assets.py`、
  `wechat_site/_pipeline/`（资产包 + manifest）、`fonts/`（Noto Sans SC）
- 保留：`build_stickers.py` 的**跨平台字体解析**（本机仍解析到微软雅黑，行为不变）、
  `build_yanxu_payload.py` 的 `--url-map`（向后兼容，本地不传即走原 `--base-url` 路径）

> 云端沙箱若只装 `pip install pillow` 就能跑完整条流水线（其余全标准库）；
> 图片公网化可直接用言序 `get_upload_channel` 拿直链，**不需要**自建静态图床（见上文第 7 步）。

## 云端备料工程（GitHub Actions，2026-09-29 建）

### 脱离本机的正确做法：云主机 + self-hosted runner（2026-09-30 定案）

想让「推送」也上 GitHub、不再依赖本机开机，**唯一干净的路线是固定公网 IP**：

- 微信取 token（含稳定版 `stable_token`）**强制 IP 白名单**，官方文档明确
  「白名单内的 IP 才可以调用获取接口调用凭据接口**或获取稳定版接口调用凭据接口**」；
- GitHub 托管 runner 出口 IP 有 **5859 个 IPv4 CIDR**（`api.github.com/meta` 的 actions 字段），
  填不进白名单，也没有开放接口能自动改白名单 ⇒ **Actions 直连微信不可行**；
- 故：买一台轻量云主机（2核2G 约 ¥45/月，Ubuntu 22.04，自带固定公网 IP）→
  装 GitHub self-hosted runner → workflow 写 `runs-on: self-hosted`。
  编排/定时/日志/代码仍在 GitHub，只有 job 跑在云主机，白名单填它这一个 IP 即可。

已就绪的产物（2026-09-30 提交 `7cd88b3`）：

- `.github/workflows/weekly-selfhosted.yml`：备料 → 配图 → payload → 推送一条龙；
- `scripts/build_yanxu_payload.py --local-images`：图片块写**本地相对路径**（无图床也能跑），
  配合 `wechat_draft_push.read_image`（http 走网络、其余读本地盘）直接上传微信；
- `docs/RUNNER_SETUP.md`：选购、runner 安装（`svc.sh install/start`）、中文字体
  （`apt install fonts-noto-cjk`，否则图卡出方块）、白名单、Secrets、排错对照。

切换时必须**停掉 weekly.yml 与本机周一任务**，否则两边同一时点各出一份。
云端没有言序 MCP（凭据只在本机客户端），所以云端贴图走官方 `newspic` 通道。

## 云端备料工程（GitHub Actions，2026-09-29 建）

**本地仍是权威执行方**，云端只做「出内容」，**推送永远回本机**——两个绕不过的限制：

1. **言序凭据取不到**：它是 MCP 连接器，凭据由客户端加密托管
   （`~/.workbuddy/app/connector-keys/`，AES-256-GCM），脚本/云端都拿不到明文 API。
   （和 1688 那套踩过的坑一样：连接器连上 ≠ 脚本能跑。）
2. **微信官方接口要 IP 白名单**：Actions 是动态出口 IP，白名单不可能每次改。

工程位置：`C:\Users\Administrator\WorkBuddy\rmrb-picker-cloud`（已 `git init`，未 push）

| 环节 | 云端 | 本机 |
|---|---|---|
| 五源抓取 + 8 天窗口合并 / 选题 / LLM 改写 / 渲染 | ✅ | — |
| 配图 | 可选（未配则标 `needs_images`） | 缺图时补 |
| 出 payload、发布图床、建稿、推草稿 | — | ✅ |

- 触发：`.github/workflows/weekly.yml`，cron `30 0 * * 1`（北京周一 08:30，与本地主任务同时点）
- **幂等状态两边不互通（2026-09-29 纠正，务必注意）**：云端 pipeline **没有** `check_due`
  这一步，它读仓库里的 `data/seen_topics.json`（只做跨周**选题**去重），与本机的
  `state/weekly_state.json` 完全不相通。所以**电脑开机时周一 08:30 两边会各跑一份**，
  不是"谁先跑谁算"。启用云端后应**暂停本机主任务 + 两条巡检**，让云端当唯一生产者；
  想反过来（本机为唯一）就别开云端 cron。
- LLM 通道（`scripts/llm.py`，只依赖标准库，两档优先级）：
  自定义 `LLM_API_BASE/KEY/MODEL`（OpenAI 兼容 `/chat/completions`）
  > `CURSOR_API_KEY`（Cursor Cloud Agents API，**异步代理，非对话接口**）
- **GitHub Models 已废弃（2026-09-29 实测）**：`https://models.github.ai/inference/chat/completions`
  在 Actions 里返回 **HTTP 200 + 纯文本 `OK`**（`Content-Type: text/plain`），不是 JSON，
  六篇成稿全废。**更坑的是本机 curl 探测同一端点也返回 `OK`——本机代理会伪造 200**，
  本地"验证通过"是假阳性。**任何端点连通性都不能信本机 curl**，必须以 Actions 里的实际
  结果为准（做法：workflow 把探测输出写进文件并 push 回来，本机 `git pull` 后读，
  见 `.github/workflows/llm-test.yml` 与 `output/_llm_probe.txt`）。所以这条通道已停用。
- **Cursor API 不是 chat completions**（2026-09-29 按官方文档订正，文档见
  `cursor.com/cn/docs/cloud-agent/api/endpoints`）：base 固定 `https://api.cursor.com`，
  **Basic 认证**（`-u KEY:`），流程是 `POST /v1/agents`（创建代理并立即跑首轮）
  → 轮询 `GET /v1/agents/{id}/runs/{runId}` 直到 `FINISHED` → 读 `result`。
  两个坑：① 异步，且每次生成会在账号里新建一个代理；② `result` 可能是**摘要**而非完整正文，
  长文会残缺。出现这种情况就别用 Cursor 通道，改用自定义 OpenAI 兼容端点（DeepSeek 最便宜）。
  **`CURSOR_MODEL` 留空 = 创建代理时不传 model 字段、走账号默认模型（推荐）**——模型列表
  是动态的，硬编码 `composer-2` 已实测 400 invalid_model（被 composer-2.5 取代）；
  可用 `GET /v1/models`（Basic 认证）查当前可用 ID，llm-test workflow 已会自动打印。
  **创建代理的 POST 响应实测 62.8s**——超时必须放宽（已设 240s，60s 会 TimeoutError）；
  `result` 字段是最终回复全文（不是摘要），长文可用。2026-09-30 自检已通过：
  文本/JSON 调用均 ~62s 返回正常。
- **想彻底摆脱本机的唯一干净路径**（2026-09-29 评估，2026-09-30 已落地脚本）：
  调**微信官方接口**推草稿（`scripts/wechat_draft_push.py`，无需言序、任意机器可跑）。
  链路：`stable_token` → `material/add_material`(封面·永久素材) → `media/uploadimg`(正文图)
  → `draft/add`。正文图**必须换成微信域 URL**，外链会被过滤。
  **硬约束（2026-09-30 查证官方文档）**：获取 token 的接口**强制校验 IP 白名单，稳定版
  `stable_token` 也一样**，非白名单 IP 报 61004/40164 —— 所以 **GitHub Actions 不能直接推**
  （出口 IP 动态）。上云只有两条路：
  ① **self-hosted runner**：workflow 仍归 GitHub 编排，job 跑本机，白名单填本机公网 IP
     （家宽 IP 会变，要重填）；② **固定 IP 中转**：租常开轻量云主机（¥30–60/月），
     Actions 把稿子发过去、由它调微信，才能完全脱机。
  权限坑：草稿箱接口一般号可用，但未认证/个人号可能 `48001 接口未授权`（先 `--check` + `--test`
  实测）；`freepublish`（直接群发）自 2025-07 起对未认证号已回收——我们只进草稿箱，不受影响。
  凭据走环境变量 `WECHAT_APPID` / `WECHAT_APPSECRET` 或 `config.json → wechat`，**不要回显**。
- 图像：默认**不复用**文本端点（`IMAGE_REUSE_LLM=1` 才复用），避免拿 LLM 端点刷 404
- 本机收尾：`python scripts/finalize_local.py --cloud <构件解压目录> --date <日期>
  --local-root <本地项目根>`，之后在会话里推草稿
- 调试：`python tests/mock_llm.py 8765` 起假 LLM，配 `SKIP_FETCH=1` 跑全流程（不消耗真 key）
  ；Windows 有代理时 127.0.0.1 也会被拦，需 `NO_PROXY=127.0.0.1,localhost`

**改动脚本要同步两边**：云端工程里的 `*_fetch / merge / build_* / config.json` 是从本地
项目复制的副本，改了本地记得同步过去，否则两边行为会漂移。
2026-09-29 已同步一处：两端 `config.json → exclude.patterns` 补了
`人民时评 / 时评 / 思想纵横 / 评论员 / 来论 / 权威发布`（原词表漏了评论栏目，
云端自动选题会挑到《人民时评》这类不该改写的稿子）。

**静态站发布不删远端文件（2026-09-29 实测）**：`wechat_site/` 重新发布时，本地删掉的
文件**不会**从线上消失（远端是快照式，且重新发布复用同一沙箱）。unpublish 再重新发布
也一样带回来。**唯一有效的清除办法**：本地放同名**空文件（0 字节）→ 发布覆盖 → 本地再删**，
线上该文件 `Content-Length` 即变 0。站点链接（域名前缀 `goo-wechat-assets`）重新发布后保持不变。

## 注意事项

- 合规底线：`exclude` 命中的时政类文章一律跳过，不因选题分数高而放行。
- **版权**：《人民日报》电子版声明内容仅供阅读研究，不用于商业目的。本流程定位为
  「借事实与选题角度重新创作」，不是洗稿——不得成段搬运。若用户要求大段照搬，
  明确提醒风险并拒绝执行该部分。
- **账号信息**：`config.json → account.name` 与 `signature` 首次使用前需用户填写。
- 周末与节假日《人民日报》仍出版但版面可能减少，脚本自动按 404 停止翻版。
