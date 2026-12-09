# Automation 3f078007 · 每日 2 篇推送执行记录

## 2026-11-17
- guard check=DUE（08:43 补跑），begin→done 全流程走完。
- 选题：游玩攻略（人民日报·走进传统村落，瑞金/高平/黄南）+ 美食教程（科普中国辟谣·土豆替主食）。
- 五道质检全 PASS（首跑 4 处 15 字重合，句内改写后通过，无需 before/after diff 回改）。
- ImageGen 6/6 成功（无 429），封面 cover_1/cover_2 独立生成并人工查验无乱码。
- 推送 2/2 published：info_id yx5020261117910452467010705408 / yx5020261117910452531800206336，media_id null + async true（正常）。
- used_topics/pushed_articles 已 commit+push（beaf240）。
- 备注：本机仓库根在 rmrb-picker-cloud（非 daily），git add 路径要带 daily/ 前缀；data/ 目录初始不存在时先从远端 pull。
- 09:58 巡检：guard check=DONE（count=2，08:54:40 完成），按规则立即结束，未写稿/未上传/未推送，未重复汇报。
- 11:16 触发：guard check=DONE（count=2，08:54:40 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 12:18 触发：guard check=DONE（count=2，08:54:40 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 13:19 触发：guard check=DONE（count=2，08:54:40 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 14:38 触发：guard check=DONE（count=2，08:54:40 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 15:39 触发：guard check=DONE（count=2，08:54:40 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 16:40 触发：guard check=DONE（count=2，08:54:40 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 17:41 触发：guard check=DONE（count=2，08:54:40 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。

## 2026-11-18
- guard check=DUE（09:51 正点触发），begin→done 全流程走完。
- 选题：游玩攻略（人民日报大国小村·天津蓟州西井峪石头村，51家民宿/50万人次）+ 知识大学（科普中国·痛风喝什么不能喝什么）。美食探店/美食教程当天素材不足（探店只有图片报道与APEC稿，教程类全是无硬数字短篇辟谣），用知识大学 1 篇补位（≤1 合规），缺口已在汇报说明。
- 首跑 overlap 9 处 15 字重合，句内改写后 PASS；改稿按 bounded，before/after diff PASS。注意：《成人高尿酸血症与痛风食养指南（2024）》全名 17 字必然撞 15 字红线，正文改为「2024 年发布的痛风食养指南」，书名号原名保留在 source.page 元数据——这是 15 字红线与引文保真的既定冲突解法。
- ImageGen 6/6 成功（无 429），封面 cover_1/cover_2 人工查验无乱码。
- 坑：compress_images.py 只处理 drafts 里 .png 结尾的 src；本次草稿直接写了 .jpg 导致 "nothing to compress"。解法：复制临时 drafts 副本把 src 改回 .png，用 --drafts 绝对路径跑一遍再删副本。
- 推送 2/2 published：info_id yx5020261118910832528343706624 / yx5020261118910832592155418624，media_id null + async true（正常）。
- used_topics/pushed_articles 已 commit+push（781286c）。
- 11:06 触发：guard check=DONE（count=2，10:04:47 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 12:07 触发：guard check=DONE（count=2，10:04:47 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 13:09 触发：guard check=DONE（count=2，10:04:47 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 14:15 触发：guard check=DONE（count=2，10:04:47 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 15:16 触发：guard check=DONE（count=2，10:04:47 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 16:18 触发：guard check=DONE（count=2，10:04:47 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 2026-11-18 17:19 巡检触发：daily_guard check 返回 DONE（当天 10:04 已推 2 篇），未重复执行。
- 2026-11-18 18:20 巡检触发：daily_guard check 返回 DONE（count=2，10:04:47 完成），当天额度已用，立即结束，未写稿/未上传/未推送。

## 2026-11-19
- guard check=DUE（08:22 触发），begin→done 全流程走完。
- 选题首选 臭鳜鱼(美食探店)+冰箱(美食教程)，第五道质检 --daily2 判板块配平 FAIL：探店/教程同属「美食」族，--daily2 要求覆盖≥2 个板块族（美食/游玩攻略/知识大学）。改稿：换入 矿坑公园(游玩攻略) 保 冰箱(美食教程)，臭鳜鱼 6 张图与 payload 作废重做（ImageGen 当日共用 9 张）。
- 新坑：compress_images.py 会把传入的 --drafts 副本 src 改写回 .jpg，第二次复用同一副本会 "nothing to compress"，须每次重新生成 .png 副本。
- 五道质检全 PASS（首跑 overlap 8 处，句内改写；换稿后再出 3 处，句内改写 + 保真 diff PASS）。
- ImageGen 9/9 成功（无 429）；封面 cover_1/cover_2 人工查验无乱码。
- 推送 2/2 published：info_id yx5020261119911175349550459904 / yx5020261119911175424221224960，media_id null + async true（正常）。
- used_topics/pushed_articles 已 commit+push（276cb57）。
- 10:58 触发：guard check=DONE（count=2，08:47:15 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 11:59 触发：guard check=DONE（count=2，08:47:15 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 14:08 触发：guard check=DONE（count=2，08:47:15 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。
- 15:09 触发：guard check=DONE（count=2，08:47:15 完成），当天已推，立即结束，未做任何写稿/上传/推送动作。

## 2026-12-05
- guard check=DUE（13:41 触发）→ begin 占坑。git pull 最新。
- 选题：美食探店（中新网·武汉中式漂亮饭，超30品牌/超300门店/七成中餐）+ 游玩攻略（人民日报·毛纳村雨林共生，3800亩/22天/1593管护员/3388亩茶园/22.08万人次）。两族配平，知识大学0篇，无历史重合。
- 五道质检：首跑 overlap 15 处 + style「答案藏在」1 处 FAIL；bounded 句内改写 18 处（改前/改后快照跑 check_shuorenhua diff PASS），重跑全绿。低创机械自检首因正文 998 字阻断，补一句 sourced 事实（卓曦瑶打卡）过 1058 字。
- 低创语义复审：六问逐篇 fill，#1 数字问/AI味问 2 处 adjusted（范围词在外地→在全国各地、推导强度下降、删无据推测），微调后重跑全部门禁+diff 全 0；low_creation_review check EXIT=0。
- ImageGen 6/6 成功（无 429），压缩转 JPG 走临时 .png drafts 副本；make_covers 出 cover_1/2 + square，人工查验无乱码。
- **第 7 步上传被硬阻断（未推送）**：`_yx_upload.js` 连配置端点 toolsvip.cn/mcp 连报 502（15 次退避）；curl 探测该域名不通，切 yanxuvip.cn 得 401。凭据 expiresAt=2026-11-25（已过期）。reconnect_plugin('yanxu') 报「未安装/未绑定」，list_installed_plugins 无连接器。按用户硬规则「推不出去如实汇报」，停止：未建 payload、未推送、未改作者、未写 used_topics/pushed_articles、guard 保持 running（不 done，供重连后补跑）。
- 素材与成品全部就绪：drafts/2026-12-05.json、output/2026-12-05/{images,covers,review_result.json}。用户需在连接器面板重连「言序」授权后，重跑第 7 步上传链路（纯上传无副作用）。
- **待办（跨会话）**：言序凭据过期 + 端点 502 是本机环境问题，非脚本 bug；重连后若仍 502，需确认 serverUrl 是否应从 toolsvip.cn 改为 yanxuvip.cn。
