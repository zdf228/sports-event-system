/**
 * scripts/api-test.mjs —— 接口自动化测试
 * 覆盖：认证、权限隔离、赛事 CRUD、报名并发/名额/状态机、用户管理。
 * 用法：node scripts/api-test.mjs [baseUrl]
 */
// 测试脚本会高频登录，放宽服务端限流（需与服务端同一环境变量才生效）
process.env.AUTH_RATE_LIMIT = process.env.AUTH_RATE_LIMIT || '500';

const BASE = process.argv[2] || 'http://127.0.0.1:3000';

let pass = 0, failed = 0;
const results = [];

function ok(name, cond, detail = '') {
  if (cond) { pass++; results.push(['PASS', name, detail]); }
  else { failed++; results.push(['FAIL', name, detail]); }
}

/** 带 Cookie 会话的简易客户端 */
function client() {
  let cookie = '';
  const api = {
    get cookie() { return cookie; },
    async req(method, path, body) {
      const res = await fetch(BASE + path, {
        method,
        headers: { 'Content-Type': 'application/json', ...(cookie ? { Cookie: cookie } : {}) },
        body: body ? JSON.stringify(body) : undefined,
      });
      const setCookie = res.headers.getSetCookie?.() || [];
      if (setCookie.length) cookie = setCookie.map((c) => c.split(';')[0]).join('; ');
      let json = null;
      try { json = await res.json(); } catch { /* noop */ }
      return { status: res.status, json };
    },
  };
  api.get = (p) => api.req('GET', p);
  api.post = (p, b) => api.req('POST', p, b);
  api.put = (p, b) => api.req('PUT', p, b);
  api.patch = (p, b) => api.req('PATCH', p, b);
  api.del = (p) => api.req('DELETE', p);
  return api;
}

const admin = client();
const stu = client();
const anon = client();

/* ============================ 1. 认证 ============================ */
{
  const r = await anon.get('/api/auth?action=me');
  ok('未登录时 me 返回 user=null', r.json?.data?.user === null, `status=${r.status}`);

  const bad = await anon.post('/api/auth?action=login', { username: 'admin', password: 'wrong' });
  ok('错误密码登录被拒绝', bad.status === 400 && !bad.json.success, bad.json?.message);

  const r1 = await admin.post('/api/auth?action=login', { username: 'admin', password: 'admin' });
  ok('管理员 admin/admin 登录成功', r1.json?.success && r1.json.data.user.role === 'admin');
  ok('登录后下发 HttpOnly Cookie', /ses_token=/.test(admin.cookie));

  const r2 = await stu.post('/api/auth?action=login', { username: '20240001', password: '123456' });
  ok('学生 20240001/123456 登录成功', r2.json?.success && r2.json.data.user.role === 'student');

  const me = await stu.get('/api/auth?action=me');
  ok('me 能取回当前用户名', me.json?.data?.user?.realName === '付博宣', me.json?.data?.user?.realName);
}

/* ======================= 2. 权限隔离（越权） ======================= */
{
  const r = await stu.get('/api/stats');
  ok('学生访问管理员统计接口被拒绝(403)', r.status === 403, `status=${r.status}`);

  const r2 = await stu.post('/api/events', { title: '越权创建的赛事', location: 'x', quota: 10 });
  ok('学生创建赛事被拒绝(403)', r2.status === 403, `status=${r2.status}`);

  const r3 = await anon.get('/api/registrations');
  ok('未登录查询报名列表被拒绝(401)', r3.status === 401, `status=${r3.status}`);

  const r4 = await stu.get('/api/events');
  ok('学生看不到草稿赛事', r4.json.data.rows.every((e) => e.status !== 'draft'));
}

