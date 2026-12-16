# -*- coding: utf-8 -*-
"""言序固定版式推送：导入言序友好md → 套固定版式模板 → 上传专属封面 → 发布公众号草稿箱。

用法（在仓库根目录执行）：
  python3 daily/scripts/push_knowledge.py <言序友好稿.md> <封面.jpg> <标题>
  python3 daily/scripts/push_knowledge.py --check        # 仅检查浏览器/CDP与固定版式配置

固定版式（模板名/ID/套用选择器/校验）来自 daily/config.json → publish.fidelity.fixed_layout。
背景与原理见硬规则 §7.7 / §7.7.1：
  - 必须喂 Markdown（言序友好稿），不喂装饰 HTML；
  - 言序每次导入新文章会把主题重置为 neon，必须逐篇导入后、发布前显式套用固定版式模板；
  - 主题套用后核验 localStorage['yanxu.pref.style_id'] == 模板ID，否则中止发布。
"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CFG = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
FL = CFG["publish"]["fidelity"]["fixed_layout"]
TPL_NAME = FL["template_name"]
TPL_ID = FL["template_id"]

async def close_modal(page):
    if await page.locator('.yx-modal-backdrop').count():
        try:
            await page.locator('.yx-modal-backdrop').first.click(position={'x': 5, 'y': 5}, timeout=2000)
        except Exception:
            await page.keyboard.press('Escape')
        await page.wait_for_timeout(400)

async def goto_list(page):
    await close_modal(page)
    for _ in range(2):
        try:
            await page.locator('text=我的文章').first.click(timeout=2500)
            await page.wait_for_timeout(600)
            if await page.locator('button:has-text("新建/导入")').count():
                return
        except Exception:
            pass
    await page.goto('https://yanxuvip.cn/app')
    await page.wait_for_timeout(800)

async def apply_fixed_layout(page):
    """导入后切样式tab，套用固定版式模板；核验 style_id == 模板ID，否则中止。"""
    # 切样式tab（text=样式 中 y<45 的顶部 tab）
    locs = page.locator('text=样式')
    for i in range(await locs.count()):
        el = locs.nth(i); box = await el.bounding_box()
        if box and box['y'] < 45:
            await el.click(); await page.wait_for_timeout(600); break
    sel = page.locator('.yanxu-style-theme-select')
    if not await sel.count():
        raise RuntimeError("未找到主题选择器（.yanxu-style-theme-select）")
    await sel.first.click(); await page.wait_for_timeout(400)
    item = page.locator(f'.yanxu-style-theme-menu-item-text:text-is("{TPL_NAME}")')
    if not await item.count():
        raise RuntimeError(f"未找到固定版式模板「{TPL_NAME}」，请先在言序样式tab保存该模板")
    await item.first.click(); await page.wait_for_timeout(800)
    sid = await page.evaluate("() => localStorage.getItem('yanxu.pref.style_id')")
    label = await sel.first.inner_text()
    print(f"  固定版式: {label} (style_id={sid})")
    if sid != TPL_ID:
        raise RuntimeError(f"主题套用失败：style_id={sid}，期望 {TPL_ID}，中止发布")
    return True

async def push_one(page, md, cover, title):
    print(f"\n===== {title} =====")
    for p in (md, cover):
        if not os.path.exists(p):
            raise RuntimeError(f"文件不存在: {p}")
    await goto_list(page)
    await page.locator('button:has-text("新建/导入")').last.click(); await page.wait_for_timeout(500)
    await page.locator('[role=tablist] button[role=tab]:has-text("导入")').click(); await page.wait_for_timeout(300)
    await page.locator('input[type=file]').first.set_input_files(md); await page.wait_for_timeout(2400)
    # 校验/修正标题
    ti = page.locator('input[placeholder="输入文章标题……"]')
    tval = await ti.input_value() if await ti.count() else ''
    if tval.strip() != title.strip():
        await ti.fill(title); await ti.press('Tab'); await page.wait_for_timeout(300)
        print(f"  标题已修正为: {await ti.input_value()}")
    # 固定版式（导入后必须逐篇套用，否则 neon）
    await apply_fixed_layout(page)
    # 发布面板
    await page.locator('.yanxu-workbench-publish-btn').click(); await page.wait_for_timeout(1200)
    dlg = await page.locator('body').inner_text()
    if '吃喝玩乐GOO' not in dlg:
        raise RuntimeError("未找到目标公众号「吃喝玩乐GOO」")
    fis = page.locator('.yx-modal-backdrop input[type=file]')
    if await fis.count() == 0:
        fis = page.locator('input[type=file]')
    await fis.first.set_input_files(cover); await page.wait_for_timeout(1600)
    crop = page.locator('[aria-labelledby="yanxu-cover-crop-title"]')
    if await crop.count():
        await crop.locator('button:has-text("确认裁剪")').click(); await page.wait_for_timeout(1200)
        print("  封面裁剪已确认")
    pub = page.locator('button:has-text("发布到公众号草稿箱")')
    if await pub.count() == 0:
        raise RuntimeError("未找到「发布到公众号草稿箱」按钮")
    await pub.click(); await page.wait_for_timeout(4500)
    still = await page.locator('button:has-text("发布到公众号草稿箱")').count()
    print(f"  {'✅ 已提交草稿箱' if still == 0 else '⏳ 未确认'}")
    return still == 0

async def main():
    if len(sys.argv) == 2 and sys.argv[1] == '--check':
        print(f"固定版式模板: {TPL_NAME} / {TPL_ID}")
        print("需先在浏览器打开言序并登录（CDP 9222）")
        return
    if len(sys.argv) != 4:
        print(__doc__); sys.exit(1)
    md, cover, title = sys.argv[1], sys.argv[2], sys.argv[3]
    async with async_playwright() as pw:
        b = await pw.chromium.connect_over_cdp("http://127.0.0.1:9222")
        page = b.contexts[0].pages[0]
        await page.set_viewport_size({'width': 1600, 'height': 950})
        ok = await push_one(page, md, cover, title)
        sys.exit(0 if ok else 1)

asyncio.run(main())
