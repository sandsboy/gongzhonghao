// 言序 MCP 直连客户端（当前账号凭据自动定位 + 解密，供本机批量脚本使用）
// 用法: node scripts/_yx.js <tool> ['{"json":"params"}']  |  node scripts/_yx.js list
const fs = require('fs');
const path = require('path');
const os = require('os');
const crypto = require('crypto');

const BASE = path.join(os.homedir(), '.workbuddy', 'connectors');

function pickCred() {
  for (const u of fs.readdirSync(BASE)) {
    const f = path.join(BASE, u, '.credentials.v3.json');
    if (!fs.existsSync(f)) continue;
    let j;
    try { j = JSON.parse(fs.readFileSync(f, 'utf8')); } catch (e) { continue; }
    const hit = Object.keys(j.mcpOAuth || {}).find(k => k.toLowerCase().startsWith('yanxu'));
    if (hit) return { user: u, file: f, j, key: hit };
  }
  throw new Error('未找到 yanxu 凭据');
}

function token() {
  const { user, j, key } = pickCred();
  const node = j.mcpOAuth[key];
  if (node.expiresAt && Date.now() > node.expiresAt - 60000) {
    console.error('[warn] token 可能已过期', new Date(node.expiresAt).toLocaleString('zh-CN'));
  }
  const salt = Buffer.from(j.encryption.salt, 'base64');
  const ikm = Buffer.concat([fs.readFileSync(path.join(BASE, user, '.master.key')), Buffer.from(user)]);
  const k = Buffer.from(crypto.hkdfSync('sha256', ikm, salt, Buffer.from('workbuddy-oauth-credentials-v1'), 32));
  const f = node.accessToken;
  const dc = crypto.createDecipheriv('aes-256-gcm', k, Buffer.from(f.iv, 'base64'));
  dc.setAAD(Buffer.from(`${user}|${key}|accessToken`));
  dc.setAuthTag(Buffer.from(f.tag, 'base64'));
  return {
    token: Buffer.concat([dc.update(Buffer.from(f.ct, 'base64')), dc.final()]).toString('utf8'),
    url: node.serverUrl || 'https://toolsvip.cn/mcp',
    user,
  };
}

const T = token();
const SESS = path.join(os.tmpdir(), 'yx_session_' + T.user.slice(0, 8) + '.tmp');

async function rpc(body, sid) {
  const headers = {
    'Content-Type': 'application/json',
    Accept: 'application/json, text/event-stream',
    Authorization: 'Bearer ' + T.token,
    'MCP-Protocol-Version': '2025-06-18',
  };
  if (sid) headers['Mcp-Session-Id'] = sid;
  const res = await fetch(T.url, { method: 'POST', headers, body: JSON.stringify(body) });
  const newSid = res.headers.get('mcp-session-id');
  const ct = res.headers.get('content-type') || '';
  let data = null;
  if (ct.includes('text/event-stream')) {
    const txt = await res.text();
    for (const line of txt.split('\n')) {
      if (line.startsWith('data:')) { try { data = JSON.parse(line.slice(5).trim()); } catch (e) {} }
    }
  } else {
    try { data = await res.json(); } catch (e) {}
  }
  return { status: res.status, sid: newSid || sid, data };
}

let SID = fs.existsSync(SESS) ? fs.readFileSync(SESS, 'utf8').trim() : '';

async function ensure() {
  if (SID) return SID;
  const init = await rpc({
    jsonrpc: '2.0', id: 0, method: 'initialize',
    params: { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'wb-local', version: '1.1' } },
  });
  if (init.status !== 200) throw new Error('INIT FAIL ' + init.status + ' ' + JSON.stringify(init.data).slice(0, 200));
  SID = init.sid;
  if (SID) fs.writeFileSync(SESS, SID);
  await rpc({ jsonrpc: '2.0', method: 'notifications/initialized' }, SID);
  return SID;
}

// 调用工具，返回解析后的对象（MCP 的 text 内容按 JSON 解析，失败则原样返回字符串）
async function call(tool, args = {}) {
  const sid = await ensure();
  const r = await rpc({ jsonrpc: '2.0', id: 2, method: 'tools/call', params: { name: tool, arguments: args } }, sid);
  if (!r.data || !r.data.result) throw new Error('NO RESULT ' + r.status + ' ' + JSON.stringify(r.data).slice(0, 300));
  const result = r.data.result;
  const text = (result.content || []).map(c => c.text || '').join('');
  if (result.isError) throw new Error('TOOL ERROR: ' + text.slice(0, 400));
  try { return JSON.parse(text); } catch (e) { return text; }
}

module.exports = { call, token: T };

if (require.main === module) {
  (async () => {
    const [cmd, arg] = process.argv.slice(2);
    if (cmd === 'list') {
      const sid = await ensure();
      const r = await rpc({ jsonrpc: '2.0', id: 1, method: 'tools/list' }, sid);
      for (const t of (r.data && r.data.result && r.data.result.tools) || []) console.log(t.name, '|', (t.description || '').slice(0, 70));
    } else {
      const out = await call(cmd, arg ? JSON.parse(arg) : {});
      console.log(JSON.stringify(out, null, 1));
    }
  })().catch(e => { console.error('ERR', e.message); process.exit(1); });
}