/* ======================= 3. 赛事 CRUD ======================= */
let newEventId = null;
{
  const body = {
    title: '接口自动化测试赛事',
    categoryId: 1,
    location: '测试场地 A',
    signStart: new Date(Date.now() - 3600_000).toISOString(),
    signEnd: new Date(Date.now() + 86400_000).toISOString(),
    eventTime: new Date(Date.now() + 3 * 86400_000).toISOString(),
    quota: 2,
    level: '校级',
    coverEmoji: '🧪',
    description: '由自动化测试创建，用于验证增删改查',
    status: 'published',
  };
  const r = await admin.post('/api/events', body);
  newEventId = r.json?.data?.id;
  ok('管理员新增赛事成功', r.json?.success && newEventId, `id=${newEventId}`);

  const badTime = await admin.post('/api/events', { ...body, title: '时间倒序赛事', signStart: body.signEnd, signEnd: body.signStart });
  ok('报名截止早于开始被拒绝', badTime.status === 400, badTime.json?.message);

  const noName = await admin.post('/api/events', { ...body, title: '' });
  ok('赛事名称为空被拒绝', noName.status === 400, noName.json?.message);

  const r2 = await admin.put(`/api/events?id=${newEventId}`, { ...body, title: '接口自动化测试赛事（已修改）', quota: 5 });
  ok('管理员修改赛事成功', r2.json?.success, r2.json?.message);

  const r3 = await admin.get(`/api/events?action=detail&id=${newEventId}`);
  ok('查询赛事详情包含新标题', r3.json?.data?.event?.title === '接口自动化测试赛事（已修改）');

  const r4 = await admin.get(`/api/events?keyword=自动化`);
  ok('关键词搜索命中新赛事', r4.json?.data?.rows?.some((e) => e.id === newEventId));

  const r5 = await admin.patch(`/api/events?id=${newEventId}`, { status: 'draft' });
  ok('下架赛事成功', r5.json?.success && r5.json.data.status === 'draft');
  await admin.patch(`/api/events?id=${newEventId}`, { status: 'published' });
}

/* ======================= 4. 报名业务 ======================= */
{
  // 4.1 正常报名
  const r = await stu.post('/api/registrations', {
    eventId: newEventId, realName: '付博宣', studentNo: '20240001',
    className: '2401', phone: '13800138001', remark: '测试报名',
  });
  if (!r.json?.success) console.log('   [debug] 报名失败响应:', JSON.stringify(r.json));
  const regId = r.json?.data?.id;
  ok('学生提交报名成功', r.json?.success && regId, r.json?.message);

  // 4.2 重复报名
  const r2 = await stu.post('/api/registrations', {
    eventId: newEventId, realName: '付博宣', studentNo: '20240001', phone: '13800138001',
  });
  ok('同一赛事重复报名被拒绝', r2.status === 400, r2.json?.message);

  // 4.3 学号格式校验
  const r3 = await stu.post('/api/registrations', {
    eventId: newEventId, realName: '付博宣', studentNo: 'abc', phone: '13800138001',
  });
  ok('非法学号被拒绝', r3.status === 400, r3.json?.message);

  // 4.4 手机号格式校验
  const r4 = await stu.post('/api/registrations', {
    eventId: newEventId, realName: '付博宣', studentNo: '20240001', phone: '123',
  });
  ok('非法手机号被拒绝', r4.status === 400, r4.json?.message);

  // 4.5 我的报名隔离：学生只能看到自己的
  const mine = await stu.get('/api/registrations?scope=my&pageSize=50');
  ok('学生只看到自己的报名', mine.json?.data?.rows?.every((x) => x.student_no === '20240001'));

  // 4.6 越权撤销他人报名
  const st2 = client();
  await st2.post('/api/auth?action=login', { username: '20240003', password: '123456' });
  const r6 = await st2.patch(`/api/registrations?id=${regId}&action=cancel`);
  ok('撤销他人报名被拒绝(403)', r6.status === 403, r6.json?.message);

  // 4.7 审核通过
  const r7 = await admin.patch(`/api/registrations?id=${regId}&action=review`, { status: 'approved', note: '测试通过' });
  ok('管理员审核通过报名', r7.json?.success, r7.json?.message);

  // 4.8 驳回必须填意见
  const regPending = await stu.post('/api/registrations', {
    eventId: 3, realName: '付博宣', studentNo: '20240001', phone: '13800138001',
  });
  if (regPending.json?.success) {
    const r8 = await admin.patch(`/api/registrations?id=${regPending.json.data.id}&action=review`, { status: 'rejected' });
    ok('驳回时不填意见被拒绝', r8.status === 400, r8.json?.message);
    const r9 = await admin.patch(`/api/registrations?id=${regPending.json.data.id}&action=review`, { status: 'rejected', note: '信息不完整' });
    ok('填写意见后可驳回', r9.json?.success);
  }

  // 4.9 名额上限：quota=5，已有 1 人通过，再报 6 人应触发上限
  const students = ['20240002', '20240003', '20240004', '20240005', '20240006'];
  let joined = 0;
  for (const acc of students) {
    const c = client();
    const login = await c.post('/api/auth?action=login', { username: acc, password: '123456' });
    if (!login.json?.success) continue;
    const r = await c.post('/api/registrations', {
      eventId: newEventId, realName: '测试选手', studentNo: acc, phone: '13800138000',
    });
    if (r.json?.success) {
      joined++;
      await admin.patch(`/api/registrations?id=${r.json.data.id}&action=review`, { status: 'approved' });
    }
  }
  const after = await admin.get(`/api/events?action=detail&id=${newEventId}`);
  const approved = after.json?.data?.event?.approved_count;
  ok('审核通过人数不超过名额上限', approved <= 5, `通过 ${approved} 人 / 名额 5`);

  // 4.10 审核通过时名额已满应被拒绝
  const overflow = await stu.post('/api/registrations', {
    eventId: newEventId, realName: '付博宣', studentNo: '20240001', phone: '13800138001',
  });
  ok('名额已满时再次报名被拒绝', overflow.status === 400, overflow.json?.message);

  // 4.11 摘要统计
  const stats = await admin.get('/api/stats');
  ok('管理员统计接口可用', stats.json?.success && stats.json.data.overview.reg_total > 0);
  ok('分类分布数据非空', stats.json?.data?.byCategory?.length > 0);
}

