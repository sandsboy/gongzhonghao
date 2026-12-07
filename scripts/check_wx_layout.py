# -*- coding: utf-8 -*-
"""
微信官方排版规范本地校验（依据《公众号编辑器插件开发规范》2026-08-26 + 官方 verify-article-structure-spec）
只扫 output/<date>/*.html 的正文区 <div class="wx"> 内部，预览外壳不计。
阻断项命中 → 退出码 1，不许推送。
"""
import argparse, os, re, sys, glob

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

BODY_RE = re.compile(r'<div class="wx">(.*?)</div>\s*</body>', re.S)


def body_of(text):
    m = BODY_RE.search(text)
    return m.group(1) if m else text


def style_of(tag):
    m = re.search(r'style="([^"]*)"', tag)
    return m.group(1) if m else ''


def decls(style):
    out = {}
    for part in style.split(';'):
        if ':' in part:
            k, v = part.split(':', 1)
            out[k.strip().lower()] = v.strip()
    return out


def px(s):
    m = re.match(r'^([\d.]+)px$', s or '')
    return float(m.group(1)) if m else None


def check_file(path):
    text = open(path, encoding='utf-8').read()
    body = body_of(text)
    issues = []

    # 1. font-family（官方核心原则：不建议设置任何字体族）
    if re.search(r'font-family\s*:', body, re.I):
        issues.append(('BLOCK', 'F1', '正文区出现 font-family（官方：不建议设置任何字体族）'))

    # 2. !important（官方 4.5.2）
    if re.search(r'!important', body, re.I):
        issues.append(('BLOCK', 'F2', '正文区出现 !important（官方明确不建议）'))

    # 3. text-align:start/end（官方 1.6）
    if re.search(r'text-align\s*:\s*(start|end)\b', body, re.I):
        issues.append(('BLOCK', 'F3', '出现 text-align:start/end（跨端渲染不一致）'))

    # 4. <pre> 包正文（官方 1.8）
    if re.search(r'<pre\b', body, re.I):
        issues.append(('BLOCK', 'F4', '出现 <pre> 标签（窄屏文字截断）'))

    # 5. line-height 小于 font-size（官方 1.3），逐标签比对
    for tag in re.findall(r'<[a-zA-Z][^>]*style="[^"]*"[^>]*>', body):
        d = decls(style_of(tag))
        lh, fs = d.get('line-height'), d.get('font-size')
        if lh and fs:
            lhv, fsv = px(lh), px(fs)
            if lhv is not None and fsv is not None and lhv < fsv:
                issues.append(('BLOCK', 'F5', 'line-height(%s) < font-size(%s)：%s' % (lh, fs, tag[:70])))

    # 6. 固定 width（官方 1.4）——正文元素用固定 px 宽度即告警（豁免 data-ignore-width）
    for tag in re.findall(r'<[a-zA-Z][^>]*style="[^"]*"[^>]*>', body):
        if 'data-ignore-width' in tag:
            continue
        d = decls(style_of(tag))
        w = d.get('width')
        if w and px(w) is not None:
            issues.append(('WARN', 'F6', '固定 width:%s（可能破坏响应式）：%s' % (w, tag[:70])))

    # 7. img 缺 data-w（官方 1.4.3 建议）
    for tag in re.findall(r'<img\b[^>]*>', body):
        if 'data-w' not in tag:
            issues.append(('WARN', 'F7', 'img 缺 data-w 属性（加载超时可能误报宽度）'))

    # 8. height:0 且标签内可能含文字（官方 1.5.1）——粗略：style 有 height:0 且非纯 img
    for tag in re.findall(r'<[a-zA-Z][^>]*style="[^"]*"[^>]*>', body):
        d = decls(style_of(tag))
        h = d.get('height')
        if h in ('0', '0px') and '<img' not in tag:
            issues.append(('WARN', 'F8', 'height:0 容器（若含文字移动端不可见）：%s' % tag[:70]))

    # 9. 嵌套层级（官方 2.1，阈值 15）
    depth, mx = 0, 0
    for m in re.finditer(r'<(/?)(section|div|p|span|table|ul|li|strong|b)\b[^>]*>', body):
        if m.group(1) == '/':
            depth = max(0, depth - 1)
        else:
            depth += 1
            mx = max(mx, depth)
    if mx > 15:
        issues.append(('BLOCK', 'F9', 'DOM 嵌套深度 %d > 15' % mx))

    # 10. text-align:center 用于图注（官方未禁止，仅提示 Dark Mode 可读性）——信息项
    return issues


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True)
    args = ap.parse_args()
    out_dir = os.path.join(ROOT, 'output', args.date)
    files = sorted(f for f in glob.glob(os.path.join(out_dir, '*.html'))
                   if not os.path.basename(f).startswith('index'))
    if not files:
        print('没有找到 HTML：', out_dir)
        return 1
    blocks, warns = 0, 0
    for f in files:
        issues = check_file(f)
        name = os.path.basename(f)
        if not issues:
            print('PASS %s' % name)
            continue
        print('--- %s' % name)
        for lvl, code, msg in issues:
            print('  %s %s %s' % (lvl, code, msg))
            if lvl == 'BLOCK':
                blocks += 1
            else:
                warns += 1
    print('=' * 60)
    print('校验 %d 篇｜阻断 %d｜提示 %d' % (len(files), blocks, warns))
    if blocks:
        print('FAIL：命中微信官方排版规范阻断项，修 build_html.py 模板并重渲染后再推送')
        return 1
    print('PASS：符合微信官方排版规范（提示项建议优化但不阻断）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
