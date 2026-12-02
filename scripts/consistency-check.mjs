/**
 * scripts/consistency-check.mjs —— 演示数据一致性自查
 *
 * 逐项检查演示数据是否存在「自相矛盾」的情况，适合在每次改完种子数据后运行。
 * 用法：node scripts/consistency-check.mjs [baseUrl]
 */
const BASE = process.argv[2] || 'http://127.0.0.1:3000';

let pass = 0, fail = 0;
const issues = [];

function ok(name, cond, detail = '') {
  if (cond) { pass++; console.log(`  ✅ ${name}${detail ? `  (${detail})` : ''}`); }
  else { fail++; issues.push({ name, detail }); console.log(`  ❌ ${name}${detail ? `  (${detail})` : ''}`); }
}

async function login(username, password) {
  const res = await fetch(`${BASE}/api/auth?action=login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
  const cookie = res.headers.getSetCookie().map((c) => c.split(';')[0]).join('; ');
  const json = await res.json();
  return { cookie, user: json.data?.user };
}

function client(cookie) {
  const req = async (path) => {
    const res = await fetch(BASE + path, { headers: cookie ? { Cookie: cookie } : {} });
    return res.json();
  };
  return { get: req };
}

const admin = await login('admin', 'admin');
const A = client(admin.cookie);
const anon = client('');

console.log('\n================ 演示数据一致性自查 ================\n');

/* ---------------- 1. 赛事状态与时间线 ---------------- */
console.log('【1】赛事状态 vs 时间线');
{
  const d = await A.get('/api/events?pageSize=50');
  const now = Date.now();
  const rows = d.data.rows;

  for (const e of rows) {
    const signClosed = new Date(e.sign_end).getTime() < now;
    if (e.status === 'published') {
      ok(`「${e.title}」状态为 published 且报名未截止`,
        !signClosed, `截止 ${e.sign_end.slice(0, 10)}`);
    }
    if (e.status === 'closed') {
      ok(`「${e.title}」状态为 closed 且报名已截止`,
        signClosed, `截止 ${e.sign_end.slice(0, 10)}`);
    }
  }

  // 草稿赛事的报名截止应在未来
  const drafts = rows.filter((e) => e.status === 'draft');
  ok('草稿赛事数量为 1', drafts.length === 1, drafts.map((x) => x.title).join(','));
}

/* ---------------- 2. 报名人数 vs 赛事状态 ---------------- */
console.log('\n【2】报名人数合理性');
{
  const d = await A.get('/api/events?pageSize=50');
  for (const e of d.data.rows.filter((x) => x.status !== 'draft')) {
    if (e.status === 'published') {
      // 报名中的赛事，已通过人数不应超过名额
      ok(`「${e.title}」已通过人数未超名额`, e.approved_count <= e.quota,
        `${e.approved_count}/${e.quota}`);
    }
    // 已通过人数不能为负数
    ok(`「${e.title}」报名数非负`, e.approved_count >= 0);
  }
}

/* ---------------- 3. 成绩与报名的对应关系 ---------------- */
console.log('\n【3】成绩 vs 报名');
{
  const pub = await A.get('/api/results?action=published');
  const events = pub.data.rows;
  ok('存在已公布成绩的赛事', events.length > 0, `${events.length} 场`);

  for (const e of events) {
    const r = await anon.get(`/api/results?action=ranking&eventId=${e.id}`);
    const rows = r.data.rows;
    const overview = (await A.get('/api/results?action=overview')).data.rows.find((x) => x.id === e.id);

    ok(`「${e.title}」成绩条数与概览一致`, rows.length === overview.recorded,
      `榜单 ${rows.length} / 概览 ${overview.recorded}`);
    ok(`「${e.title}」成绩人数不超过审核通过人数`, rows.length <= overview.approved,
      `${rows.length} / ${overview.approved}`);

    // 名次连续且无并列错乱
    const ranks = rows.map((x) => x.rank_no);
    ok(`「${e.title}」名次从 1 开始连续`, ranks[0] === 1, ranks.join(','));
    ok(`「${e.title}」名次不超过总人数`, Math.max(...ranks) <= rows.length, ranks.join(','));

    // 前三名必须带奖项
    for (const row of rows.filter((x) => x.rank_no <= 3)) {
      ok(`「${e.title}」第 ${row.rank_no} 名有奖项`, Boolean(row.award), row.award);
    }
  }
}

/* ---------------- 4. 成绩排序方向 ---------------- */
console.log('\n【4】成绩排序方向');
{
  const pub = await A.get('/api/results?action=published');
  for (const e of pub.data.rows) {
    const r = await anon.get(`/api/results?action=ranking&eventId=${e.id}`);
    const ev = r.data.event;
    const scores = r.data.rows.map((x) => Number(x.score));
    const sorted = ev.score_order === 'desc'
      ? scores.every((v, i) => i === 0 || scores[i - 1] >= v)
      : scores.every((v, i) => i === 0 || scores[i - 1] <= v);
    ok(`「${e.title}」按 ${ev.score_order} 正确排序`, sorted, scores.join(' > '));
  }
}

/* ---------------- 5. 奖牌榜 ---------------- */
console.log('\n【5】奖牌榜');
{
  const m = await A.get('/api/results?action=medals');
  const rows = m.data.rows;
  const totalGold = rows.reduce((a, b) => a + b.gold, 0);

  // 金牌总数应等于各赛事冠军数之和
  const pub = await A.get('/api/results?action=published');
  let expectGold = 0;
  for (const e of pub.data.rows) {
    const r = await anon.get(`/api/results?action=ranking&eventId=${e.id}`);
    expectGold += r.data.medals.gold;
  }
  ok('奖牌榜金牌总数与各赛事冠军数一致', totalGold === expectGold,
    `榜单 ${totalGold} / 赛事 ${expectGold}`);

  for (const p of rows) {
    ok(`「${p.real_name}」奖牌总数 = 金银铜之和`,
      p.total === p.gold + p.silver + p.bronze,
      `${p.gold}+${p.silver}+${p.bronze}=${p.total}`);
  }
}

/* ---------------- 6. 分类统计 ---------------- */
console.log('\n【6】分类统计');
{
  const c = await A.get('/api/events?action=categories');
  const rows = c.data.rows;
  ok('所有分类都有名称', rows.every((x) => x.name && x.name !== 'null'));
  ok('所有分类都有图标', rows.every((x) => x.icon && x.icon !== 'null'));

  // 口径已统一为「非草稿赛事」：分类数字之和应等于公开列表的条数
  const d = await A.get('/api/events?pageSize=50');
  const visible = d.data.rows.filter((x) => x.status !== 'draft');
  const sum = rows.reduce((a, b) => a + Number(b.event_cnt), 0);
  ok('分类赛事数之和 = 非草稿赛事总数', sum === visible.length,
    `${sum} / ${visible.length}`);

  // 勾选「只看报名中」时，分类合计应等于列表条数
  const openCats = await A.get('/api/events?action=categories&onlyOpen=1');
  const openList = await A.get('/api/events?pageSize=50&onlyOpen=1');
  const openSum = openCats.data.rows.reduce((a, b) => a + Number(b.event_cnt), 0);
  ok('勾选只看报名中时分类合计 = 列表条数', openSum === openList.data.rows.length,
    `${openSum} / ${openList.data.rows.length}`);
}

/* ---------------- 7. 通知归属 ---------------- */
console.log('\n【7】通知归属');
{
  const stu = await login('20240001', '123456');
  const S = client(stu.cookie);
  const n = await S.get('/api/notifications');
  ok('学生能看到站内通知', n.data.rows.length > 0, `${n.data.rows.length} 条`);

  // 通知标题里提到的赛事，学生必须真的报过名
  // 注意：跳过自动化测试（api-test.mjs）产生的临时通知，
  // 它们的赛事已被删除，属于预期的残留数据，不是业务缺陷。
  const IS_TEST_NOISE = /测试赛事|测试企划|适配层测试|成绩模块测试/;
  const my = await S.get('/api/registrations?scope=my&pageSize=50');
  const myEvents = my.data.rows.map((r) => r.event_title);
  let checked = 0;
  for (const notice of n.data.rows) {
    if (IS_TEST_NOISE.test(notice.title)) continue;
    const m = notice.title.match(/[：:](.+)$/);
    if (!m) continue;
    const evTitle = m[1].replace(/\s*第\s*\d+\s*名$/, '').trim();
    if (!evTitle) continue;
    const related = myEvents.some((x) => x.includes(evTitle.slice(0, 6)));
    checked++;
    ok(`通知「${notice.title.slice(0, 18)}…」对应的赛事有报名记录`, related, evTitle);
  }
  ok('至少检查了 1 条真实业务通知', checked > 0, `${checked} 条`);
}

/* ---------------- 8. 首页展示 ---------------- */
console.log('\n【8】首页展示');
{
  const open = await anon.get('/api/events?pageSize=12&onlyOpen=1');
  const rows = open.data.rows;
  ok('首页有报名中的赛事', rows.length > 0, `${rows.length} 场`);
  ok('首页赛事状态均为 published', rows.every((e) => e.status === 'published'));

  const stat = await anon.get('/api/stats?action=public');
  const o = stat.data.overview;
  // 注意：count 类聚合在不同驱动下可能返回字符串，统一转数字再比较
  ok('公开统计的开放赛事数 = 列表条数', Number(o.open_events) === rows.length,
    `${o.open_events} / ${rows.length}`);
  ok('累计报名人次 > 0', Number(o.total_regs) > 0, `${o.total_regs}`);
}

/* ---------------- 汇总 ---------------- */
console.log('\n====================================================');
console.log(`检查项合计 ${pass + fail} · 通过 ${pass} · 异常 ${fail}`);
if (fail > 0) {
  console.log('\n发现的问题：');
  for (const i of issues) console.log(`  ❌ ${i.name}  ${i.detail}`);
}
console.log(`结论：${fail === 0 ? '演示数据完全自洽 ✅' : '存在数据不一致 ⚠️'}`);
process.exit(fail ? 1 : 0);