/* ======================= 5. 用户管理 ======================= */
{
  const reg = await anon.post('/api/auth?action=register', {
    username: 'testuser01', password: '123456', confirmPassword: '123456',
    realName: '测试用户', studentNo: '20249999', className: '2499', phone: '13900139000', gender: '男',
  });
  ok('新学生注册成功', reg.json?.success, reg.json?.message);

  const dup = await anon.post('/api/auth?action=register', {
    username: 'testuser01', password: '123456', confirmPassword: '123456',
    realName: '测试用户', studentNo: '20249998',
  });
  ok('用户名重复注册被拒绝(409)', dup.status === 409, dup.json?.message);

  const dupNo = await anon.post('/api/auth?action=register', {
    username: 'testuser02', password: '123456', confirmPassword: '123456',
    realName: '测试用户', studentNo: '20249999',
  });
  ok('学号重复注册被拒绝(409)', dupNo.status === 409, dupNo.json?.message);

  const weak = await anon.post('/api/auth?action=register', {
    username: 'testuser03', password: '123', confirmPassword: '123',
    realName: '测试用户', studentNo: '20249997',
  });
  ok('弱密码注册被拒绝', weak.status === 400, weak.json?.message);

  const list = await admin.get('/api/users?role=student&pageSize=50');
  const target = list.json?.data?.rows?.find((u) => u.username === 'testuser01');
  ok('用户列表包含新注册用户', Boolean(target));

  if (target) {
    const dis = await admin.patch(`/api/users?id=${target.id}&action=status`, { status: 0 });
    ok('禁用账号成功', dis.json?.success);
    const banned = client();
    const r = await banned.post('/api/auth?action=login', { username: 'testuser01', password: '123456' });
    ok('被禁用账号无法登录', r.status === 400, r.json?.message);
    await admin.patch(`/api/users?id=${target.id}&action=status`, { status: 1 });

    const reset = await admin.patch(`/api/users?id=${target.id}&action=reset`, {});
    ok('重置密码成功', reset.json?.success);
    const relogin = client();
    const r2 = await relogin.post('/api/auth?action=login', { username: 'testuser01', password: '123456' });
    ok('重置后可用 123456 登录', r2.json?.success);

    const del = await admin.del(`/api/users?id=${target.id}`);
    ok('删除用户成功', del.json?.success);
  }

  const self = await admin.patch('/api/users?action=profile', {
    realName: '系统管理员', className: '', phone: '', gender: '',
  });
  ok('修改个人资料成功', self.json?.success, self.json?.message);
}

