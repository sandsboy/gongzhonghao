// 把 payload 目录里的稿子逐篇建稿 + 发布到公众号草稿箱（带限流退避 + 硬去重）
// 用法: node scripts/_yx_push.js --dir wechat_payload/2026-11-07 --account 4020... --theme blackgold [--create-only] [--sleep 20000] [--force]
// 去重：data/pushed_articles.json 记录已推过的 title（按账号），重复标题直接跳过；--force 可应急绕过。
const fs = require('fs');
const path = require('path');
const { call } = require('./_yx');

const ROOT = path.resolve(__dirname, '..');
const arg = (n, d = '') => { const i = process.argv.indexOf('--' + n); return i > -1 ? process.argv[i + 1] : d; };
const flag = n => process.argv.includes('--' + n);

const DIR = path.resolve(ROOT, arg('dir'));
const ACCOUNT = arg('account');
const THEME = arg('theme', 'blackgold');
const GAP = parseInt(arg('sleep', '15000'), 10);
const CREATE_ONLY = flag('create-only');
const FORCE = flag('force');
const log = (...a) => console.log(new Date().toLocaleTimeString('zh-CN'), ...a);

const DEDUP_FILE = path.join(ROOT, 'data', 'pushed_articles.json');
function loadPushed() {
  try { return JSON.parse(fs.readFileSync(DEDUP_FILE, 'utf8')).items || []; }
  catch (e) { return []; }
}
function savePushed(items) {
  fs.mkdirSync(path.dirname(DEDUP_FILE), { recursive: true });
  fs.writeFileSync(DEDUP_FILE, JSON.stringify({ schema: 1, updated: new Date().toISOString().slice(0, 19), items }, null, 1));
}

const isRate = s => /10001|频繁|限流|过于频繁/.test(String(s));

async function retry(fn, what, max = 6) {
  for (let t = 0; t < max; t++) {
    try { return await fn(); } catch (e) {
      if (isRate(e.message) && t < max - 1) {
        const wait = 20000 + t * 20000;
        log(`  ${what} 限流，等 ${wait / 1000}s 重试 (${t + 1}/${max - 1})`);
        await new Promise(r => setTimeout(r, wait));
        continue;
      }
      throw e;
    }
  }
}

(async () => {
  const files = fs.readdirSync(DIR).filter(f => f.endsWith('.json') && !f.startsWith('_')).sort();
  const pushed = loadPushed();
  const key = t => (t || '').replace(/[\s，,。!！?？:：、]/g, '');
  const seen = new Set(pushed.filter(x => x.account === ACCOUNT || !x.account).map(x => key(x.title)));
  log('待推', files.length, '篇 | 账号', ACCOUNT, '| 主题', THEME, '| 去重库', pushed.length, '条');
  const out = [];
  for (const f of files) {
    const p = JSON.parse(fs.readFileSync(path.join(DIR, f), 'utf8'));
    if (!FORCE && seen.has(key(p.title))) {
      log('⏭ 跳过（已推过）:', p.title);
      out.push({ file: f, title: p.title, ok: true, stage: 'skipped_duplicate' });
      continue;
    }
    log('建稿:', p.title, `(${p.title.length}字)`);
    let created;
    try {
      created = await retry(() => call('create_article', {
        title: p.title,
        abstract: p.abstract,
        intro: p.intro,
        chapters: p.chapters,
        ...(p.cover_img ? { cover_img: p.cover_img } : {}),
      }), '建稿');
    } catch (e) {
      log('  ✗ 建稿失败:', e.message.slice(0, 300));
      out.push({ file: f, title: p.title, ok: false, stage: 'create', err: e.message.slice(0, 400) });
      continue;
    }
    const infoId = created.info_id || created.infoId || created.id;
    log('  info_id =', infoId);
    if (!infoId) { out.push({ file: f, title: p.title, ok: false, stage: 'create', err: JSON.stringify(created).slice(0, 300) }); continue; }
    if (CREATE_ONLY) { out.push({ file: f, title: p.title, ok: true, stage: 'created', info_id: infoId }); continue; }

    let pub;
    try {
      pub = await retry(() => call('publish_article', { info_id: infoId, account_id: ACCOUNT, theme_id: THEME }), '发布');
    } catch (e) {
      log('  ✗ 发布失败:', e.message.slice(0, 300));
      out.push({ file: f, title: p.title, ok: false, stage: 'publish', info_id: infoId, err: e.message.slice(0, 400) });
      continue;
    }
    log('  发布返回:', JSON.stringify(pub).slice(0, 260));
    out.push({ file: f, title: p.title, ok: true, stage: 'published', info_id: infoId, publish: pub });
    // 发布成功立刻写入去重库，避免中途失败重跑时重复推
    pushed.push({ title: p.title, account: ACCOUNT, info_id: infoId, at: new Date().toISOString().slice(0, 19), batch: path.basename(DIR) });
    seen.add(key(p.title));
    savePushed(pushed);
    await new Promise(r => setTimeout(r, GAP));
  }
  const o = path.join(DIR, '_push_result.json');
  fs.writeFileSync(o, JSON.stringify(out, null, 1));
  log('结果写入', o);
  const ok = out.filter(x => x.ok && x.stage === 'published').length;
  const skip = out.filter(x => x.stage === 'skipped_duplicate').length;
  const bad = out.filter(x => x.ok === false).length;
  log(`完成 新推 ${ok} / 跳过重复 ${skip} / 失败 ${bad}（共 ${out.length}）`);
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
