# 配图：CURSOR_API_KEY 与裁剪

## 行为

1. 优先 **`IMAGE_API_*`**（OpenAI 兼容 `/images/generations`）。
2. 只配 **`CURSOR_API_KEY`**、未配 `IMAGE_API_*` 时：自动走 **Pollinations** HTTP 出图（Cursor Cloud API **没有**图像接口，无法在 Actions 里直接调 Cursor 内置 GenerateImage）。
3. 每张图经 **`image_post.py`** 居中裁剪并缩放到：
   - 长文：1200×900（4:3）
   - 贴图背景：1080×1440（3:4）
4. 提示词强制 **禁止任何文字 / 水印 / AI 字样**（与 `config.json` → `rewrite.rules` 一致）。

禁用 Pollinations：`IMAGE_DISABLE_POLLINATIONS=1`（则必须配 `IMAGE_API_*`）。

## 本地 Cursor IDE

在 Cursor 对话里可用 **GenerateImage** 手工补单张图，保存到 `output/<日期>/images/` 后更新 `drafts` 里对应 `images[].src`，再跑 `build_html.py`。
