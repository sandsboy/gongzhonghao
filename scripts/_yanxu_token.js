// 从本机 connector 凭据解密言序 accessToken，写入 scripts/yanxu_token.tmp
// 用法: node scripts/_yanxu_token.js
// 原理（2026-10-30 实测）: .credentials.v3.json 的 mcpOAuth.<serverKey>.accessToken 是
// AES-256-GCM 密文（iv/ct/tag 分字段 base64）。key = HKDF(sha256, ikm=masterKey+userId,
// salt=header.salt, info='workbuddy-oauth-credentials-v1', 32)，AAD = userId|serverKey|accessToken。
// 坑：tag 必须单独 setAuthTag，不能拼在 ct 后面。
const fs = require('fs');
const path = require('path');
const os = require('os');
const crypto = require('crypto');

const USER = 'eb3e440a-a0d8-4bc4-8391-2584eabf1838';
const DIR = path.join(os.homedir(), '.workbuddy', 'connectors', USER);
const d = JSON.parse(fs.readFileSync(path.join(DIR, '.credentials.v3.json'), 'utf8'));
const salt = Buffer.from(d.encryption.salt, 'base64');
const mk = fs.readFileSync(path.join(DIR, '.master.key'));
const ikm = Buffer.concat([mk, Buffer.from(USER)]);

let found = 0;
for (const [sk, node] of Object.entries(d.mcpOAuth || {})) {
  if (!sk.toLowerCase().includes('yanxu')) continue;
  for (const field of ['accessToken', 'refreshToken']) {
    const f = node[field];
    if (!f) continue;
    try {
      const key = Buffer.from(crypto.hkdfSync('sha256', ikm, salt, Buffer.from('workbuddy-oauth-credentials-v1'), 32));
      const dc = crypto.createDecipheriv('aes-256-gcm', key, Buffer.from(f.iv, 'base64'));
      dc.setAAD(Buffer.from(`${USER}|${sk}|${field}`));
      dc.setAuthTag(Buffer.from(f.tag, 'base64'));
      const pt = Buffer.concat([dc.update(Buffer.from(f.ct, 'base64')), dc.final()]).toString('utf8');
      if (field === 'accessToken') {
        const out = path.join(DIR, 'yanxu_token.tmp');   // _yanxu_mcp.js 从这里读
        fs.writeFileSync(out, pt);
        console.log('OK yanxu accessToken len=' + pt.length + ' -> ' + out);
        found = 1;
      }
    } catch (e) { console.error(field, 'FAIL', e.message); }
  }
  if (node.expiresAt) console.log('expiresAt', new Date(node.expiresAt).toLocaleString('zh-CN'));
}
if (!found) { console.error('未找到 yanxu accessToken（连接器可能没绑定或凭据文件为空）'); process.exit(1); }
