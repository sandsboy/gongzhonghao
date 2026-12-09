// 言序 MCP streamable-http 直连客户端（本机授权令牌）
// 用法: node _yanxu_mcp.js <tool_name> ['{"json":"params"}']  |  node _yanxu_mcp.js list
const fs = require('fs');
const path = require('path');
const os = require('os');
// 可移植（2026-12-05）：不写死用户目录 / 连接器 UUID。
// 换电脑后授权言序连接器，跑 scripts/_yanxu_token.js 生成 yanxu_token.tmp 即可；
// 若没有该临时文件，请改用自动解密凭据的可移植链路 scripts/_yx.js。
const BASE = path.join(os.homedir(), '.workbuddy', 'connectors');
let DIR = '';
if (fs.existsSync(BASE)) {
  for (const u of fs.readdirSync(BASE)) {
    const cand = path.join(BASE, u);
    if (fs.existsSync(path.join(cand, 'yanxu_token.tmp'))) { DIR = cand; break; }
  }
}
if (!DIR) {
  console.error('[停止] 未找到 yanxu_token.tmp：请先授权言序连接器并运行 scripts/_yanxu_token.js，或改用 scripts/_yx.js 链路。');
  process.exit(2);
}
const TOKEN = fs.readFileSync(path.join(DIR, 'yanxu_token.tmp'), 'utf8').trim();
const SESS_FILE = path.join(DIR, 'yanxu_session.tmp');
const URL = 'https://toolsvip.cn/mcp';

async function rpc(body, sid) {
  const headers = {
    'Content-Type': 'application/json',
    'Accept': 'application/json, text/event-stream',
    'Authorization': 'Bearer ' + TOKEN,
    'MCP-Protocol-Version': '2025-06-18',
  };
  if (sid) headers['Mcp-Session-Id'] = sid;
  const res = await fetch(URL, { method: 'POST', headers, body: JSON.stringify(body) });
  const newSid = res.headers.get('mcp-session-id');
  const ct = res.headers.get('content-type') || '';
  let data = null;
  if (ct.includes('text/event-stream')) {
    const txt = await res.text();
    for (const line of txt.split('\n')) {
      if (line.startsWith('data:')) {
        try { data = JSON.parse(line.slice(5).trim()); } catch (e) {}
      }
    }
  } else {
    try { data = await res.json(); } catch (e) {}
  }
  return { status: res.status, sid: newSid || sid, data };
}

(async () => {
  let sid = fs.existsSync(SESS_FILE) ? fs.readFileSync(SESS_FILE, 'utf8').trim() : '';
  // initialize
  if (!sid) {
    const init = await rpc({
      jsonrpc: '2.0', id: 0, method: 'initialize',
      params: { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'workbuddy-local', version: '1.0' } },
    });
    if (init.status !== 200) { console.error('INIT FAIL', init.status, JSON.stringify(init.data)); process.exit(1); }
    sid = init.sid;
    if (sid) fs.writeFileSync(SESS_FILE, sid);
    await rpc({ jsonrpc: '2.0', method: 'notifications/initialized' }, sid);
  }
  const [cmd, arg] = process.argv.slice(2);
  if (cmd === 'list') {
    const r = await rpc({ jsonrpc: '2.0', id: 1, method: 'tools/list' }, sid);
    const tools = (r.data && r.data.result && r.data.result.tools) || [];
    for (const t of tools) console.log(t.name, '|', (t.description || '').slice(0, 80));
  } else {
    const r = await rpc({
      jsonrpc: '2.0', id: 2, method: 'tools/call',
      params: { name: cmd, arguments: arg ? JSON.parse(arg) : {} },
    }, sid);
    console.log(JSON.stringify(r.data, null, 1));
  }
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
