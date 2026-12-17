# -*- coding: utf-8 -*-
"""batch10：10篇言序友好稿→固定版式→公众号草稿箱。
流程：新建/导入友好md → 套固定版式(核验style_id) → 发布面板 → 上传专属封面 → 确认裁剪 → 发草稿箱 → 核验。
用法：python push10.py        # 全部10篇
      python push10.py 3      # 只推第3篇
"""
import asyncio, os, sys
from playwright.async_api import async_playwright

BASE = os.path.dirname(os.path.abspath(__file__))
FRIENDLY = os.path.join(BASE, "yanxu_friendly")
COVERS = os.path.join(BASE, "covers")
FIXED_THEME = "吃喝玩乐-固定版式"
FIXED_STYLE_ID = "6020261216921171062031851520"


def title_of(i):
    txt = open(os.path.join(FRIENDLY, f"{i}.md"), encoding="utf-8").read()
    for line in txt.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return f"文章{i}"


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


async def lock_theme(page):
    """导入后把本篇主题套用固定版式模板（言序每次导入重置为neon，必须逐篇显式套用）。
    注意：导入后样式tab默认已active，不要再点它（会把面板toggle关掉）。"""
    sel = page.locator('.yanxu-style-theme-select')
    # 若选择器不在，说明样式面板没开，点样式tab打开（仅在未active时）
    if not await sel.count():
        tab = page.locator('button.yanxu-workbench-toolbar-tab:has-text("样式")')
        if await tab.count() and 'active' not in (await tab.get_attribute('class') or ''):
            await tab.click(); await page.wait_for_timeout(900)
    sel = page.locator('.yanxu-style-theme-select')
    if not await sel.count():
        print("  ⚠️ 未找到主题选择器"); return False
    cur = await sel.first.inner_text()
    if cur.strip() == FIXED_THEME:
        sid = await page.evaluate("() => localStorage.getItem('yanxu.pref.style_id')")
        print(f"  ✅ 已是固定版式: {cur} (style_id={sid})")
        return sid == FIXED_STYLE_ID
    await sel.first.click(); await page.wait_for_timeout(500)
    item = page.locator(f'.yanxu-style-theme-menu-item-text:text-is("{FIXED_THEME}")')
    if await item.count():
        await item.first.click(); await page.wait_for_timeout(900)
        sid = await page.evaluate("() => localStorage.getItem('yanxu.pref.style_id')")
        label = await page.locator('.yanxu-style-theme-select').first.inner_text()
        print(f"  ✅ 固定版式已套用: {label} (style_id={sid})")
        return sid == FIXED_STYLE_ID
    print("  ⚠️ 未找到固定版式模板"); return False


async def push_one(page, idx):
    title = title_of(idx)
    md = os.path.join(FRIENDLY, f"{idx}.md")
    cover = os.path.join(COVERS, f"cover_{idx}.jpg")
    print(f"\n===== 第{idx}篇: {title} =====")
    await goto_list(page)
    await page.locator('button:has-text("新建/导入")').last.click(); await page.wait_for_timeout(500)
    await page.locator('[role=tablist] button[role=tab]:has-text("导入")').click(); await page.wait_for_timeout(300)
    await page.locator('input[type=file]').first.set_input_files(md); await page.wait_for_timeout(2400)
    # 校验/修正标题
    ti = page.locator('input[placeholder="输入文章标题……"]')
    tval = await ti.input_value() if await ti.count() else ''
    print(f"  导入标题: {tval}")
    if tval.strip() != title.strip():
        await ti.fill(title); await ti.press('Tab'); await page.wait_for_timeout(300)
        print(f"  已修正标题: {await ti.input_value()}")
    # 固定排版主题
    theme_ok = await lock_theme(page)
    # 打开发布面板
    await page.locator('.yanxu-workbench-publish-btn').click(); await page.wait_for_timeout(1200)
    dlg = await page.locator('body').inner_text()
    if '吃喝玩乐GOO' not in dlg:
        print("  ⚠️ 未找到目标公众号"); return False
    # 上传专属封面
    fis = page.locator('.yx-modal-backdrop input[type=file]')
    if await fis.count() == 0:
        fis = page.locator('input[type=file]')
    await fis.first.set_input_files(cover); await page.wait_for_timeout(1600)
    crop = page.locator('[aria-labelledby="yanxu-cover-crop-title"]')
    if await crop.count():
        await crop.locator('button:has-text("确认裁剪")').click(); await page.wait_for_timeout(1200)
        print("  ✅ 封面裁剪已确认")
    dlg2 = await page.locator('body').inner_text()
    print(f"  封面已设置: {'清除' in dlg2}")
    # 发布
    pub = page.locator('button:has-text("发布到公众号草稿箱")')
    if await pub.count() == 0:
        print("  ⚠️ 无发布按钮"); return False
    await pub.click(); await page.wait_for_timeout(4500)
    still = await page.locator('button:has-text("发布到公众号草稿箱")').count()
    ok = still == 0
    print(f"  {'✅ 已提交草稿箱' if ok else '⏳ 未确认'} | 固定版式核验: {'通过' if theme_ok else '未通过'}")
    return ok


async def main():
    only = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    async with async_playwright() as pw:
        b = await pw.chromium.connect_over_cdp("http://127.0.0.1:9222")
        page = b.contexts[0].pages[0]
        await page.set_viewport_size({'width': 1600, 'height': 950})
        results = []
        rng = [only] if only else list(range(1, 11))
        for i in rng:
            try:
                ok = await push_one(page, i); results.append((i, ok))
            except Exception as e:
                print(f"  第{i}篇异常: {e}"); results.append((i, False))
        print("\n===== 汇总 =====")
        for idx, ok in results:
            print(f"  第{idx}篇: {'✅ 成功' if ok else '❌ 失败'}")
        print(f"成功 {sum(1 for _, ok in results if ok)}/{len(results)}")


asyncio.run(main())
