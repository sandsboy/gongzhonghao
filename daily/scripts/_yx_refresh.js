// 刷新言序 MCP 的过期 accessToken（本机凭据自愈，供无人值守的自动化使用）
// 依据 toolsvip.cn/.well-known/oauth-authorization-server：grant_types_supported 含 refresh_token，
// token_endpoint_auth_methods_supported = ["none"]（公共客户端，只需 client_id）。
// 关键坑（2026-11-12 实测）：/token 刷新必须带 code_verifier 字段，否则返回 {"ret":10000,"msg":"系统错误"}；
// 带上后正常返回 access_token。refresh_token 为一次性，成功后会被轮换，必须把新值写回所有凭据目录。
// 用法: node scripts/_yx_refresh.js
const fs = require('fs');
const path = require('path');
const os = require('os');
const crypto = require('crypto');

const BASE = path.join(os.homedir(), '.workbuddy', 'connectors');
const TOKEN_ENDPOINT = 'https://toolsvip.cn/token';
const INFO = 'workbuddy-oauth-credentials-v1';

function cred(dir) {
  const file = path.join(dir, '.credentials.v3.json');
  if (!fs.existsSync(file)) return null;
  const j = JSON.parse(fs.readFileSync(file, 'utf8'));
  const serverKey = Object.keys(j.mcpOAuth || {}).find(k => k.toLowerCase().startsWith('yanxu'));
  if (!serverKey) return null;
  const userId = path.basename(dir);
  const mk = fs.readFileSync(path.join(dir, '.master.key'));
  const ikm = Buffer.concat([mk, Buffer.from(userId)]);
  const key = Buffer.from(crypto.hkdfSync('sha256', ikm, Buffer.from(j.encryption.salt, 'base64'), Buffer.from(INFO), 32));
  return { file, j, serverKey, userId, key };
}

function decrypt(c, field) {
  const f = c.j.mcpOAuth[c.serverKey][field];
  const d = crypto.createDecipheriv('aes-256-gcm', c.key, Buffer.from(f.iv, 'base64'));
  d.setAAD(Buffer.from(`${c.userId}|${c.serverKey}|${field}`));
  d.setAuthTag(Buffer.from(f.tag, 'base64'));
  return Buffer.concat([d.update(Buffer.from(f.ct, 'base64')), d.final()]).toString('utf8');
}

function encrypt(c, field, plain) {
  const iv = crypto.randomBytes(12);
  const ci = crypto.createCipheriv('aes-256-gcm', c.key, iv);
  ci.setAAD(Buffer.from(`${c.userId}|${c.serverKey}|${field}`));
  const ct = Buffer.concat([ci.update(Buffer.from(plain, 'utf8')), ci.final()]);
  return { iv: iv.toString('base64'), ct: ct.toString('base64'), tag: ci.getAuthTag().toString('base64') };
}

async function tryRefresh(c) {
  const node = c.j.mcpOAuth[c.serverKey];
  const rt = decrypt(c, 'refreshToken');
  const cid = ((c.j.mcpClientInfo || {})[c.serverKey] || {}).client_id;
  if (!cid) throw new Error('缺少 client_id');
  const body = new URLSearchParams({
    grant_type: 'refresh_token',
    refresh_token: rt,
    client_id: cid,
    scope: 'mcp',
    code_verifier: crypto.randomBytes(32).toString('base64url'),
  });
  const res = await fetch(TOKEN_ENDPOINT, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded', Accept: 'application/json' },
    body,
  });
  const txt = await res.text();
  let out;
  try { out = JSON.parse(txt); } catch (e) { throw new Error('非 JSON 响应: ' + txt.slice(0, 160)); }
  if (!out.access_token) throw new Error((out.error_description || out.msg || txt).slice(0, 160));
  return out;
}

(async () => {
  const all = fs.readdirSync(BASE)
    .map(u => cred(path.join(BASE, u)))
    .filter(Boolean);
  if (!all.length) throw new Error('未找到言序凭据');

  let got = null;
  for (const c of all) {
    try {
      got = await tryRefresh(c);
      console.log('刷新成功，来源用户目录', c.userId.slice(0, 8), '| 响应字段', Object.keys(got).join(','));
      break;
    } catch (e) { console.error('刷新失败', c.userId.slice(0, 8), e.message); }
  }
  if (!got) throw new Error('所有 refresh_token 均不可用，需要用户在连接器里重新授权');

  for (const c of all) {
    const node = c.j.mcpOAuth[c.serverKey];
    node.accessToken = encrypt(c, 'accessToken', got.access_token);
    node.refreshToken = encrypt(c, 'refreshToken', got.refresh_token || got.access_token);
    node.expiresAt = Date.now() + (Number(got.expires_in) || 3600) * 1000;
    node.tokenType = got.token_type || 'Bearer';
    fs.writeFileSync(c.file + '.bak', fs.readFileSync(c.file));
    fs.writeFileSync(c.file, JSON.stringify(c.j, null, 1));
    console.log('已写回', c.userId.slice(0, 8), '到期', new Date(node.expiresAt).toLocaleString('zh-CN'));
    for (const p of [
      path.join(os.tmpdir(), 'yx_session_' + c.userId.slice(0, 8) + '.tmp'),
      path.join(BASE, c.userId, 'yanxu_session.tmp'),
    ]) { try { fs.unlinkSync(p); } catch (e) {} }
  }
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
