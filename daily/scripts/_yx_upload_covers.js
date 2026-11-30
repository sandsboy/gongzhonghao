// 上传当日「独立封面」到言序 cover 通道，追加 __cover_N__ 到 urlmap_<D>.json
// 必须跑在 _yx_upload.js 之后（后者会重写 urlmap 文件）。
// 用法: node scripts/_yx_upload_covers.js --date 2026-11-11
const fs = require('fs');
const path = require('path');
const { call } = require('./_yx');

const ROOT = path.resolve(__dirname, '..');
const arg = (n, d = '') => { const i = process.argv.indexOf('--' + n); return i > -1 ? process.argv[i + 1] : d; };
const DATE = arg('date');
if (!DATE) { console.error('need --date'); process.exit(1); }

const CDIR = path.join(ROOT, 'output', DATE, 'covers');
const MAP = path.join(ROOT, 'wechat_payload', `urlmap_${DATE}.json`);
if (!fs.existsSync(CDIR)) { console.error('没有封面目录: ' + CDIR + '，先跑 make_covers.py'); process.exit(1); }

const covers = fs.readdirSync(CDIR)
  .filter(f => /^cover_\d+\.jpg$/i.test(f))
  .sort((a, b) => parseInt(a.match(/\d+/)[0], 10) - parseInt(b.match(/\d+/)[0], 10));
if (!covers.length) { console.error('封面为空: ' + CDIR); process.exit(1); }

async function upload(file) {
  let ch = null;
  for (let t = 0; t < 15; t++) {
    try { ch = await call('get_upload_channel', { scene: 'cover' }); }
    catch (e) { console.log('  通道报错重试', t + 1, (e.message || '').slice(0, 80)); await new Promise(r => setTimeout(r, 4000)); continue; }
    if (ch && ch.upload_url) break;
    const s = JSON.stringify(ch || {});
    if (s.includes('10001') || s.includes('限') || s.includes('频繁')) {
      console.log('  限流，等 5s', t + 1); await new Promise(r => setTimeout(r, 5000)); continue;
    }
    break;
  }
  if (!ch || !ch.upload_url) throw new Error('拿不到 cover 通道: ' + JSON.stringify(ch).slice(0, 200));
  const buf = fs.readFileSync(file);
  const form = new FormData();
  form.append('file', new Blob([buf], { type: 'image/jpeg' }), path.basename(file));
  const res = await fetch(ch.upload_url, { method: 'POST', body: form });
  const body = await res.json().catch(() => null);
  const url = body && body.data && body.data.url;
  if (!url) throw new Error('封面上传失败 ' + file + ' ' + res.status + ' ' + JSON.stringify(body).slice(0, 200));
  return url;
}

(async () => {
  const map = fs.existsSync(MAP) ? JSON.parse(fs.readFileSync(MAP, 'utf8')) : {};
  for (let i = 0; i < covers.length; i++) {
    const url = await upload(path.join(CDIR, covers[i]));
    const n = parseInt(covers[i].match(/\d+/)[0], 10);
    map[`__cover_${n}__`] = url;
    console.log(`[${i + 1}/${covers.length}] ${covers[i]} -> ${url}`);
  }
  fs.mkdirSync(path.dirname(MAP), { recursive: true });
  fs.writeFileSync(MAP, JSON.stringify(map, null, 1));
  console.log('封面直链已写入', MAP, '| 共', covers.length, '张');
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
