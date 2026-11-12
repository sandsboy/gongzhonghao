// 批量上传当日待推图片到言序一次性通道，生成 --url-map
// 用法: node scripts/_yx_upload.js --date 2026-11-05
const fs = require('fs');
const path = require('path');
const { call } = require('./_yx');

const ROOT = path.resolve(__dirname, '..');
const arg = (n, d = '') => { const i = process.argv.indexOf('--' + n); return i > -1 ? process.argv[i + 1] : d; };
const DATE = arg('date');
if (!DATE) { console.error('need --date'); process.exit(1); }
// 2026-11-11 新增：每日 2 篇长图文模式不推贴图，用 --skip-stickers 跳过图卡上传省配额；
// --drafts 可指定非标准稿件路径（如当天补跑用的 2 篇子集）。
const SKIP_STICKERS = process.argv.includes('--skip-stickers');
const DRAFTS = arg('drafts', `drafts/${DATE}.json`);

// 只上传 payload 真正会用到的图：文章模式 images（首张作封面）+ 贴图卡
const jobs = []; // {file, scene}
const ad = path.resolve(ROOT, DRAFTS);
if (fs.existsSync(ad)) {
  for (const a of JSON.parse(fs.readFileSync(ad, 'utf8')).articles || []) {
    (a.images || []).forEach((im, i) => {
      if (im && im.src) jobs.push({ file: path.join(ROOT, im.src), scene: i === 0 ? 'cover' : 'body' });
    });
  }
}
const sroot = path.join(ROOT, 'output', DATE, 'stickers');
if (!SKIP_STICKERS && fs.existsSync(sroot)) {
  for (const d of fs.readdirSync(sroot).filter(x => /^\d+_/.test(x)).sort()) {
    for (const f of fs.readdirSync(path.join(sroot, d)).filter(x => x.endsWith('.jpg')).sort()) {
      jobs.push({ file: path.join(sroot, d, f), scene: null }); // 每张先当正文图，首张另跑 cover
    }
  }
}

const seen = new Set();
const uniq = jobs.filter(j => {
  const k = path.normalize(j.file);
  if (seen.has(k) || !fs.existsSync(k)) return false;
  seen.add(k); return true;
});
console.log('待上传', uniq.length, '张');

async function upload(file, scene) {
  let ch = null;
  for (let t = 0; t < 15; t++) {
    try { ch = await call('get_upload_channel', { scene }); } catch (e) { console.log('  通道报错重试', t + 1, e.message.slice(0, 80)); await new Promise(r => setTimeout(r, 4000)); continue; }
    if (ch && ch.upload_url) break;
    const s = JSON.stringify(ch || {});
    if (s.includes('10001') || s.includes('限') || s.includes('频繁')) { console.log('  限流，等 5s', t + 1); await new Promise(r => setTimeout(r, 5000)); continue; }
    break;
  }
  if (!ch || !ch.upload_url) throw new Error('拿不到通道: ' + JSON.stringify(ch).slice(0, 200));
  const buf = fs.readFileSync(file);
  const form = new FormData();
  form.append('file', new Blob([buf], { type: 'image/jpeg' }), path.basename(file));
  const res = await fetch(ch.upload_url, { method: 'POST', body: form });
  const body = await res.json().catch(() => null);
  const url = body && body.data && body.data.url;
  if (!url) throw new Error('上传失败 ' + file + ' ' + res.status + ' ' + JSON.stringify(body).slice(0, 200));
  return url;
}

(async () => {
  const map = {};
  let i = 0;
  for (const j of uniq) {
    i++;
    // 贴图卡一律按正文图上传（当次推送用，7 天有效足够）
    const scene = j.scene || 'body';
    const url = await upload(j.file, scene);
    Object.assign(map, keys(j.file, url));
    console.log(`[${i}/${uniq.length}]`, path.basename(path.dirname(j.file)) + '/' + path.basename(j.file), '->', url.slice(0, 58));
  }
  const out = path.join(ROOT, `wechat_payload/urlmap_${DATE}.json`);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, JSON.stringify(map, null, 1));
  console.log('url-map:', out, '共', Object.keys(map).length, 'key');
})().catch(e => { console.error('ERR', e.message); process.exit(1); });

function keys(file, url) {
  const norm = file.replace(/\\/g, '/');
  // 2026-11-12：支持同日追加批次目录 2026-11-12-2 这类带后缀日期。
  // 同时补 basename 键，保证 build_yanxu_payload.py 的 _map_keys 一定能命中。
  const m = norm.match(/output\/(\d{4}-\d{2}-\d{2}(?:-\d+)?\/.+)$/);
  const k = new Set([norm, m && 'output/' + m[1], m && m[1], path.basename(file)]);
  const sm = norm.match(/stickers\/(\d+)_[^/]+\/(.+)$/);
  if (sm) { k.add(`stickers/${sm[1]}/${sm[2]}`); k.add(`stickers/${sm[1]}/${path.basename(file)}`); }
  const im = norm.match(/images\/(.+)$/);
  if (im) k.add('images/' + im[1]);
  const o = {};
  for (const x of k) if (x) o[x] = url;
  return o;
}
