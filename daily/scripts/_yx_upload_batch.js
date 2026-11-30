// 上传指定稿件的正文图 + 一张独立封面（不再拿正文首图当封面）
// 用法: node scripts/_yx_upload_batch.js --drafts drafts/2026-11-05-2.json --cover output/2026-11-05-2/assets/heizha_cover_900x383.jpg --out wechat_payload/urlmap_2026-11-05-2.json
const fs = require('fs');
const path = require('path');
const { call } = require('./_yx');

const ROOT = path.resolve(__dirname, '..');
const arg = (n, d = '') => { const i = process.argv.indexOf('--' + n); return i > -1 ? process.argv[i + 1] : d; };
const DRAFTS = arg('drafts');
const COVER = arg('cover');
const OUT = arg('out') || '';
if (!DRAFTS) { console.error('need --drafts'); process.exit(1); }

const jobs = [];
const d = JSON.parse(fs.readFileSync(path.resolve(ROOT, DRAFTS), 'utf8'));
for (const a of d.articles || []) {
  (a.images || []).forEach(im => {
    if (im && im.src) jobs.push({ file: path.join(ROOT, im.src), scene: 'body' });
  });
}
if (COVER) jobs.push({ file: path.resolve(ROOT, COVER), scene: 'cover', isCover: true });
console.log('待上传', jobs.length, '张');

async function upload(file, scene) {
  if (!fs.existsSync(file)) throw new Error('文件不存在 ' + file);
  let ch = null;
  for (let t = 0; t < 15; t++) {
    try { ch = await call('get_upload_channel', { scene }); } catch (e) {
      console.log('  通道报错重试', t + 1, (e.message || '').slice(0, 80));
      await new Promise(r => setTimeout(r, 4000)); continue;
    }
    if (ch && ch.upload_url) break;
    const s = JSON.stringify(ch || {});
    if (s.includes('10001') || s.includes('限') || s.includes('频繁')) {
      console.log('  限流，等 5s', t + 1);
      await new Promise(r => setTimeout(r, 5000)); continue;
    }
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

function keys(file, url) {
  const norm = path.relative(ROOT, file).replace(/\\/g, '/');
  const o = { [norm]: url, [path.basename(file)]: url };
  const m = norm.match(/output\/[^/]+\/(.+)$/);
  if (m) o[m[1]] = url;
  const im = norm.match(/images\/(.+)$/);
  if (im) o['images/' + im[1]] = url;
  return o;
}

(async () => {
  const map = {};
  let i = 0;
  for (const j of jobs) {
    i++;
    const url = await upload(j.file, j.scene);
    Object.assign(map, keys(j.file, url));
    if (j.isCover) map.__cover__ = url;
    console.log(`[${i}/${jobs.length}] ${j.isCover ? 'COVER ' : ''}${path.basename(j.file)} -> ${url}`);
  }
  const out = path.resolve(ROOT, OUT || 'wechat_payload/urlmap_tmp.json');
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, JSON.stringify(map, null, 1));
  console.log('url-map:', out, '| cover:', map.__cover__ || 'none');
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