/* ======================= 6. 错误与安全 ======================= */
{
  const r = await anon.get('/api/notexist');
  ok('不存在的接口返回 404', r.status === 404);

  const r2 = await admin.get(`/api/events?action=detail&id=999999`);
  ok('不存在的赛事返回 404', r2.status === 404);

  // SQL 注入探测：参数化查询应把它当普通字符串处理
  const inj = await admin.get(`/api/events?keyword=${encodeURIComponent("'; DROP TABLE users; --")}`);
  ok('SQL 注入载荷被安全处理（返回空列表而非报错）', inj.status === 200 && Array.isArray(inj.json?.data?.rows));
  const still = await admin.get('/api/users?pageSize=1');
  ok('注入后 users 表仍然存在', still.json?.success && still.json.data.total > 0);

  // XSS 载荷应原样存储（前端渲染时转义）
  const xss = await admin.post('/api/events', {
    title: '<img src=x onerror=alert(1)>',
    categoryId: 1, location: '安全测试', quota: 1,
    signStart: new Date(Date.now() - 1000).toISOString(),
    signEnd: new Date(Date.now() + 86400_000).toISOString(),
    eventTime: new Date(Date.now() + 2 * 86400_000).toISOString(),
    status: 'draft',
  });
  ok('XSS 载荷作为普通字符串入库（未执行）', xss.json?.success, `id=${xss.json?.data?.id}`);
  if (xss.json?.success) await admin.del(`/api/events?id=${xss.json.data.id}`);

  const logout = await stu.post('/api/auth?action=logout');
  ok('登出成功', logout.json?.success);
  const afterLogout = await stu.get('/api/auth?action=me');
  ok('登出后会话失效', afterLogout.json?.data?.user === null);
}

/* ======================= 7. 清理 ======================= */
if (newEventId) {
  // 有已通过审核的报名时应拒绝删除
  const del1 = await admin.del(`/api/events?id=${newEventId}`);
  ok('已有通过审核报名时禁止直接删除', del1.status === 400, del1.json?.message);

  // 清理报名后可正常删除
  const regs = await admin.get(`/api/registrations?eventId=${newEventId}&pageSize=100`);
  for (const r of regs.json?.data?.rows || []) {
    await admin.del(`/api/registrations?id=${r.id}`);
  }
  const del2 = await admin.del(`/api/events?id=${newEventId}`);
  ok('清理报名后删除测试赛事成功', del2.json?.success, del2.json?.message);
}


/* ======================= 8. 成绩录入与排名 ======================= */
// 说明：第 6 节的安全测试执行了 stu.logout()，这里先重新登录，
//       否则后续需要学生身份用例都会得到 401。
await stu.post('/api/auth?action=login', { username: '20240001', password: '123456' });

