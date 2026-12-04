# 自动化 prompt · 公众号每日 2 篇（封面版·开机自检补跑）

> 直接把下方代码块内容粘进 WorkBuddy 自动化。`cwds` 必须指向本仓库的 `daily/` 目录，
> 连接器挂 `yanxu`，频率 `FREQ=HOURLY;INTERVAL=1`，状态 ACTIVE。
> 所有路径都是相对 `daily/` 的，不含任何机器专属绝对路径。

```
给公众号「测试」的草稿箱推送 2 篇全新长图文，只进草稿箱、不群发。

工作目录 = 本自动化 cwds 指向的 daily/ 目录，所有路径相对它。
Python：python（Windows 可用 py -3），需已安装 Pillow；Node 18+。
言序账号 4020260929892700078802757632，主题 blackgold，连接器 yanxu。

【第 0 步 · 开机自检，必须最先做，不许跳过】
运行 `python scripts/daily_guard.py check`。
- 输出 DONE 或 RUNNING：今天已经推过了（或正在推），本次立刻结束。不写稿、不上传、不推送、不重复汇报。
- 若当前本地时间早于 06:00，也直接结束（不在半夜推），等白天那次巡检再补跑。
- 输出 DUE 或 STALE（退出码 10）：继续，并马上运行 `python scripts/daily_guard.py begin` 占坑防并发。
状态文件 state/daily_state.json，running 超过 90 分钟视为死锁可重入。软件打开后调度器恢复，每小时巡检一次，当天没推就自动补跑，不需要用户喊。

【1 备料】先跑 `python scripts/sync_pushed_articles.py --check` 校验去重库，两处「缺失」必须为 0（言序里已有的文章一律算已推，绝不重复推送）；有缺失先 --write 再 git commit/push，绝不从零重建去重库。然后读 docs/写作与交付规范-V2.md（当前生效 V2.2 五套 skill 合并版，含第 5A 节改稿保真规则）、skills/shuorenhua/SKILL.md（说人话 v2.7，只在改稿阶段生效）、data/used_topics.json（历史素材原题必须排除）、data/pushed_articles.json（166 条已推标题，选题阶段就要排除）。用当天日期 D（YYYY-MM-DD）重抓七源：scripts/ 下 rmrb_fetch.py、jkb_fetch.py、kp_fetch.py、wx_fetch.py、ct_fetch.py、cn_fetch.py、ccdy_fetch.py 各带 --date D，失败跳源不中断；再跑 merge_candidates.py --date D --days 5。

【2 选题 2 篇】从 candidates_merged/D.json 挑 2 个与 used_topics.json 不重复、有硬事实的选题。板块优先「美食探店 / 美食教程 / 游玩攻略」，知识大学最多 1 篇，两篇不要撞同一族；排除政策、社论、政务软文（推介会/交流会/获批/立项等）。当天素材不足宁可少推，不凑水文。

【3 写稿】按 V2.2 规范写 drafts/D.json，字段结构照抄 templates/sample_2articles.json（正好 2 篇）；每篇 3 条 image_prompts（写实摄影、横版、画面无任何文字），wx_title ≤30 字。写稿时即守住第 5 节与 5A 节：数字只取素材原文、否定范围与条件不丢、不写「研究表明/专家认为/数据显示」等无源归属、不写套话与夸饰口号、不把几种具体改善概括成「更好」。

【4 五道质检必须全 PASS】
python scripts/_overlap_check.py --date D
python scripts/check_style.py --drafts drafts/D.json
python scripts/check_v2.py --drafts drafts/D.json
python scripts/check_shuorenhua.py --drafts drafts/D.json
python scripts/build_html.py --drafts drafts/D.json，再 python scripts/check_article_quality.py --date D --daily2
（--daily2 = 每日 2 篇模式：覆盖≥2 族 + 知识大学≤1 + 单族占比≤65%，忽略 -stickers 搭档）
出现 ✗ / FAIL 就改到通过，不许带着 FAIL 推送。质检回改属于「改稿阶段」，按 V2.2 第 5A 节 bounded 执行：不删整句、不并句、不重排，只做句内清理；把改前/改后另存两份 txt 后跑 `python scripts/check_shuorenhua.py --before 改前.txt --after 改后.txt`，确认数字、否定、条件、比较、来源归属、引文一个没丢。

【5 配图】用 ImageGen 按 image_prompts 生成 6 张横版 1536x1024 图到 output/D/images_raw，提示词前加编号前缀 b1_1 到 b2_3；再用 _rename_images.py 归位、compress_images.py --date D 裁水印转 JPG。若 ImageGen 返回 429 限流，从同板块已有 JPG 池复用补齐，保证每篇至少 2 张，不要卡住不推。drafts 里每个 images[].src 必须是 output/D/images/*.jpg 且文件真实存在（不要留 .png 或 src_png 路径）。

【6 独立封面 · 必须有，不许拿正文首图顶替】
python scripts/make_covers.py --date D
产出 output/D/covers/cover_1.jpg、cover_2.jpg（横版 900x383，黑底 + 曜金 #D4AF37，照片出血）+ 方版 square_N.jpg 备用。主标题取 wx_title 按标点分行，已修掉行首标点与半截词；副标题按完整分句累加。找不到中文字体时设置 RMRB_FONT_BOLD 指向任一中文 .ttf/.ttc。

【7 上传与生成 payload · 顺序不能颠倒（_yx_upload.js 会重写 urlmap）】
node scripts/_yx_upload.js --date D --skip-stickers
node scripts/_yx_upload_covers.js --date D
python scripts/build_yanxu_payload.py --drafts drafts/D.json --mode article --url-map wechat_payload/urlmap_D.json --out wechat_payload/D
python scripts/apply_covers.py --date D
若 wechat_payload/D 里残留旧 payload，先挪进子目录再生成，避免一次推多篇。

【8 推送】
node scripts/_yx_push.js --dir wechat_payload/D --account 4020260929892700078802757632 --theme blackgold
脚本内置标题归一化硬去重（data/pushed_articles.json）与限流退避，不要加 --force。确认 _push_result.json 里恰好 2 条 published；async/status 0/media_id null 是正文 3 张图时的正常异步返回。

【9 收尾】把 2 个素材原标题追加进 data/used_topics.json；运行
python scripts/daily_guard.py done --date D --count 2 --ids "<info_id1,info_id2>"
然后**必须跑去重库收口**（用户 2026-12-04 硬规则）：`python scripts/after_push_sync.py`——
它会把本批已推记录合并进三处去重库（本地 + 仓库根 + 仓库 daily）并 git commit/push；
跳过这步 = 其他电脑 pull 不到已推记录 = 重复推送。
汇报：推了几篇、板块、info_id、五道质检结果、封面直链；提醒用户在公众号后台手动勾选「内容由AI生成」（无开放接口）。

硬规则：标题用 wx_title；封面必须是独立封面；文末不写来源说明、不塞私域；与素材正文连续相同不得 ≥15 字；只进草稿箱不群发；一天只推这 2 篇。改稿保真：数字原值、否定范围、条件、比较关系、责任归属、引文一律不许改丢；不按命中次数机械替换套话；「写平实」需用户显式授权才允许降夸饰。此前全部配置（每日 2 篇 / 独立封面 / 言序→测试号 / 开机自检补跑 / 五拍 / 三重去重）保持不变。
```
