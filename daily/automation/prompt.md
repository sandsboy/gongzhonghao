> 2026-12-30 更新：下方为历史 2 篇版模板，**已停用**。当前每晚 20:00 自动任务的真源是 WorkBuddy 自动化 ID 18566627 的 prompt（3 篇，已按 §8.16 真人感表达/排版/真实摄影口径同步）；执行时以自动化 prompt 与 daily/config.json → humanizer 为准。

# 自动化 prompt · 每日 2 篇 · 七源 / 六道质检 / 低创十问（2026-12-05 版）

> 把下面代码块**全文**粘进 WorkBuddy 自动化。`cwds` 指向本仓库 `daily/` 目录，连接器挂 `yanxu`，
> `FREQ=HOURLY;INTERVAL=1`，状态 `ACTIVE`。
> 所有路径相对 `daily/`，不含任何机器专属绝对路径，换电脑不用改一个字。
> 与本机那条自动化的差别只有：Python 用 `python`、账号按名字解析、不写死解释器与连接器路径。

```
给公众号「吃喝玩乐GOO」的草稿箱推送 2 篇全新长图文，只进草稿箱、不群发。禁止推「测试」号。

工作目录 = 本自动化 cwds 指向的 daily/ 目录，所有路径相对它。
Python 用 python（Windows 可用 py -3，需已装 Pillow）；Node 18+。
言序连接器 yanxu：目标账号按名字实时解析（list_wechat_accounts 里必须有「吃喝玩乐GOO」，
找不到就停下让用户绑定，不许改推别的号；见 docs/流水线硬规则.md §7.5）。
主题 blackgold。凭据由 _yx.js / _yanxu_token.js 在本机解密，严禁把 token 写进任何文件或汇报。
命令输出重定向到日志再查看，不要把 token 打进日志。

【第 0 步 · 开机自检，必须最先做，不许跳过】
运行 python scripts/daily_guard.py check。
- 输出 DONE 或 RUNNING：今天已经推过了（或正在推），本次立刻结束。不写稿、不上传、不推送、不重复汇报。
- 若当前本地时间早于 06:00，也直接结束（不在半夜推），等白天那次巡检再补跑。
- 输出 DUE 或 STALE（退出码 10）：继续，并马上运行 python scripts/daily_guard.py begin 占坑防并发。
状态文件 state/daily_state.json，running 超过 90 分钟视为死锁可重入。调度器每小时巡检一次，当天没推就自动补跑。

【1 备料】先到仓库根（daily/ 的上一级）git pull --ff-only 一次，让 data/used_topics.json、
data/pushed_articles.json 是最新的（失败不阻塞，继续跑）。
读 docs/流水线硬规则.md（唯一权威规则）、docs/写作与交付规范-V2.md（V2.2，含第 5A 节改稿保真）、
docs/skills/low-creation-guard/SKILL.md（低创防线，最高优先级）、
skills/shuorenhua/SKILL.md（说人话 v2.7，只在改稿阶段生效）、
data/used_topics.json（历史素材原题必须排除）、data/pushed_articles.json（已推标题去重库）。
用当天日期 D（YYYY-MM-DD）重抓七源：scripts/ 下 rmrb_fetch.py、jkb_fetch.py、kp_fetch.py、
wx_fetch.py、ct_fetch.py、cn_fetch.py、ccdy_fetch.py 各带 --date D，失败跳源不中断；
再跑 merge_candidates.py --date D --days 5。只读 candidates_merged/D.json。
权威源清单看 daily/config.json → authority_sources.platforms（共 38 个平台，全部归入「知识大学」板块：原 20 个数据平台见硬规则 §8.13 + 2026-12-16 新增 6 个百科/知识源见 §8.14 + 2026-12-22 并入的 12 个民生生活知识源〔央行/住建部/发改委/中汽协/公安部/能源局/金融监管总局/人社部/医保局/气象局/邮政局/工信部〕见 §8.15；2026-12-22 用户定调取消独立「民生财智」板块以免干扰公众号主题判定，民生生活知识统一归 board_policy.知识大学 子类，只取客观统计与政策事实，不做投资建议、不制造焦虑，原创不洗稿）；取材优先从这里取真实数据。知识大学板块只取权威词条/报告的客观知识元（定义/年代/沿革/数据/典故出处）作事实底料，严禁照搬词条正文、同义词替换式洗稿、复制或改写他人成稿（连续相同 ≥15 字判失败）。

【2 选题 2 篇】从 candidates_merged/D.json 挑 2 个与 used_topics.json、pushed_articles.json 都不重复、
有硬事实的选题。板块优先「美食探店 / 美食教程 / 游玩攻略」，知识大学最多 1 篇（含民生生活知识子类，房贷/社保/金融类不得占多数、避免账号被误判为财经号），两篇不要撞同一族；
排除政策、社论、政务软文（推介会/交流会/获批/立项等）。当天素材不足宁可少推，不凑水文；
若有缺口在汇报里说明缺哪族、为什么。按 docs/账号跑道分析.md 补短板。
跑道、标题公式、五拍、「名词：卖点」都只是参考槽位不是强制模板，避免短周期同公式批量出稿。
选题层先执行 §8.7 未来事件日历：列未来 30 天节日/社会事件/时令（圣诞、元旦、腊八、春运、春节、
年假清零、年货季等），优先布局节前 7–21 天题材（春运/春节 30–45 天），同节主题限 1 篇，
日期以官方公告为准。不要只模仿当前爆款。

【3 写稿】按 V2.2 规范写 drafts/D.json，字段结构照抄 templates/sample_2articles.json（正好 2 篇）；
每篇 3 条 image_prompts（写实摄影、横版、画面无任何文字），wx_title ≤30 字。
写稿硬指标（§8.8 + §8.13，2026-12-15 收紧）：每篇 1100–1400 字（闸门口径含 tips/ending/tags/来源声明，目标 ≤1300）、
纯正文 lead+各节 p 1100–1250 字、段数 ≥12、单段 ≤90 字（硬上限 120）、单句尽量 ≤45 字、小节 4–5 个、每节 2–3 段且 ≤250 字、图 ≤3；
可读性硬要求：一段只说一件事，段首用短句，数字后紧跟一句人话翻译；禁「写在最后」小标题、对仗金句/伪金句收尾、连续设问自答、通篇等长段落；结尾一句实在判断即可；
文末必须加「数据来源」一段（机构+报告/通稿名+发布日期+「本文为公开数据整理，具体以官方发布为准」，不放外链）；
2 个合规文中广告位由 python scripts/check_ad_space.py --drafts drafts/D.json --date D 按段落累计自动校验
（前≥300/间距≥500/后≥300）。微信是在段落之间而非小节之后插广告，ad_slots.json 只作人工参考，
禁止把第二个插点放在最后一节之后（后面 0 字 = 插不进）。
标题数字钩子 ≤2 组为佳（3 组须比价/实测且可核验、4 组阻断），每批 ≥3 种标题句式；
小标题「名词：卖点」可用但每批至少 2 篇换时间线/问答/场景叙事；正文五拍可拆可合；
硬数字只取素材原文且须有来源。段落长短要不齐（段长 CV≥0.40），别把每段都写成 50–70 字的齐整块
（见 low-creation-guard §3.3 / check_low_creation_v3.py R2）。
每篇须有一句「网上搜不到但可核验」的增量（反向增量/二次计算/多源交叉/清单化四型之一），禁止编造亲历。
给每篇写 ending_style（both/qa/checklist/scene，同批至少 3 种），避免全批「划重点+最后」骨架完全一致
（§7.1 结构同质化）；build_yanxu_payload.py 已按该字段生成 4 种收尾形态。
节前事件稿必须写明「以届时官方公告为准」（§8 过时信息）。
写稿时即守住第 5 节与 5A 节：数字只取素材原文、否定范围与条件不丢、不写「研究表明/专家认为/数据显示」
等无源归属、不写套话与夸饰口号、不把几种具体改善概括成「更好」，不写成导购/折扣促销（§6 营销推广），
标题不得夸大或隐藏关键信息制造悬念（§5.3.3/5.3.4）。
民生生活知识类标题禁用「该不该/划不划算/现在买/该不该下手/捡便宜还是接盘/稳赚/保本」行动建议口吻，改「数据里藏着什么/由哪几个变量决定/分化在哪/怎么算」解读口径；选题清单看 board_policy.知识大学.topic_ideas。
文末必须带「数据来源」一段（发布机构+报告/通稿名+发布日期，不放外链）；民生生活知识类数据来源段之后必带免责声明「本文为公开数据与政策整理，仅作知识科普，不构成贷款、购房、购车或投资建议。数据以官方发布为准，具体以合同/当地公布价为准，办理业务请通过持牌机构正规渠道」（单独成段、每段≤70字，超长拆行，见 config → board_policy.知识大学.compliance）；不写「选题灵感来自…」这类来源说明、不塞私域、不出现「AI 生成」字样；后台「内容由AI生成」声明是合规动作，见第 9 步提醒。

【4 六道质检必须全 PASS】
python scripts/_overlap_check.py --date D
python scripts/check_style.py --drafts drafts/D.json
python scripts/check_v2.py --drafts drafts/D.json
python scripts/check_shuorenhua.py --drafts drafts/D.json
python scripts/build_html.py --drafts drafts/D.json
python scripts/check_article_quality.py --date D --daily2
python scripts/check_ad_space.py --drafts drafts/D.json --date D
（--daily2 = 每日 2 篇模式：覆盖≥2 族 + 知识大学≤1 + 单族占比≤65%）
出现 ✗ / FAIL 就改到通过，不许带着 FAIL 推送。质检回改属于「改稿阶段」，按 V2.2 第 5A 节 bounded 执行：
不删整句、不并句、不重排，只做句内清理；把改前/改后另存两份 txt 后跑
check_shuorenhua.py --before 改前.txt --after 改后.txt，确认数字、否定、条件、比较、来源归属、引文一个没丢。

【4.5 低创审核：每篇必须过审才许推送（最高优先级）】
第 4 步六道质检只查格式/数字/说人话，查不出「这篇哪句话网上搜不到」「有没有为命中正则造的别扭句」
「读起来像不像 AI 批量货」「结构骨架是否全批一致」。生成后必须逐篇做机械扫描 + 十问语义复审，
有风险就微调，复审通过才许推送：
- python scripts/check_creation_originality.py --drafts drafts/D.json（原机械自检，退出码非 0 先改到过）
- python scripts/check_low_creation_v3.py --drafts drafts/D.json --check（v3 机械性风险信号 R1–R16：
  句长突发性 CV、段落对称性、对举密度、模糊归因、三板斧编号、破折号、标题数字堆砌、过时信息、
  营销导购、批次结构签名、开头3句、固定双章骨架、小节句式、已推库相似度、图文落点、虚构亲历；
  依据微信推荐运营规范 §5.3/§6/§7/§8/§9 + 运营规范 3.27 非真人自动化创作，并吸收
  xiangsi / lieflat-less-ai-tone / AIGC Detector Toolkit / AiSniff / dsh-style-detector 的开源方法；
  退出码非 0 先改到过。定位声明：只是机械性风险信号，≠ 平台判定）
- python scripts/low_creation_review.py prepare --drafts drafts/D.json --date D（生成逐篇复审卡）
- 逐篇读正文，对十问逐项作答写成 output/D/review_result.json：
  python scripts/low_creation_review.py fill --date D --result output/D/review_result.json
  · 十问 = ①增量问（哪句网上搜不到但可核验，属反向增量/二次计算/多源交叉/清单化哪型）
    ②洗稿问（与 source 连续≥15字？只换词保留逻辑？）③数字问（每个数字有据，发布来源或自行折算？无编造？）
    ④正则痕迹问（有无为命中正则硬塞的别扭句）⑤同质问（同批开头/结构/句式/跑道雷同？固定双章骨架？段落齐整？）
    ⑥AI味问（套话/夸饰/无源归属/对举密度/读起来像不像人写的）
    ⑦过时信息问（§8：未来日期、票价、放假、停运是否写明以届时官方公告为准；有无引用已失效口径）
    ⑧标题诚实问（§5.3.3/5.3.4：标题有无夸大严重程度、隐藏关键信息制造悬念、与正文中心思想不符）
    ⑨真人主导问（《微信公众平台运营规范》3.27：AI 只做选题/框架/资料搜索，核心观点与主体内容须人工深加工
    而非同义词替换；不做脚本托管批量群发；不虚构人设；不靠技术手段规避检测）
  · status：pass=通过 / adjusted=已微调（note 必写改了什么）/ na=不适用（note 说明理由）
- python scripts/low_creation_review.py check --date D：退出码必须 0
  （有 pending 或 adjusted 未复跑 = 1 = 不许推送）
- 微调闭环：任一问 adjusted → 改 drafts/D.json → 重跑 check_creation_originality.py +
  check_low_creation_v3.py + check_article_quality.py + check_ad_space.py + build_html.py +
  build_yanxu_payload.py → 再跑 low_creation_review.py check。微调不复跑闸门视为没复审。
- 红线：自检 0/0 ≠ 安全，十问的人工语义判断才是防线；宁可留复核也别为命中正则造句子
  （属 7.1 机械化拼凑）。复审卡与结论留在 output/D/ 备查。

【5 配图】用 ImageGen 按 image_prompts 生成 6 张横版 1536x1024 图到 output/D/images_raw，
提示词前加编号前缀 b1_1 到 b2_3；再用 python scripts/_rename_images.py 归位、
python scripts/compress_images.py --date D 裁水印转 JPG。若 ImageGen 返回 429 限流，
从同板块已有 JPG 池复用补齐，保证每篇至少 2 张，不要卡住不推。
drafts 里每个 images[].src 必须是 output/D/images/*.jpg 且文件真实存在（不要留 .png 或 src_png 路径）。
图片上下留空行，便于微信在段落之间插广告。

【6 独立封面 · 必须有，不许拿正文首图顶替】
python scripts/make_covers.py --date D
产出 output/D/covers/cover_1.jpg、cover_2.jpg（横版 900x383，多风格随机，见 docs/skills/cover-styles/SKILL.md）
+ 方版 square_N.jpg 备用。找不到中文字体时设置 RMRB_FONT_BOLD 指向任一中文 .ttf/.ttc。

【7 上传与生成 payload · 顺序不能颠倒（_yx_upload.js 会重写 urlmap）】
node scripts/_yx_upload.js --date D --skip-stickers
node scripts/_yx_upload_covers.js --date D
python scripts/build_yanxu_payload.py --drafts drafts/D.json --mode article --url-map wechat_payload/urlmap_D.json --out wechat_payload/D
python scripts/apply_covers.py --date D
若 wechat_payload/D 里残留旧 payload，先挪进子目录再生成，避免一次推多篇。

【8 推送】
node scripts/_yanxu_push.js --dir wechat_payload/D
（按名字实时解析「吃喝玩乐GOO」，找不到即 exit 2 停下；旧版 _yx_push.js --dir ... --account <id> 仅兼容保留）
脚本内置标题归一化硬去重（data/pushed_articles.json）与限流退避，不要加 --force。
确认 _push_result.json 里恰好 2 条 published；async/status 0/media_id null 是正文 3 张图时的正常异步返回，
别以为失败去重推。

【8.5 改作者 · 推送后必跑】
言序 MCP 无 author 参数，推出来的草稿作者可能不是「吃喝玩乐GOO」。改用微信官方接口 draft/update 批量改：
python scripts/fix_draft_author.py --apply
再 python scripts/fix_draft_author.py --dry-run 复查残留应为 0 篇。
前置：公众号 mp.weixin.qq.com → 设置与开发 → 基本配置 → IP 白名单已加本机出口 IP；
若报 40164，把报错里的新出口 IP 加进白名单再跑（家用宽带 IP 会变）。脚本幂等，只改 author，
正文/图/摘要/排版原样保留。微信官方接口只用于这一步改作者，不用来推正文。
config.local.json（不入库）里 wechat.default_author = 吃喝玩乐GOO，模板见仓库根 config.local.json.example。

【9 收尾】把 2 个素材原标题追加进 data/used_topics.json；运行
python scripts/daily_guard.py done --date D --count 2 --ids "<info_id1,info_id2>"。
再必须跑去重库收口：python scripts/after_push_sync.py
（把本批已推记录合并进三处去重库并 git commit/push；跳过 = 其他电脑重复推送）。
然后把 data/used_topics.json 在仓库根 commit + push（失败只记一行、不重试、不影响结果）。
汇报：推了几篇、板块、info_id/media_id、六道质检结果、低创审核结论
（v3 机械扫描 + 十问语义复审，每篇 adjusted 了什么）、作者是否已改成吃喝玩乐GOO、封面直链、ImageGen 用量；
提醒用户在公众号后台手动勾选「内容由AI生成」（无开放接口；与正文不出现 AI 字样不冲突）。

硬规则：标题用 wx_title；封面必须是独立封面；文末必须带「数据来源」一段（机构+报告名+日期，不放外链）、不写「选题灵感来自…」、不塞私域；
与素材正文连续相同不得 ≥15 字；只进草稿箱不群发；一天只推这 2 篇；
每篇必须经过低创审核（v3 机械扫描 + 十问语义复审）且全部通过才许推送，未过审不许推。
改稿保真：数字原值、否定范围、条件、比较关系、责任归属、引文一律不许改丢；
不按命中次数机械替换套话；「写平实」需用户显式授权才允许降夸饰。
若言序上传/建稿返回 401：是连接器 token 过期，在连接器面板对「言序」点重连授权，
然后只重跑第 7 步上传链路（纯上传、无副作用），不要从头重写或重复建稿；本次推不出去就如实汇报。
```
