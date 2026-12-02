/**
 * scripts/test-netlify-adapter.mjs —— 离线验证 Netlify 适配层
 *
 * 不依赖 Netlify CLI：直接构造 Web Request 调用 netlify/functions/api.mjs，
 * 检验它能否把请求正确翻译给现有控制器、并把响应正确翻译回来。
 * 用法：node scripts/test-netlify-adapter.mjs
 */
const BASE = process.env.ADAPTER_BASE || 'http://localhost'; // 仅用于构造 URL

let pass = 0, fail = 0;
const issues = [];
const ok = (n, c, d = '') => {
  if (c) { pass++; console.log(`  ✅ ${n}${d ? `  (${d})` : ''}`); }
  else { fail++; issues.push(`${n} ${d}`); console.log(`  ❌ ${n}${d ? `  (${d})` : ''}`); }
};

const { default: handler } = await import('../netlify/functions/api.mjs');

/** 构造一个 Netlify 风格的请求并调用适配层 */
async function call(splat, { method = 'GET', query = '', headers = {}, body = null } = {}) {
  // Netlify 会把 /api/* 的 splat 放在查询参数里
  const url = `${BASE}/.netlify/functions/api?splat=${encodeURIComponent(splat)}${query ? '&' + query : ''}`;
  const init = { method, headers: { ...headers } };
  if (body !== null) {
    init.body = JSON.stringify(body);
    init.headers['content-type'] = 'application/json';
  }
  const res = await handler(new Request(url, init), {});
  const text = await res.text();
  let json = null;
  try { json = JSON.parse(text); } catch { /* 非 JSON */ }
  return { status: res.status, headers: res.headers, text, json };
}

console.log('\n=========== Netlify 适配层离线验证 ===========\n');

// 先启动一个内存库（适配层依赖 lib/db.js，未配置数据库时自动用 pg-mem）
const { query, healthCheck, isSchemaReady, applySchema } = await import('../lib/db.js');
const { seedDatabase } = await import('../lib/seed.js');
const { readFile } = await import('node:fs/promises');
const path = await import('node:path');

const health = await healthCheck();
ok('数据库驱动可用', health.ok, health.driver);

if (!(await isSchemaReady())) {
  const sql = await readFile(path.join(process.cwd(), 'lib', 'schema.sql'), 'utf8');
  await applySchema(sql);
  const rep = await seedDatabase();
  console.log(`     (已初始化演示数据: ${JSON.stringify(rep)})`);
}

/* 1. 健康检查 */
console.log('\n【1】健康检查与路由');
{
  const r = await call('health');
  ok('health 返回 200', r.status === 200);
  ok('返回 Netlify 平台标识', r.json?.data?.platform === 'netlify', r.json?.data?.platform);
  ok('Content-Type 正确', r.headers.get('content-type')?.includes('application/json'));

  const notFound = await call('not-exist');
  ok('不存在的接口返回 404', notFound.status === 404, notFound.json?.message);

  const traversal = await call('../../package.json');
  ok('路径穿越被拦截', traversal.status === 404, `status=${traversal.status}`);
}

/* 2. 公共 GET 接口 */
console.log('\n【2】GET 接口转发');
{
  const ev = await call('events', { query: 'pageSize=5' });
  ok('赛事列表可用', ev.status === 200 && Array.isArray(ev.json?.data?.rows),
    `${ev.json?.data?.rows?.length} 条`);

  const cats = await call('events', { query: 'action=categories&onlyOpen=1' });
  ok('分类接口可用且带筛选', cats.json?.data?.rows?.length > 0,
    cats.json?.data?.rows?.map((c) => `${c.name}:${c.event_cnt}`).join(' '));

  const pub = await call('results', { query: 'action=published' });
  ok('已公布成绩赛事可用', pub.json?.success && pub.json.data.rows.length > 0,
    `${pub.json?.data?.rows?.length} 场`);

  const status = await call('setup', { query: 'action=status' });
  ok('setup/status 可用', status.json?.data?.health?.ok === true);
}

