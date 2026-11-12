# 自动化配置 · 每日 2 篇（开机自检补跑）

`prompt.md` 里的代码块就是可直接粘贴的自动化 prompt，**所有路径都相对 `daily/` 目录**，
不含任何机器专属绝对路径，换电脑不用改一个字。

## 新建自动化（新电脑）

在 WorkBuddy 里新建定时自动化，字段照填：

| 字段 | 值 |
|---|---|
| 名称 | `公众号每日 2 篇（封面版·开机自检补跑）` |
| 类型 | 周期性 recurring |
| rrule | `FREQ=HOURLY;INTERVAL=1` |
| 状态 | `ACTIVE` |
| cwds | 本仓库克隆下来的 **`daily/` 目录绝对路径** |
| 连接器 | `yanxu` |
| prompt | 复制 `automation/prompt.md` 代码块全文 |

> 频率是 **每小时巡检**，不是每小时推 2 篇。prompt 第 0 步先跑
> `daily_guard.py check`：`DONE` / `RUNNING` 立刻结束，`DUE` 才补跑，
> 所以「一天最多 2 篇」由状态机保证。06:00 前不推。
> 平台调度器最小粒度是 1 小时，做不到「打开软件那一瞬间」，
> 实际效果是打开后最迟 1 小时内自动检测并补跑。

## prompt 里几个可移植化约定

- 工作目录 = 自动化的 `cwds`，不写死 `C:\Users\...`；
- Python 用 `python`（Windows 可 `py -3`），不写死 WorkBuddy 内置解释器路径；
- 规范读仓库内 `docs/写作与交付规范-V2.md`，说人话 skill 读仓库内 `skills/shuorenhua/SKILL.md`，
  不依赖目标电脑另外安装 skill；
- 成稿结构样例读 `templates/sample_2articles.json`，不依赖某天的历史 drafts。

> 本机（2026-11-11 建的那条，id `101c9d76-aa3a-4a86-83bd-7f22a13e5aab`）用的是等价配置，
> 只是 Python 路径写了本机专用解释器、skill 路径曾指向用户级目录。
> **新电脑一律以本目录 `prompt.md` 为准。**

## 没有自动化能力时手动跑

按 `prompt.md` 里第 0 → 9 步顺序执行即可，第一步仍是：

```bash
python scripts/daily_guard.py check
```

`DONE` 就别再推；`DUE` 再 `begin`，跑完 `done`。

## 验证是否接好

```bash
python bootstrap.py                       # 环境自检
python scripts/daily_guard.py status       # 看每天推了几篇
python scripts/check_shuorenhua.py --drafts templates/sample_2articles.json   # 保真脚本可跑
```

推送结果在 `wechat_payload/<日期>/_push_result.json`（本机生成，不入库），
正常应为恰好 2 条 `published`。返回 `async / status 0 / media_id null` 是正文 3 张图时的
正常异步写入，不是失败，不要重复调用发布接口。