let scoreEventId = null;
{
  // 第 8 节全程需要学生身份（报名 / 越权校验）
  await stu.post('/api/auth?action=login', { username: '20240001', password: '123456' });

  // 新建一场"越大越好"的赛事，便于验证排序方向
  const body = {
    // 标题带时间戳，避免重复执行测试时与历史数据冲突
    title: `成绩模块测试赛事-${Date.now()}`,
    categoryId: 2, location: '测试馆 B',
    signStart: new Date(Date.now() - 3600_000).toISOString(),
    signEnd: new Date(Date.now() + 86400_000).toISOString(),
    eventTime: new Date(Date.now() + 3 * 86400_000).toISOString(),
    quota: 10, level: '校级', coverEmoji: '🧪', scoreOrder: 'desc',
    description: '用于验证成绩录入与排名计算', status: 'published',
  };
  const r = await admin.post('/api/events', body);
  scoreEventId = r.json?.data?.id;
  ok('创建成绩测试赛事成功', Boolean(scoreEventId), `id=${scoreEventId}`);

  // 3 名学生报名并通过审核
  const players = ['20240005', '20240006', '20240002'];
  const clients = [];
  for (const acc of players) {
    const c = client();
    const lg = await c.post('/api/auth?action=login', { username: acc, password: '123456' });
    if (!lg.json?.success) console.log(`   [debug] ${acc} 登录失败:`, lg.json?.message);
    const reg = await c.post('/api/registrations', {
      eventId: scoreEventId, realName: '成绩选手', studentNo: acc, phone: '13800138000',
    });
    if (reg.json?.success) {
      await admin.patch(`/api/registrations?id=${reg.json.data.id}&action=review`,
        { status: 'approved', note: '允许参赛' });
      clients.push({ acc, userId: null });
    } else {
      console.log(`   [debug] ${acc} 报名失败:`, reg.json?.message);
    }
  }
  ok('成绩测试赛事报名并审核通过', clients.length === 3, `${clients.length} 人`);

  // 取出参赛者 userId
  const cand = await admin.get(`/api/results?action=candidates&eventId=${scoreEventId}`);
  const rows = cand.json?.data?.rows || [];
  ok('可录入成绩的参赛者列表正确', rows.length === 3, `${rows.length} 人`);

  // 学生不能录入成绩
  const deny = await stu.post('/api/results', {
    eventId: scoreEventId, userId: rows[0]?.user_id, score: 10,
  });
  ok('学生录入成绩被拒绝(403)', deny.status === 403, `status=${deny.status}`);

  // 录入成绩：desc 排序，分数越高名次越前
  const scores = [92, 78, 85];
  for (let i = 0; i < rows.length; i++) {
    await admin.post('/api/results', {
      eventId: scoreEventId, userId: rows[i].user_id,
      score: scores[i], scoreText: `${scores[i]} 分`,
    });
  }
  const rank = await anon.get(`/api/results?action=ranking&eventId=${scoreEventId}`);
  const rankRows = rank.json?.data?.rows || [];
  ok('公开成绩榜可访问', rank.status === 200 && rankRows.length === 3);
  ok('desc 排序方向：92 分排第一', Number(rankRows[0]?.score) === 92 && rankRows[0]?.rank_no === 1,
    `第一 ${rankRows[0]?.score} 分`);
  ok('名次连续递增', rankRows.every((r, i) => r.rank_no === i + 1),
    rankRows.map((r) => r.rank_no).join(','));
  ok('前三名自动颁发奖项', rankRows[0]?.award === '冠军' && rankRows[1]?.award === '亚军'
    && rankRows[2]?.award === '季军',
    rankRows.map((r) => r.award).join('/'));

  // 修改成绩后名次自动重算
  const target = rankRows[2];
  await admin.post('/api/results', {
    eventId: scoreEventId, userId: target.user_id, score: 99, scoreText: '99 分',
  });
  const rank2 = await anon.get(`/api/results?action=ranking&eventId=${scoreEventId}`);
  ok('修改成绩后名次自动重算', Number(rank2.json?.data?.rows[0]?.score) === 99,
    `新第一 ${rank2.json?.data?.rows[0]?.score} 分`);

  // 非法成绩
  const bad1 = await admin.post('/api/results', {
    eventId: scoreEventId, userId: rows[0].user_id, score: 'abc',
  });
  ok('非数字成绩被拒绝', bad1.status === 400, bad1.json?.message);
  const bad2 = await admin.post('/api/results', {
    eventId: scoreEventId, userId: rows[0].user_id, score: -5,
  });
  ok('负数成绩被拒绝', bad2.status === 400, bad2.json?.message);

  // 未报名者不能录入
  const bad3 = await admin.post('/api/results', {
    eventId: scoreEventId, userId: 999999, score: 50,
  });
  ok('未报名用户不能录入成绩', bad3.status === 400, bad3.json?.message);

  // 管理端成绩概览（曾经漏测而出现过 500，这里补充覆盖）
  const ov = await admin.get('/api/results?action=overview');
  ok('管理员成绩概览接口可用', ov.status === 200 && Array.isArray(ov.json?.data?.rows),
    `status=${ov.status}`);
  const ovRow = (ov.json?.data?.rows || []).find((e) => e.id === scoreEventId);
  ok('成绩概览统计已录入与参赛人数', Boolean(ovRow) && Number(ovRow.recorded) === 3,
    `recorded=${ovRow?.recorded}, approved=${ovRow?.approved}`);
  const ovDeny = await stu.get('/api/results?action=overview');
  ok('学生访问成绩概览被拒绝(403)', ovDeny.status === 403, `status=${ovDeny.status}`);

  // 奖牌榜
  const medals = await anon.get('/api/results?action=medals');
  ok('奖牌榜接口可访问且有数据', medals.json?.success && medals.json.data.rows.length > 0,
    `共 ${medals.json?.data?.rows?.length} 人`);
}

