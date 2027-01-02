# -*- coding: utf-8 -*-
"""排版二次优化(§8.17)：言序友好稿→固定版式→正文插图与图注→专属封面→公众号草稿箱。

目录约定（当日工作目录）：
  yanxu_friendly/1.md..3.md   成稿/友好稿（纯文字，不含图片标记）
  covers/cover_1.jpg..3.jpg   轻设计差异化封面 900x383
  inline/1a.jpg,1b.jpg ...    正文开放授权实拍插图
  layout_plan.json            每篇的两处插图插入锚点与图注

用法：python push3_layout2.py [当日工作目录]
"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

BASE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
FRIENDLY = os.path.join(BASE, 'yanxu_friendly')
FIXED_THEME = '吃喝玩乐-固定版式'
FIXED_STYLE_ID = '6020261216921171062031851520'


def title_of(i):
    for line in open(os.path.join(FRIENDLY, f'{i}.md'), encoding='utf-8').read().splitlines():
        if line.startswith('# '):
            return line[2:].strip()
    return f'文章{i}'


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
    """导入后样式面板默认展开，不要重复点击样式 tab；直接选固定版式并核验 style_id。"""
    sel = page.locator('.yanxu-style-theme-select')
    if not await sel.count():
        tab = page.locator('button.yanxu-workbench-toolbar-tab:has-text("样式")')
        if await tab.count() and 'active' not in (await tab.get_attribute('class') or ''):
            await tab.click(); await page.wait_for_timeout(900)
    sel = page.locator('.yanxu-style-theme-select')
    if not await sel.count():
        print('  ⚠️ 未找到主题选择器'); return False
    cur = (await sel.first.inner_text()).strip()
    if cur != FIXED_THEME:
        await sel.first.click(); await page.wait_for_timeout(450)
        item = page.locator(f'.yanxu-style-theme-menu-item-text:text-is("{FIXED_THEME}")')
        if await item.count():
            await item.first.click(); await page.wait_for_timeout(800)
    sid = await page.evaluate("() => localStorage.getItem('yanxu.pref.style_id')")
    label = await page.locator('.yanxu-style-theme-select').first.inner_text()
    ok = label.strip() == FIXED_THEME and sid == FIXED_STYLE_ID
    print(f"  {'✅' if ok else '⚠️'} 固定版式: {label.strip()} (style_id={sid})")
    return ok


async def block_map(page):
    return await page.evaluate("""() => Array.from(document.querySelectorAll('.yanxu-article-region')).map((e,i)=>({
        i, t: e.className.match(/yanxu-article-region--(\\w+)/)?.[1] || '',
        txt: (e.querySelector('.yanxu-article-text')?.textContent || e.textContent || '').trim()
    }))""")


async def insert_inline(page, after_prefix, img_path, caption):
    """在指定段落之后插入一张图片，写图注；固定版式自带居中 13px 灰字图注样式。"""
    before = await block_map(page)
    target = None
    for b in before:
        if b['t'] == 'paragraph' and after_prefix in b['txt']:
            target = b['i'] + 1
            break
    if target is None:
        raise RuntimeError(f'未找到插图锚点: {after_prefix}')
    await page.locator('button:has-text("+ 图片")').first.click()
    await page.wait_for_timeout(350)
    # 新插入的图片块拥有自己的 file input（页面内按数量定位最后一个）
    fis = page.locator('input[type=file]')
    await fis.last.set_input_files(img_path)
    await page.wait_for_timeout(1100)
    # 移动图片块到目标索引
    imgs = page.locator('.yanxu-article-region--image')
    n = await imgs.count()
    cur = [b['i'] for b in await block_map(page) if b['t'] == 'image'][-1]
    blk = imgs.last
    for _ in range(abs(cur - target)):
        btn = '上移' if cur > target else '下移'
        await blk.locator(f'button[title="{btn}"]').click()
        await page.wait_for_timeout(65)
        cur += -1 if btn == '上移' else 1
    cap = blk.locator('.yanxu-article-image-caption-edit')
    if await cap.count():
        await cap.first.click()
        await cap.first.fill(caption)
        await page.wait_for_timeout(250)
    print(f'  ✅ 正文插图: {os.path.basename(img_path)} → 块索引 {cur} | {caption[:22]}')


async def push_one(page, idx, plan):
    title = title_of(idx)
    md = os.path.join(FRIENDLY, f'{idx}.md')
    cover = os.path.join(BASE, plan['cover'])
    print(f'\n===== 第{idx}篇: {title} =====')
    await goto_list(page)
    await page.locator('button:has-text("新建/导入")').last.click(); await page.wait_for_timeout(450)
    await page.locator('[role=tablist] button[role=tab]:has-text("导入")').click(); await page.wait_for_timeout(300)
    await page.locator('input[type=file]').first.set_input_files(md); await page.wait_for_timeout(2200)
    ti = page.locator('input[placeholder="输入文章标题……"]')
    tval = await ti.input_value() if await ti.count() else ''
    if tval.strip() != title.strip():
        await ti.fill(title); await ti.press('Tab'); await page.wait_for_timeout(280)
        print(f'  已修正标题: {await ti.input_value()}')
    theme_ok = await lock_theme(page)
    for slot in plan['inline']:
        await insert_inline(page, slot['after'], os.path.join(BASE, slot['file']), slot['caption'])
    await page.locator('.yanxu-workbench-publish-btn').click(); await page.wait_for_timeout(1200)
    if '吃喝玩乐GOO' not in await page.locator('body').inner_text():
        print('  ⚠️ 未找到目标公众号'); return False
    fis = page.locator('.yx-modal-backdrop input[type=file]')
    if await fis.count() == 0:
        fis = page.locator('input[type=file]')
    await fis.first.set_input_files(cover); await page.wait_for_timeout(1500)
    crop = page.locator('[aria-labelledby="yanxu-cover-crop-title"]')
    if await crop.count():
        await crop.locator('button:has-text("确认裁剪")').click(); await page.wait_for_timeout(1100)
    pub = page.locator('button:has-text("发布到公众号草稿箱")')
    if await pub.count() == 0:
        print('  ⚠️ 无发布按钮'); return False
    await pub.click(); await page.wait_for_timeout(4500)
    ok = await page.locator('button:has-text("发布到公众号草稿箱")').count() == 0
    print(f"  {'✅ 已提交草稿箱' if ok else '⏳ 未确认'} | 固定版式核验: {'通过' if theme_ok else '未通过'}")
    return ok and theme_ok


async def main():
    plan = json.load(open(os.path.join(BASE, 'layout_plan.json'), encoding='utf-8'))
    async with async_playwright() as pw:
        b = await pw.chromium.connect_over_cdp('http://127.0.0.1:9222')
        page = b.contexts[0].pages[0]
        await page.set_viewport_size({'width': 1600, 'height': 950})
        results = []
        for i in (1, 2, 3):
            try:
                results.append((i, await push_one(page, i, plan[str(i)])))
            except Exception as e:
                print(f'  第{i}篇异常: {e}'); results.append((i, False))
        print('\n===== 汇总 =====')
        for i, ok in results:
            print(f'  第{i}篇: {"✅ 成功" if ok else "❌ 失败"}')
        print(f'成功 {sum(1 for _, ok in results if ok)}/3')


asyncio.run(main())