/* 3. 登录（验证 Cookie 透传） */
console.log('\n【3】登录与 Cookie 透传');
let adminCookie = '';
let stuCookie = '';
{
  const login = await call('auth', {
    method: 'POST', query: 'action=login',
    body: { username: 'admin', password: 'admin' },
  });
  ok('管理员登录成功', login.json?.success, login.json?.message);
  const setCookie = login.headers.get('set-cookie') || '';
  ok('响应包含 Set-Cookie', setCookie.includes('ses_token='), setCookie.slice(0, 40));
  adminCookie = setCookie.split(';')[0];

  const login2 = await call('auth', {
    method: 'POST', query: 'action=login',
    body: { username: '20240001', password: '123456' },
  });
  stuCookie = (login2.headers.get('set-cookie') || '').split(';')[0];
  ok('学生登录成功', login2.json?.success);
}

/* 4. 带 Cookie 的鉴权接口 */
console.log('\n【4】Cookie 鉴权');
{
  const me = await call('auth', { query: 'action=me', headers: { cookie: stuCookie } });
  ok('带 Cookie 能取回当前用户', me.json?.data?.user?.username === '20240001',
    me.json?.data?.user?.username);

  const noCookie = await call('auth', { query: 'action=me' });
  ok('无 Cookie 返回 user=null', noCookie.json?.data?.user === null);

  const stats = await call('stats', { headers: { cookie: stuCookie } });
  ok('学生访问管理员统计被拒绝(403)', stats.status === 403, `status=${stats.status}`);

  const statsAdmin = await call('stats', { headers: { cookie: adminCookie } });
  ok('管理员访问统计成功', statsAdmin.json?.success,
    JSON.stringify(statsAdmin.json?.data?.overview));
}

/* 5. POST / PATCH / DELETE 方法 */
console.log('\n【5】写操作');
let testEventId = null;
{
  const create = await call('events', {
    method: 'POST', headers: { cookie: adminCookie },
    body: {
      title: `适配层测试赛事-${Date.now()}`,
      categoryId: 1, location: '测试场地',
      signStart: new Date(Date.now() - 3600_000).toISOString(),
      signEnd: new Date(Date.now() + 86400_000).toISOString(),
      eventTime: new Date(Date.now() + 3 * 86400_000).toISOString(),
      quota: 10, level: '校级', status: 'published',
    },
  });
  testEventId = create.json?.data?.id;
  ok('POST 新增赛事成功', create.json?.success && Boolean(testEventId), `id=${testEventId}`);

  const patch = await call('events', {
    method: 'PATCH', query: `id=${testEventId}`, headers: { cookie: adminCookie },
    body: { status: 'draft' },
  });
  ok('PATCH 修改状态成功', patch.json?.success, patch.json?.message);

  const del = await call('events', {
    method: 'DELETE', query: `id=${testEventId}`, headers: { cookie: adminCookie },
  });
  ok('DELETE 删除赛事成功', del.json?.success, del.json?.message);
}

/* 6. 错误处理 */
console.log('\n【6】错误处理');
{
  const badJson = await handler(new Request(
    `${BASE}/.netlify/functions/api?splat=auth&action=login`,
    { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{bad json' }
  ), {});
  ok('非法 JSON 不导致 500 崩溃', badJson.status === 400 || badJson.status === 200,
    `status=${badJson.status}`);

  const allowed = await call('users', { query: 'role=student', headers: { cookie: adminCookie } });
  ok('users 接口在白名单内可访问', allowed.status === 200, `status=${allowed.status}`);
}

console.log('\n============================================');
console.log(`合计 ${pass + fail} 项 · 通过 ${pass} · 异常 ${fail}`);
if (issues.length) { console.log('\n问题：'); issues.forEach((i) => console.log('  ❌ ' + i)); }
console.log(fail === 0 ? '结论：Netlify 适配层工作正常 ✅' : '结论：适配层存在问题 ⚠️');
process.exit(fail ? 1 : 0);
