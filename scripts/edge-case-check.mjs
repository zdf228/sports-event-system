/**
 * scripts/edge-case-check.mjs —— 边界与异常路径自查
 * 专门针对「用户实际操作时会碰到、但常规测试没覆盖」的场景。
 */
const BASE = process.argv[2] || 'http://127.0.0.1:3000';
let pass = 0, fail = 0;
const bad = [];

const ok = (n, c, d = '') => {
  if (c) { pass++; console.log(`  ✅ ${n}${d ? `  (${d})` : ''}`); }
  else { fail++; bad.push(`${n}  ${d}`); console.log(`  ❌ ${n}${d ? `  (${d})` : ''}`); }
};

async function login(u, p) {
  const r = await fetch(`${BASE}/api/auth?action=login`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username: u, password: p }),
  });
  const cookie = r.headers.getSetCookie().map((c) => c.split(';')[0]).join('; ');
  return cookie;
}
function C(cookie) {
  const q = async (path, opt = {}) => {
    const r = await fetch(BASE + path, {
      method: opt.method || 'GET',
      headers: { 'Content-Type': 'application/json', ...(cookie ? { Cookie: cookie } : {}) },
      body: opt.body ? JSON.stringify(opt.body) : undefined,
    });
    let j = null; try { j = await r.json(); } catch { /* */ }
    return { status: r.status, json: j };
  };
  return {
    get: (p) => q(p),
    post: (p, b) => q(p, { method: 'POST', body: b }),
    patch: (p, b) => q(p, { method: 'PATCH', body: b }),
    put: (p, b) => q(p, { method: 'PUT', body: b }),
    del: (p) => q(p, { method: 'DELETE' }),
  };
}

const adminC = await login('admin', 'admin');
const A = C(adminC);
const stuC = await login('20240002', '123456');
const S = C(stuC);
const anon = C('');

console.log('\n============ 边界与异常路径自查 ============\n');

/* 1. 成绩录入边界 */
console.log('【1】成绩录入边界');
{
  const pub = await A.get('/api/results?action=published');
  const ev = pub.json.data.rows[0];
  const cand = await A.get(`/api/results?action=candidates&eventId=${ev.id}`);
  const one = cand.json.data.rows[0];

  // 极高分数不应崩溃
  const huge = await A.post('/api/results', { eventId: ev.id, userId: one.user_id, score: 9999999 });
  ok('超大成绩被拒绝或接受但不崩溃', huge.status === 200 || huge.status === 400, `status=${huge.status}`);

  // 小数成绩
  const dec = await A.post('/api/results', {
    eventId: ev.id, userId: one.user_id, score: 118.567, scoreText: '1:58.567',
  });
  ok('小数成绩可保存', dec.json?.success, dec.json?.message);

  // 成绩文本超长
  const longText = await A.post('/api/results', {
    eventId: ev.id, userId: one.user_id, score: 120, scoreText: 'x'.repeat(200),
  });
  ok('超长成绩文本被拒绝', longText.status === 400, longText.json?.message);

  // 不存在的赛事
  const noEv = await A.post('/api/results', { eventId: 999999, userId: one.user_id, score: 10 });
  ok('不存在的赛事录入成绩被拒绝', noEv.status === 404 || noEv.status === 400, `status=${noEv.status}`);

  // 缺参
  const noParam = await A.post('/api/results', {});
  ok('缺少参数被拒绝', noParam.status === 400, noParam.json?.message);

  // 还原成绩
  await A.post('/api/results', { eventId: ev.id, userId: one.user_id, score: 118.5, scoreText: '1:58:30' });
}

/* 2. 公布成绩边界 */
console.log('\n【2】公布成绩边界');
{
  const pub = await A.get('/api/results?action=published');
  const ev = pub.json.data.rows[0];
  // 重复公布不应报错
  const again = await A.post('/api/results?action=publish', { eventId: ev.id });
  ok('重复公布成绩不报错', again.json?.success, again.json?.message);
  // 非法 scope
  const badScope = await A.post('/api/results?action=publish', { eventId: ev.id, scope: 'xxx' });
  ok('非法 scope 按全部处理或拒绝', badScope.json?.success === true || badScope.status === 400);
}

/* 3. 注册 / 登录边界 */
console.log('\n【3】注册登录边界');
{
  // 用时间戳后缀，避免重复运行时用户名冲突
  const uniq = Date.now().toString().slice(-6);
  const noConfirm = await anon.post('/api/auth?action=register', {
    username: `edge${uniq}`, password: '123456', realName: '测试', studentNo: `2024${uniq}`,
  });
  ok('不传 confirmPassword 时按原密码通过', noConfirm.json?.success || noConfirm.status === 400,
    noConfirm.json?.message);

  const tooLong = await anon.post('/api/auth?action=register', {
    username: 'a'.repeat(50), password: '123456', realName: '测试', studentNo: '20247777',
  });
  ok('超长用户名被拒绝', tooLong.status === 400, tooLong.json?.message);

  const spaceUser = await anon.post('/api/auth?action=register', {
    username: 'bad user', password: '123456', realName: '测试', studentNo: '20246666',
  });
  ok('用户名含空格被拒绝', spaceUser.status === 400, spaceUser.json?.message);

  const emptyLogin = await anon.post('/api/auth?action=login', { username: '', password: '' });
  ok('空用户名登录被拒绝', emptyLogin.status === 400, emptyLogin.json?.message);

  const xssReg = await anon.post('/api/auth?action=register', {
    username: `xss${Date.now().toString().slice(-6)}`, password: '123456',
    realName: '<script>alert(1)</script>', studentNo: `2025${Date.now().toString().slice(-4)}`,
  });
  ok('XSS 载荷注册不崩溃', xssReg.status === 200 || xssReg.status === 400, `status=${xssReg.status}`);
}

