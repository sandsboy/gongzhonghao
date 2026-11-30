// 批量把某天所有待推图片经言序一次性通道上传，生成 --url-map
// 用法: node scripts/_yanxu_upload.js --date 2026-10-30 [--out wechat_payload/urlmap_2026-10-30.json]
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const ROOT = path.resolve(__dirname, '..');

function arg(name, def = '') {
  const i = process.argv.indexOf('--' + name);
  return i > -1 && process.argv[i + 1] ? process.argv[i + 1] : def;
}
const DATE = arg('date');
if (!DATE) { console.error('need --date YYYY-MM-DD'); process.exit(1); }

function mcp(tool, args = {}) {
  const out = execFileSync('node', ['scripts/_yanxu_mcp.js', tool, JSON.stringify(args)], { encoding: 'utf8', cwd: ROOT });
  const j = JSON.parse(out);
  if (j.result && j.result.isError) throw new Error('MCP isError: ' + JSON.stringify(j.result).slice(0, 300));
  const text = j.result && j.result.content && j.result.content[0] && j.result.content[0].text;
  return JSON.parse(text);
}

const files = [];
for (const d of [path.join(ROOT, `drafts/${DATE}.json`), path.join(ROOT, `drafts/${DATE}-stickers.json`)]) {
  if (!fs.existsSync(d)) continue;
  const draft = JSON.parse(fs.readFileSync(d, 'utf8'));
  for (const a of draft.articles || []) {
    for (const im of a.images || []) if (im.src) files.push(path.join(ROOT, im.src));
    for (const im of a.bg_images || []) if (im.src) files.push(path.join(ROOT, im.src));
  }
}
const sroot = path.join(ROOT, 'output', DATE, 'stickers');
if (fs.existsSync(sroot)) {
  for (const d of fs.readdirSync(sroot).filter(d => /^\d+_/.test(d)).sort()) {
    const dir = path.join(sroot, d);
    for (const f of fs.readdirSync(dir).filter(f => f.endsWith('.jpg')).sort()) files.push(path.join(dir, f));
  }
}
// 去重 + 只保留存在且已压过的 jpg
const uniq = [...new Set(files.map(f => path.normalize(f)))].filter(f => fs.existsSync(f));
console.log('待上传', uniq.length, '张');

(async () => {
  const map = {};
  let i = 0;
  for (const f of uniq) {
    i++;
    let ch = null;
    for (let t = 0; t < 12; t++) {
      ch = mcp('get_upload_channel', { scene: 'body' });
      if (ch && ch.upload_url) break;
      const msg = JSON.stringify(ch || {});
      if (msg.includes('10001') || msg.includes('限') || msg.includes('频繁')) {
        console.log('  通道限流，等待 5s 重试', t + 1);
        await new Promise(r => setTimeout(r, 5000));
        continue;
      }
      break;
    }
    if (!ch || !ch.upload_url) { console.error('拿不到上传通道', JSON.stringify(ch).slice(0, 200)); process.exit(1); }
    const buf = fs.readFileSync(f);
    const form = new FormData();
    form.append('file', new Blob([buf], { type: 'image/jpeg' }), path.basename(f));
    const res = await fetch(ch.upload_url, { method: 'POST', body: form });
    const body = await res.json().catch(() => null);
    const url = body && body.data && body.data.url;
    if (!url) { console.error('上传失败', f, res.status, JSON.stringify(body)); process.exit(1); }
    const norm = f.replace(/\\/g, '/');
    const m = norm.match(/output\/(2026-\d{2}-\d{2}\/.+)$/);
    const keys = new Set([norm, m && 'output/' + m[1], m && m[1]]);
    const sm = norm.match(/stickers\/(\d+)_[^/]+\/(.+)$/);
    if (sm) { keys.add(`stickers/${sm[1]}/${sm[2]}`); keys.add(`stickers/${sm[1]}/${path.basename(f)}`); }
    for (const k of keys) if (k) map[k] = url;
    console.log(`[${i}/${uniq.length}]`, path.basename(f), '->', url.slice(0, 62));
  }
  const out = path.resolve(ROOT, arg('out', `wechat_payload/urlmap_${DATE}.json`));
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, JSON.stringify(map, null, 1));
  console.log('url-map 写入', out, '共', Object.keys(map).length, '个 key');
})();
