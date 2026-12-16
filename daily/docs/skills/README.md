# 用户级 Skill 的仓库镜像（其他电脑必读）

本目录是本机 `~/.workbuddy/skills/` 的**只读镜像**，供另一台电脑 clone 仓库后还原同一套写作/质检能力。
改规则的唯一真源是本机用户级 skill；改完再同步到本目录并 commit + push。

## 还原方式（新电脑）

把下面每个目录整个复制到本机的 WorkBuddy 用户级 skills 目录（Windows 为
`C:\Users\<用户名>\.workbuddy\skills\`，macOS/Linux 为 `~/.workbuddy/skills/`）：

| 仓库路径 | 还原到 | 作用 |
|---|---|---|
| `rmrb-wechat-daily/` | `~/.workbuddy/skills/rmrb-wechat-daily/` | **主 skill**：七源抓取→选题→写稿→质检→推送全流程 |
| `low-creation-guard/` | `~/.workbuddy/skills/wechat-low-creation-guard/` | 低创防线（官方条款 + R1–R16 + 九问） |
| `hot-topics/` | `~/.workbuddy/skills/wechat-hot-topics/` | 热门选题 / §8.7 未来事件日历 |
| `cover-styles/` | `~/.workbuddy/skills/wechat-cover-styles/` | 独立封面 8 风格随机 |
| `wechat-mp-pipeline/` | 同名 | 全流程生产线 |
| `wechat-viral-article/` | 同名 | 爆款写法（参考槽位，非强制模板） |
| `gzh-writing-qc/` | 同名 | 公众号写作质检 |
| `shuorenhua/` | 同名 | 去 AI 味 / 说人话（改稿阶段 bounded） |
| `delivery-no-pseudoblock/` | 同名 | 交付前行为纪律 |
| `authority-data-writing/` | 同名 | **权威报告平台取真实数据 + 自主原创**（2026-12-13 新增，§8.11）；对应 config 的 `authority_sources`，含 26 大权威平台清单（2026-12-16 扩充，新增知识大学板块 6 源）与数据核验清单 |

> `viral-title/` 与 `viral-writing/` 是**项目自有** skill（不在用户级目录），保留在本目录即可，
> 由 `docs/写作与交付规范-V2.md` 直接引用，不需要复制到用户级目录。

## 优先级

`docs/流水线硬规则.md` > 主 skill > `config.json` > 本目录各 skill 的具体建议。
低创防线（`low-creation-guard/`）当前为**最高优先级**，与主 skill 的爆款标题公式冲突时先避开低创判定。
`authority-data-writing/`（§8.11）为**源头与创作口径层**：用户"数据真实、自主原创"的要求优先于任何爆款模板或洗稿式借鉴；
与低创防线冲突时同样先满足真实性与原创口径。

## 与主 skill 的关系

主 skill `rmrb-wechat-daily/SKILL.md` 是入口，它会在相应步骤引用
`low-creation-guard`（§5.5 九问闭环）、`hot-topics`（§8.7）、`cover-styles`（§7.2）。
**任何规则改动**：先改 `docs/流水线硬规则.md` → 再改 `config.json` / `scripts/` →
再改对应 skill → 文末「更新记录」追加一行 → 同步本目录镜像 → commit + push。