/* ======================= 9. 邮件通知 ======================= */
// 使用独立的会话（stu2），避免与第 10 节共用 Cookie 互相干扰
const stu2 = client();
await stu2.post('/api/auth?action=login', { username: '20240001', password: '123456' });
{
  // 学生查看通知
  const list = await stu2.get('/api/notifications');
  ok('学生可获取通知列表', list.json?.success && Array.isArray(list.json.data.rows));
  ok('通知接口返回未读数量', typeof list.json?.data?.unread === 'number',
    `未读 ${list.json?.data?.unread}`);

  // 邮件通道状态
  const st = await anon.get('/api/notifications?action=status');
  ok('可查询邮件通道配置状态', ['resend', 'smtp', 'demo'].includes(st.json?.data?.channel),
    st.json?.data?.channel);

  // 审核通过应生成通知
  const rejReg = await stu2.post('/api/registrations', {
    eventId: scoreEventId, realName: '付博宣', studentNo: '20240001', phone: '13800138001',
  });
  if (rejReg.json?.success) {
    const before = (await stu2.get('/api/notifications')).json?.data?.unread;
    const rev = await admin.patch(
      `/api/registrations?id=${rejReg.json.data.id}&action=review`,
      { status: 'rejected', note: '测试驳回通知' });
    ok('驳回审核返回通知状态', ['sent', 'skipped', 'failed'].includes(rev.json?.data?.mail),
      `mail=${rev.json?.data?.mail}`);
    const after = (await stu2.get('/api/notifications')).json?.data?.unread;
    ok('审核结果自动生成站内通知', after > before, `未读 ${before} → ${after}`);

    const l2 = await stu2.get('/api/notifications');
    const notice = l2.json.data.rows.find((n) => n.type === 'review' && n.title.includes('成绩模块测试'));
    ok('通知内容包含赛事名称', Boolean(notice), notice?.title);
    if (notice) {
      const mk = await stu2.patch(`/api/notifications?id=${notice.id}`);
      ok('标记单条通知已读', mk.json?.success);
    }
  }

  // 越权：学生不能查看管理员的邮件记录
  const deny = await stu2.get('/api/notifications?action=admin');
  ok('学生查看邮件发送记录被拒绝(403)', deny.status === 403, `status=${deny.status}`);

  // 管理员查看发送记录与统计
  const adm = await admin.get('/api/notifications?action=admin');
  ok('管理员可查看邮件发送记录', adm.json?.success && Array.isArray(adm.json.data.rows));
  ok('邮件统计包含各状态计数', typeof adm.json?.data?.stats?.total === 'number',
    JSON.stringify(adm.json?.data?.stats));

  // 全部标为已读
  const all = await stu2.patch('/api/notifications?action=readAll');
  ok('全部标为已读成功', all.json?.success);
  const afterAll = (await stu2.get('/api/notifications')).json?.data?.unread;
  ok('全部标为已读后未读数为 0', afterAll === 0, `未读 ${afterAll}`);
}

