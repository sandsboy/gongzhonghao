# 自动化配置 · 每日 2 篇（2026-12-05 版）

`prompt.md` 里的代码块就是可直接粘贴的自动化 prompt，**所有路径都相对 `daily/` 目录**，
不含任何机器专属绝对路径，换电脑不用改一个字。

当前版本：**七源 · 独立封面 · 六道质检 · 低创十问 · 作者修正 · 去重库收口**。
对应规则见仓库根 `docs/流水线硬规则.md` §8.7 / §8.8 与 `docs/skills/low-creation-guard/SKILL.md`。

## 新建自动化（新电脑）

在 WorkBuddy 里新建定时自动化，字段照填：

| 字段 | 值 |
|---|---|
| 名称 | `吃喝玩乐GOO 每日 2 篇（七源·独立封面·六道质检·低创十问）` |
| 类型 | 周期性 recurring |
| rrule | `FREQ=HOURLY;INTERVAL=1` |
| 状态 | `ACTIVE` |
| cwds | 本仓库克隆下来的 **`daily/` 目录绝对路径** |
| 连接器 | `yanxu` |
| prompt | 复制 `automation/prompt.md` 代码块全文 |

> 频率是**每小时巡检**，不是每小时推 2 篇。prompt 第 0 步先跑 `daily_guard.py check`：
> `DONE` / `RUNNING` 立刻结束，`DUE` 才补跑，所以「一天最多 2 篇」由状态机保证，06:00 前不推。
> 平台调度器最小粒度 1 小时，实际效果是打开后最迟 1 小时内自动检测并补跑。

## prompt 里几个可移植化约定

- 工作目录 = 自动化的 `cwds`，不写死 `C:\Users\...` 或连接器 UUID；
- Python 用 `python`（Windows 可 `py -3`），不写死 WorkBuddy 内置解释器路径；
- 目标账号按**名字**实时解析「吃喝玩乐GOO」（`_yanxu_push.js`），不写死 account_id；
  找不到就停下让用户绑定，禁止改推「测试」号（硬规则 §7.5）；
- 规范读仓库内 `docs/流水线硬规则.md` / `docs/写作与交付规范-V2.md`，
  低创 skill 读 `docs/skills/low-creation-guard/SKILL.md`，不依赖目标电脑另外安装 skill；
- 成稿结构样例读 `templates/sample_2articles.json`，不依赖某天的历史 drafts。

> 本机实际运行的那条自动化（id `3f078007-eb4c-45c4-84bf-b4bb84a6cbd3`）与本模板规则一致，
> 只是 Python 路径写了本机专用解释器、推送用 `--account <id>`。**新电脑一律以本目录 `prompt.md` 为准。**

## 没有自动化能力时手动跑

按 `prompt.md` 第 0 → 9 步顺序执行即可，第一步仍是：

```bash
python scripts/daily_guard.py check
```

`DONE` 就别再推；`DUE` 再 `begin`，跑完 `done`。

## 验证是否接好

```bash
python bootstrap.py                                    # 环境自检
python scripts/daily_guard.py status                    # 看每天推了几篇
python scripts/check_article_quality.py --date <D> --daily2
python scripts/check_ad_space.py --drafts templates/sample_2articles.json --date <D>
python scripts/check_low_creation_v3.py --drafts templates/sample_2articles.json --check
python scripts/low_creation_review.py prepare --drafts templates/sample_2articles.json --date <D>
```

> 后三条是 2026-12-05 新增的**低创审核闸门**：`check_low_creation_v3.py --check` 退出码非 0，
> 或 `low_creation_review.py check` 非 0（有 pending / adjusted 未复跑），都**不许推送**。

推送结果在 `wechat_payload/<日期>/_push_result.json`（本机生成，不入库），正常应为恰好 2 条 `published`。
返回 `async / status 0 / media_id null` 是正文 3 张图时的正常异步写入，不是失败，不要重复调用发布接口。

## 推送后别忘了

1. `python scripts/fix_draft_author.py --apply` + `--dry-run` 复查作者已改成「吃喝玩乐GOO」；
2. `python scripts/after_push_sync.py` 把已推记录合并进三处去重库并 commit + push；
3. 公众号后台手动勾选「内容由 AI 生成」。
