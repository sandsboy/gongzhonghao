---
name: wechat-cover-styles
description: 公众号长图文「独立封面」的多风格随机生成规范与执行手册。当任务涉及给文章做封面、换封面风格、封面随机防重、避免微信判定为 AI 模板封面、或需要同步封面规则到其他电脑时使用。配合 rmrb-wechat-daily 主流程的 make_covers.py 使用。
agent_created: true
---

# 公众号封面样式库（多风格随机 · 防模板防封号）

> 用户 2026-11-20 反馈：近期草稿封面全是同一套「黑底 + 金色知识大学角标 + 白字大标题 + 右侧照片出血」，
> 虽不反对但**不要重复用同一种**，要求换颜色、换排版、借鉴其他封面，把这套旧风格**列入可选范围**，
> 并把多种风格**合并成一个封面 skill**、**随机生成不同风格，避免被微信察觉是 AI 模板生成而封号**，
> 整理后**同步到仓库**方便其他电脑拉取最新配置。

## 核心原则（最高优先级）

1. **默认随机，不重复**：每批封面从风格库随机选取；**避开最近用过的 3 种**；同一批内尽量不撞风格。
2. **风格内也随机**：标题折行密度、照片裁切焦点、装饰线与副标是否出现、角标微位移都随机，
   即使两种封面同为「曜金黑金」也不会像素级雷同。
3. **旧风格保留为可选**：用户截图的「黑底金标」风格 id=`gold_noir`，是 8 选 1 之一，不删除、不默认全用。
4. **防模板化**：允许大胆字号比例、不对称构图、出血裁切、极简留白、局部高对比；拒绝固定套路、廉价 AI 风格。
5. **双封面强制**：横版 900×383（言序 cover_img）+ 方版 1080×1080，**方版必须重新构图**，不得粗暴裁切横版。
6. **可读性与主角锚定**：缩到 200px 主标仍可读；文章主角/主题对象必须是画面最大最清晰的元素。

## 8 种内置风格（id → 说明）

| id | 名称 | 构图 / 配色 | 识别特征 |
|----|------|-------------|----------|
| `gold_noir` | 曜金黑金（截图旧款） | 黑底 + 金 `#D4AF37` + 白字 + 右照片出血 | 左上金色角标+短线，用户的原封面风格 |
| `vermilion` | 朱砂斜切 | 米白底 + 朱红 `#D55E00` + 墨字 + 斜切色块嵌图 | 编辑式硬切，照片在斜切块内 |
| `ocean_blue` | 海蓝横幅 | 浅灰底 + 蓝 `#0072B2` + 墨字 + 上字下图 | 蓝色胶囊角标，照片下方横幅 |
| `forest` | 苔绿镜像 | 浅绿底 + 绿 `#009E73` + 墨字 + 左照片出血 | 曜金黑的明暗左右镜像版 |
| `editorial` | 极简白 | 纯白 + 黑字 + 右侧细照片条 + 顶部 kicker | 瑞士极简，大面积留白 |
| `magazine` | 杂志拼贴 | 黑底 + 橙 `#E69F00` + 白字 + 右照片出血 | No.日期 大号期号角标 |
| `ink_teal` | 深墨青 | 照片全幅 + 深青半透明罩 + 暖白字 + 大号日号 | 照片全幅压深色罩，日号 "20" |
| `sunset` | 落日橙 | 深棕底 + 橙 `#E69F00` + 暖白字 + 上字下图 | 橙色块胶囊标，下方照片横幅 |

配色逻辑：黑白灰为基底，一张封面**只用一种强调色**（Wong 色盲友好色板：蓝/绿/橙/朱红）。
风格由 `scripts/make_covers.py` 的 `STYLES` 字典定义，新增风格在此登记并同步仓库。

## 防重与随机机制（实现位置 make_covers.py）

- 历史文件：`output/cover_style_history.json`（跨日期全局，只保留最近 12 条）。
- `pick_styles(n)`：
  - 无 `--style` 时，从全部 id 中**剔除最近 3 次用过的**，shuffle 后循环取 n 篇；
  - 有 `--style` 时，全部强制用指定风格（用于人工挑样式或复现）；
  - 每篇派生一个 seed，`manifest.json` 记录 `style/style_name/seed`，可精确复现。
- 风格内次级随机：折行数（9–12）、照片焦点（0.35/0.45/0.55）、
  副标 85% 概率出现、装饰线 70% 概率出现、角标微位移（0/4/8px）。

## 标准调用（配合主推送链路）

```bash
# 1) 生成封面（默认随机防重）
python scripts/make_covers.py --date <D>
#    强制某风格 / 固定种子复现
python scripts/make_covers.py --date <D> --style ocean_blue --seed 42
python scripts/make_covers.py --list          # 列出全部风格

# 2) 上传封面到言序 cover 通道（必须在 _yx_upload.js 之后，后者会重写 urlmap）
node scripts/_yx_upload_covers.js --date <D>   # 写 __cover_N__ 到 urlmap_<D>.json

# 3) 把独立封面挂进 payload
python scripts/apply_covers.py --date <D>

# 4) 推送
node scripts/_yanxu_push.js --dir wechat_payload/<D> --account 测试
```

产物：`output/<D>/covers/cover_N.jpg`（横）、`square_N.jpg`（方）、`manifest.json`。
`apply_covers.py` 会校验：所有图 URL 必须是 http(s)、每篇都有 cover_img 且不是正文首图。

## 视觉验收（每次渲染后必看，不可只跑代码）

1. 缩到手机 200px，主标题是否仍清晰？
2. 8 种风格并排是否一眼可辨、不像同一模板？
3. 标题有无被图片/色块压住、溢出、压边？角标有无重叠？
4. 方版是否重新构图、单独看信息自洽、无"被裁一半"感？
5. 主角是否是画面最大最清晰的元素？

发现问题回改 `make_covers.py` 对应布局函数并重渲染检查。

## 与其他规范的关系

- 另一个号 smiler488 的 `wechat-mp-pipeline/references/cover-design.md`（封面设计总监 V3，139KB）
  是**更严格的杂志级设计规范**（四阶段流程、三草案、文献学习固定格式、案例档案），
  本 skill 借鉴其「黑白灰+单一强调色」「防模板化铁律」「双封面设计法」「主角锚定」，
  但本项目（吃喝玩乐GOO）用 PIL 程序化批量生成，不做其 HTML/SVG 手工精修流程。
- 本 skill 是封面**批量生成**的规范；需要单篇杂志级精修封面时再参考 V3 文档手工做。

## 更新与同步（重要）

- 规则权威源：本 skill + 仓库 `docs/skills/cover-styles/SKILL.md` + `docs/流水线硬规则.md`。
- 改规则顺序：先改本机 skill 与 `scripts/make_covers.py` → 复制到仓库对应路径 →
  在 `docs/流水线硬规则.md` 追加说明与更新记录 → git commit + push（先 fetch/merge）。
- 别的电脑拉取：`git pull` 后按仓库 `docs/skills/cover-styles/SKILL.md` 布置到
  `~/.workbuddy/skills/wechat-cover-styles/SKILL.md`，脚本从仓库 `scripts/` 取。