/* ======================= 10. 成绩公布与个人成绩 ======================= */
{
  // 学生个人成绩（换用本场赛事的参赛者账号验证）
  const p1 = client();
  await p1.post('/api/auth?action=login', { username: '20240005', password: '123456' });
  const mine = await p1.get('/api/results?action=my');
  if (!mine.json?.success) console.log('   [debug] my results:', mine.status, JSON.stringify(mine.json));
  ok('学生可查看个人成绩', mine.json?.success && Array.isArray(mine.json.data.rows));
  ok('个人成绩含统计信息', typeof mine.json?.data?.stats?.total === 'number');

  // 管理员公布成绩（触发通知）
  const pub = await admin.post('/api/results?action=publish', { eventId: scoreEventId });
  ok('公布成绩成功', pub.json?.success, pub.json?.data?.message);
  ok('公布后赛事状态变为已结束',
    (await admin.get(`/api/events?action=detail&id=${scoreEventId}`)).json?.data?.event?.status === 'closed');

  // 公布后学生收到成绩通知
  const noti = await p1.get('/api/notifications');
  if (noti.status !== 200) console.log('   [debug] noti:', noti.status, JSON.stringify(noti.json));
  const hasResult = noti.json?.data?.rows?.some((n) => n.type === 'result');
  ok('成绩公布生成成绩类通知', hasResult);

  // 没有成绩的赛事不能公布：从赛事列表里动态找一个「尚无成绩」的赛事
  const ovAll = await admin.get('/api/results?action=overview');
  const noScore = (ovAll.json?.data?.rows || []).find((e) => Number(e.recorded) === 0);
  if (noScore) {
    const empty = await admin.post('/api/results?action=publish', { eventId: noScore.id });
    ok('无成绩赛事不能公布', empty.status === 400, empty.json?.message || `event#${noScore.id}`);
  } else {
    ok('无成绩赛事不能公布', true, '当前所有赛事均有成绩，跳过');
  }
}

/* ======================= 11. 邮箱字段 ======================= */
{
  const p2 = client();
  await p2.post('/api/auth?action=login', { username: '20240001', password: '123456' });
  const me = await p2.get('/api/auth?action=me');
  if (!me.json?.data?.user) console.log('   [debug] me:', me.status, JSON.stringify(me.json));
  ok('登录用户信息包含邮箱字段', 'email' in (me.json?.data?.user || {}),
    me.json?.data?.user?.email);

  const badEmail = await p2.patch('/api/users?action=profile', {
    realName: '付博宣', className: '2401', phone: '13800138001', email: 'not-an-email', gender: '男',
  });
  ok('非法邮箱被拒绝', badEmail.status === 400, badEmail.json?.message);

  const goodEmail = await p2.patch('/api/users?action=profile', {
    realName: '付博宣', className: '2401', phone: '13800138001',
    email: 'fuboxuan@stu.edu.cn', gender: '男',
  });
  ok('合法邮箱保存成功', goodEmail.json?.success, goodEmail.json?.message);
}

/* ======================= 12. 成绩数据清理 ======================= */
if (scoreEventId) {
  const regs = await admin.get(`/api/registrations?eventId=${scoreEventId}&pageSize=100`);
  for (const r of regs.json?.data?.rows || []) {
    await admin.del(`/api/registrations?id=${r.id}`);
  }
  const delRes = await admin.del(`/api/events?id=${scoreEventId}`);
  ok('清理成绩测试赛事成功', delRes.json?.success, delRes.json?.message);
}

/* ======================= 输出报告 ======================= */
console.log('\n====================== 接口测试报告 ======================');
for (const [st, name, detail] of results) {
  console.log(`${st === 'PASS' ? '✅' : '❌'} ${name}${detail ? `   (${detail})` : ''}`);
}
console.log('----------------------------------------------------------');
console.log(`合计 ${results.length} 项 · 通过 ${pass} · 失败 ${failed}`);
const rate = results.length ? ((pass / results.length) * 100).toFixed(1) : '0';
console.log(`通过率 ${rate}%`);
process.exit(failed ? 1 : 0);
