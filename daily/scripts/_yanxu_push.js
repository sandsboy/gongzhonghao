// 逐篇 create_article → publish_article（言序，目标：草稿箱）
// 用法: node scripts/_yanxu_push.js --dir wechat_payload/2026-10-30-yanxu
//       [--account 吃喝玩乐GOO]  按名字挑公众号（默认 吃喝玩乐GOO，用户 2026-10-30 定调）
// 账号绝不硬编码：运行时 list_wechat_accounts 实时解析；目标号不在列表里就报错退出，
// 禁止悄悄改推别的号（曾经错推过「测试」号）。
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const ROOT = path.resolve(__dirname, '..');
const ACCOUNT_NAME = '吃喝玩乐GOO';
const THEME_ID = 'blackgold';

function arg(name, def = '') {
  const i = process.argv.indexOf('--' + name);
  return i > -1 && process.argv[i + 1] ? process.argv[i + 1] : def;
}
const DIR = path.resolve(ROOT, arg('dir', 'wechat_payload/2026-10-26-yanxu'));
if (!fs.existsSync(DIR)) { console.error('no dir', DIR); process.exit(1); }
const WANT_ACCOUNT = arg('account', ACCOUNT_NAME);

function mcp(tool, args) {
  const out = execFileSync('node', ['scripts/_yanxu_mcp.js', tool, JSON.stringify(args)], { encoding: 'utf8', cwd: ROOT });
  const j = JSON.parse(out);
  if (j.result && j.result.isError) throw new Error('MCP isError: ' + JSON.stringify(j.result).slice(0, 400));
  const text = j.result && j.result.content && j.result.content[0] && j.result.content[0].text;
  return JSON.parse(text);
}

// 实时解析目标公众号：只认名字，找不到就停（不要拿别的号顶上）
function resolveAccount() {
  const r = mcp('list_wechat_accounts', {});
  const list = r.list || r.data && r.data.list || r.accounts || [];
  const hit = list.find(a => a.name === WANT_ACCOUNT);
  if (!hit) {
    console.error(`[停止] 言序绑定列表里没有「${WANT_ACCOUNT}」，现有：${list.map(a => a.name).join('、') || '(空)'}。`);
    console.error('请先在言序里绑定目标公众号再推，禁止改推其他账号。');
    process.exit(2);
  }
  console.log(`[账号] ${hit.name} account_id=${hit.account_id}`);
  return hit.account_id;
}
const ACCOUNT_ID = resolveAccount();

// token 2 小时过期：推送耗时（限流排队）可能超过有效期，每篇推前自动续期，避免后半程失败。
const TOKEN_FILE = path.join(ROOT, 'scripts', 'yanxu_token.tmp');
function ensureToken() {
  let age = Infinity;
  try { age = (Date.now() - fs.statSync(TOKEN_FILE).mtimeMs) / 60000; } catch (e) {}
  if (age > 90) {
    console.log(`[token] 已约${Math.round(age)}分钟，自动续期`);
    try { execFileSync('node', ['scripts/_yanxu_token.js'], { encoding: 'utf8', cwd: ROOT }); }
    catch (e) { console.error('[token] 续期失败', e.message); }
  }
}

const sleep = ms => new Promise(r => setTimeout(r, ms));
const isLimited = o => JSON.stringify(o || {}).includes('10001');

// 限流时轮询重试：最多等 70 分钟
async function publishWithRetry(infoId) {
  const deadline = Date.now() + 70 * 60 * 1000;
  let tries = 0;
  while (Date.now() < deadline) {
    tries++;
    let pub;
    try { pub = mcp('publish_article', { info_id: infoId, account_id: ACCOUNT_ID, theme_id: THEME_ID }); }
    catch (e) { pub = { err: e.message }; }
    if (!isLimited(pub)) return pub;
    console.log(`  限流中(第${tries}次)，等 5 分钟再试`);
    await sleep(5 * 60 * 1000);
  }
  return { err: 'timeout waiting rate limit' };
}

(async () => {
  const files = fs.readdirSync(DIR).filter(f => f.endsWith('.json') && f !== '_push_result.json').sort();
  const RES = path.join(DIR, '_push_result.json');
  const prev = fs.existsSync(RES) ? JSON.parse(fs.readFileSync(RES, 'utf8')) : [];
  const done = new Set(prev.filter(r => r.ok).map(r => r.f));
  const results = prev.filter(r => r.ok);
  for (const f of files) {
    ensureToken();
    if (done.has(f)) { console.log('[跳过·已推]', f); continue; }
    const payload = JSON.parse(fs.readFileSync(path.join(DIR, f), 'utf8'));
    const title = payload.title;
    try {
      const created = mcp('create_article', payload);
      const infoId = created.info_id || created.id || (created.data && (created.data.info_id || created.data.id));
      if (!infoId) { console.error('[建稿失败]', f, JSON.stringify(created).slice(0, 300)); results.push({ f, title, ok: false }); continue; }
      const pub = await publishWithRetry(infoId);
      const ok = !(pub && pub.code && pub.code !== 0) && !(pub && pub.err);
      console.log(`[${ok ? 'OK' : 'FAIL'}] ${title} | info_id=${infoId} | publish=${JSON.stringify(pub).slice(0, 200)}`);
      results.push({ f, title, info_id: infoId, ok, publish: pub });
      fs.writeFileSync(RES, JSON.stringify(results, null, 1));
    } catch (e) {
      console.error('[异常]', f, title, e.message.slice(0, 300));
      results.push({ f, title, ok: false, err: e.message.slice(0, 300) });
      fs.writeFileSync(RES, JSON.stringify(results, null, 1));
    }
  }
  fs.writeFileSync(RES, JSON.stringify(results, null, 1));
  const okN = results.filter(r => r.ok).length;
  console.log(`完成 ${okN}/${results.length}`);
})();
