---
name: wechat-hot-topics
description: 当要为「吃喝玩乐GOO」公众号补充选题、候选池枯竭、需要参考全网热门或同领域公众号爆款来选题写稿时使用。固化"热门+公众号对标→去重→筛选→成稿"的自有流程，产出可直接进流水线的新选题。触发词：补选题、找热门、参考公众号选题、候选池见底、推过的别再推、热门选题、对标爆款。
version: 1.0.0
agent_created: true
category: writing
---

# 公众号热门选题雷达（吃喝玩乐GOO 自有 skill）

##  purpose

把"参考热门内容 + 同领域公众号爆款来选题"固化成可复用的自有流程，解决两个反复出现的痛点：

1. **候选池枯竭**：只靠人民日报/健康中国/科普中国/天气网四源，去重后未推达标稿会用完（2026-11-30 只剩 13 篇、板块失衡）。
2. **重复推送**：历史稿来源混杂，靠临场写脚本去重不可靠。

本 skill 只负责**选题与去重**，成稿仍走 `rmrb-wechat-daily` 主流程（写稿/配图/质检/推送）。

## 何时触发

- 用户说"补选题 / 找热门 / 参考公众号 / 对标爆款 / 候选池见底 / 推过的别再推"。
- `_analyze_candidates.py` 显示未推达标稿不足一批（<10 篇）或板块失衡。
- 需要为下一批推送引入全新题材，而非翻历史存货。

## 一、硬去重（第一步，不可跳过）

**唯一权威去重库 = `人民日报日报/data/pushed_articles.json` 的 `items[].title`**；兜底并集 = 所有 `人民日报日报/wechat_payload/*/_push_result*.json` 的 title。

> **2026-12-03 用户硬规则**：言序里已有的文章一律视为已推、绝不重复推送。去重库已扩成**五源并集**
> （本机库 + 仓库 daily 库 + 全部 push_result + 全部 payload 标题 + MCP 清单，共 **166 条**），
> 并同步到仓库根 `data/pushed_articles.json` 与 `daily/data/pushed_articles.json` 两处。
> **换电脑先 `git pull`**，选稿前跑 `python scripts/sync_pushed_articles.py --check`（缺失必须为 0），
> 绝不要从零重建去重库——那会把 166 篇已推稿重新变成「可推」。

- 从任何来源拿到候选标题后，**先跑去重脚本**，命中即淘汰：

```bash
python scripts/hot_topics_scan.py --titles "标题1|标题2|标题3" --root "C:\Users\Administrator\WorkBuddy\2026-09-11-17-19-28\人民日报日报"
```

- 匹配口径：`wx_title` + `title` 两字段，去标点/空格后归一化比对；命中已推标题即跳过。
- **不能只靠推送脚本兜底**：挑稿/合并/上传图床会白做一遍，浪费言序上传额度。
- 确需重推同一题材：换角度改标题加后缀建新稿（言序无删除工具，重复 publish 只会产生重复条目）。

## 二、热门与公众号对标检索

按 `references/数据源与检索词.md` 的清单检索，用 WebSearch 的 `freshness` 参数控制时效：

1. **全网热榜层**：微博热搜、百度热搜、抖音/头条热点——抓"正在热"的城市/美食/游玩话题，`freshness=d` 或 `m1`。
2. **同领域公众号层**：本地生活/吃喝玩乐/城市探店/美食类公众号近 30 天爆款——学**选题角度与标题结构**，不抄正文。
3. **权威源兜底层**：人民日报、健康中国(健康报网)、科普中国、中国天气网——补知识大学/美食教程/游玩攻略，事实可核对。

> 检索到的是"素材标题/角度"，不是成稿。只借事实与角度，禁止与来源连续 15 字以上相同；禁止编造数据/人名/机构。

## 三、选题筛选（四条硬规则）

1. **板块配平**：三族 = 美食(探店+教程)/游玩攻略/知识大学。每族至少 2 篇、任一族不超过总数一半（见 config `theme_balance`）。补池时**缺哪族优先补哪族**。
2. **时效**：榜单/活动/节日类只用最近 2 天；常青题材(食材做法/生活常识/城市史)可放宽。
3. **合规**：时政、政策、领导人内容一律不碰（脚本已硬排除，人工再核一遍）。
4. **有硬数字**：优先有具体价格/客流量/年份/地名/人物的稿，爆款标题公式 = 数字/价格 + 地域 + 情绪词。

## 四、从选题到成稿

筛出的新选题按 `wx_title ≤30 字` 起草，写稿规范走主流程 references：

- 标题/开头钩子/结构：`rmrb-wechat-daily/references/爆款写法手册.md`
- 五拍成稿槽位：仓库 `docs/skills/viral-writing/SKILL.md`
- 写稿前确认 `data/pushed_articles.json` 已过一遍去重（见第一节）。

产出写入 `人民日报日报/drafts/<日期>-topics.json`（选题清单）或直接并入当日稿，随后：

```bash
python scripts/build_html.py --drafts <绝对路径>\drafts\<日期>.json
python scripts/check_article_quality.py --date <日期> --drafts <绝对路径>\drafts\<日期>.json
```

质检 FAIL 不进推送。

## 五、回写机制（每轮必做）

- 推送后把表现好的标题结构/选题角度记入 `references/爆款写法手册.md` 第 1、4 节。
- 新淘汰的重复标题仍留在 `pushed_articles.json`（脚本自动回写，勿手删）。

## 六、给其他 AI 的一段话

```
补选题先跑 hot_topics_scan.py 去重（pushed_articles.json 为权威库）。
按 references/数据源与检索词.md 抓热门+公众号对标，只借角度不抄正文。
筛选守四条：板块配平、时效、合规、有硬数字。
成稿走 rmrb-wechat-daily 主流程 + viral-writing 五拍，标题≤30字。
质检 check_article_quality.py FAIL 不推送。
```