/* 4. 报名边界 */
console.log('\n【4】报名边界');
{
  const open = await anon.get('/api/events?pageSize=20&onlyOpen=1');
  const ev = open.json.data.rows[0];

  // 学生报名已截止赛事
  const closed = await A.get('/api/events?pageSize=20&status=closed');
  const closedEv = closed.json.data.rows[0];
  const regClosed = await S.post('/api/registrations', {
    eventId: closedEv.id, realName: '李明轩', studentNo: '20240002', phone: '13800138002',
  });
  ok('报名已截止赛事被拒绝', regClosed.status === 400, regClosed.json?.message);

  // 管理员不能报名
  const adminReg = await A.post('/api/registrations', {
    eventId: ev.id, realName: '管理员', studentNo: '20240001', phone: '13800138001',
  });
  ok('管理员报名被拒绝', adminReg.status === 403, adminReg.json?.message);

  // 非法 eventId
  const badEv = await S.post('/api/registrations', {
    eventId: -1, realName: '李明轩', studentNo: '20240002', phone: '13800138002',
  });
  ok('非法 eventId 被拒绝', badEv.status === 400, badEv.json?.message);
}

/* 5. 通知边界 */
console.log('\n【5】通知边界');
{
  const badId = await S.patch('/api/notifications?id=999999');
  ok('标记不存在的通知返回 404', badId.status === 404, badId.json?.message);

  const noId = await S.patch('/api/notifications');
  ok('缺少通知 id 被拒绝', noId.status === 400, noId.json?.message);

  const other = await anon.patch('/api/notifications?id=1');
  ok('未登录标记通知被拒绝(401)', other.status === 401, `status=${other.status}`);
}

/* 6. 赛事编辑边界 */
console.log('\n【6】赛事编辑边界');
{
  const d = await A.get('/api/events?pageSize=20');
  const ev = d.json.data.rows[0];

  // 名额改小于已通过人数
  const shrink = await A.put(`/api/events?id=${ev.id}`, {
    title: ev.title, categoryId: ev.category_id, location: ev.location,
    eventTime: ev.event_time, signStart: ev.sign_start, signEnd: ev.sign_end,
    quota: 0, level: ev.level, status: ev.status, description: ev.description || '',
  });
  ok('名额改小于已通过人数被拒绝', shrink.status === 400, shrink.json?.message);

  // 时间倒序
  const badTime = await A.put(`/api/events?id=${ev.id}`, {
    title: ev.title, categoryId: ev.category_id, location: ev.location,
    eventTime: ev.event_time, signStart: ev.sign_end, signEnd: ev.sign_start,
    quota: ev.quota, level: ev.level, status: ev.status, description: ev.description || '',
  });
  ok('时间倒序被拒绝', badTime.status === 400, badTime.json?.message);

  // 非法状态
  const badStatus = await A.patch(`/api/events?id=${ev.id}`, { status: 'xxx' });
  ok('非法赛事状态被拒绝', badStatus.status === 400, badStatus.json?.message);
}

/* 7. 权限矩阵 */
console.log('\n【7】权限矩阵');
{
  const probes = [
    ['GET', '/api/stats', 403],
    ['GET', '/api/users?role=student', 403],
    ['GET', '/api/results?action=overview', 403],
    ['GET', '/api/notifications?action=admin', 403],
  ];
  for (const [m, p, expect] of probes) {
    const r = await S.get(p);
    ok(`学生访问 ${p} 被拒绝`, r.status === expect, `status=${r.status}`);
  }

  const anonProbes = ['/api/registrations', '/api/notifications', '/api/results?action=my'];
  for (const p of anonProbes) {
    const r = await anon.get(p);
    ok(`未登录访问 ${p} 被拒绝(401)`, r.status === 401, `status=${r.status}`);
  }
}

/* 8. 分页边界 */
console.log('\n【8】分页边界');
{
  const p0 = await anon.get('/api/events?page=0&pageSize=0');
  ok('page=0 不崩溃', p0.status === 200, `status=${p0.status}`);

  const pHuge = await anon.get('/api/events?page=99999&pageSize=10');
  ok('超大页码返回空列表', pHuge.status === 200 && pHuge.json.data.rows.length === 0);

  const pSize = await anon.get('/api/events?pageSize=99999');
  ok('超大 pageSize 被限制', pSize.status === 200 && pSize.json.data.rows.length <= 50,
    `${pSize.json.data.rows.length} 条`);
}

console.log('\n============================================');
console.log(`合计 ${pass + fail} 项 · 通过 ${pass} · 异常 ${fail}`);
if (bad.length) { console.log('\n问题清单：'); bad.forEach((b) => console.log('  ❌ ' + b)); }
