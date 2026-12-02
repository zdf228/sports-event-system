/**
 * api/events.js —— 赛事控制器（对赛事主数据的 增 / 删 / 改 / 查）
 *
 *   GET    /api/events                公开：赛事列表（关键词、分类、分页）
 *   GET    /api/events?id=3           公开：赛事详情（附当前用户是否已报名）
 *   POST   /api/events                管理员：新增赛事
 *   PUT    /api/events?id=3           管理员：修改赛事
 *   DELETE /api/events?id=3           管理员：删除赛事（级联删除报名）
 *   PATCH  /api/events?id=3           管理员：发布 / 下架
 */
import { getQuery, readJson, withHandler, bad, notFound, ok } from '../lib/http.js';
import { requireAdmin, getCurrentUser } from '../lib/auth.js';
import { EventModel, CategoryModel, RegistrationModel, LogModel } from '../lib/models.js';
import { queryOne } from '../lib/db.js';
import * as V from '../lib/validate.js';

/** 把前端表单整理为模型需要的字段，并做全量服务端校验 */
function parseEventBody(body, isCreate) {
  const status = V.oneOf(body.status, '状态', ['draft', 'published', 'closed'], 'published');
  const d = {
    title: V.str(body.title, '赛事名称', { min: 2, max: 100, required: true }),
    categoryId: V.int(body.categoryId, '赛事分类', { min: 1 }),
    location: V.str(body.location, '比赛地点', { min: 2, max: 100, required: true }),
    eventTime: V.datetime(body.eventTime, '比赛时间'),
    signStart: V.datetime(body.signStart, '报名开始时间'),
    signEnd: V.datetime(body.signEnd, '报名截止时间'),
    quota: V.int(body.quota, '名额上限', { min: 1, max: 10000, required: true }),
    perUserLimit: V.int(body.perUserLimit ?? 1, '每人限报', { min: 1, max: 5 }) ?? 1,
    fee: V.num(body.fee, '报名费', { min: 0, max: 9999 }),
    scoreOrder: V.oneOf(body.scoreOrder, '成绩排序方向', ['asc', 'desc'], 'asc'),
    description: V.str(body.description, '赛事介绍', { max: 2000 }),
    coverEmoji: V.str(body.coverEmoji, '图标', { max: 8 }) || '🏅',
    level: V.oneOf(body.level, '级别', ['校级', '院级', '市级'], '校级'),
    status,
  };
  const isBad = (a, b, msg) => {
    if (new Date(a) >= new Date(b)) throw bad(msg);
  };
  isBad(d.signStart, d.signEnd, '报名截止时间必须晚于报名开始时间');
  isBad(d.signEnd, d.eventTime, '比赛时间必须晚于报名截止时间');
  return d;
}

async function list(req) {
  const q = getQuery(req);
  const page = Math.max(1, Number(q.page || 1));
  const pageSize = Math.min(50, Math.max(1, Number(q.pageSize || 12)));
  const onlyOpen = q.onlyOpen === '1';
  const me = await getCurrentUser(req);
  const isAdmin = me?.role === 'admin';

  const result = await EventModel.list({
    keyword: (q.keyword || '').trim(),
    categoryId: q.categoryId ? Number(q.categoryId) : null,
    status: q.status || null,
    onlyOpen,
    page,
    pageSize,
    // 非管理员在 SQL 层就排除草稿，避免「分页后再过滤」导致
    // total / pages 与实际条数不一致（曾出现列表 9 条但分类合计 6 条）
    excludeDraft: !isAdmin,
  });
  return { ...result, rows: result.rows };
}

async function detail(req) {
  const id = Number(getQuery(req).id);
  if (!id) throw bad('缺少赛事 id');
  const event = await EventModel.findById(id);
  if (!event) throw notFound('赛事不存在');
  const me = await getCurrentUser(req);
  let myReg = null;
  if (me) {
    myReg = await queryOne(
      `SELECT id, status, review_note, created_at FROM registrations
       WHERE event_id=$1 AND user_id=$2`, [id, me.id]);
  }
  const recent = await query1(
    `SELECT real_name, class_name, created_at FROM registrations
     WHERE event_id=$1 AND status='approved' ORDER BY created_at DESC LIMIT 8`, [id]);
  return { event, myRegistration: myReg, recentApproved: recent };
}

// 小工具：Neon 驱动已经把 rows 包了一层，这里统一取值
async function query1(text, params) {
  const { query } = await import('../lib/db.js');
  return await query(text, params);
}

async function create(req) {
  const admin = await requireAdmin(req);
  const body = await readJson(req);
  const d = parseEventBody(body, true);
  const row = await EventModel.create({ ...d, createdBy: admin.id });
  await LogModel.add({
    userId: admin.id, username: admin.username, action: 'EVENT_CREATE',
    target: `event#${row.id}`, detail: d.title,
  });
  return { id: row.id, message: '赛事创建成功' };
}

async function update(req) {
  const admin = await requireAdmin(req);
  const id = Number(getQuery(req).id);
  if (!id) throw bad('缺少赛事 id');
  const old = await EventModel.findById(id);
  if (!old) throw notFound('赛事不存在');
  const d = parseEventBody(await readJson(req), false);
  if (d.quota < old.approved_count) {
    throw bad(`名额上限不能小于已通过审核的人数（${old.approved_count}）`);
  }
  await EventModel.update(id, d);
  await LogModel.add({
    userId: admin.id, username: admin.username, action: 'EVENT_UPDATE',
    target: `event#${id}`, detail: `${old.title} → ${d.title}`,
  });
  return { id, message: '赛事修改成功' };
}

async function remove(req) {
  const admin = await requireAdmin(req);
  const id = Number(getQuery(req).id);
  const ev = await EventModel.findById(id);
  if (!ev) throw notFound('赛事不存在');
  if (ev.approved_count > 0) {
    throw bad(`该赛事已有 ${ev.approved_count} 人审核通过，不能直接删除，请先下架`);
  }
  await EventModel.remove(id);
  await LogModel.add({
    userId: admin.id, username: admin.username, action: 'EVENT_DELETE',
    target: `event#${id}`, detail: ev.title,
  });
  return { id, message: '赛事已删除' };
}

async function patch(req) {
  const admin = await requireAdmin(req);
  const id = Number(getQuery(req).id);
  const ev = await EventModel.findById(id);
  if (!ev) throw notFound('赛事不存在');
  const nextStatus = V.oneOf((await readJson(req)).status, '状态', ['draft', 'published', 'closed']);
  if (!nextStatus) throw bad('缺少 status 参数');
  await EventModel.setStatus(id, nextStatus);
  await LogModel.add({
    userId: admin.id, username: admin.username, action: 'EVENT_STATUS',
    target: `event#${id}`, detail: `${ev.status} → ${nextStatus}`,
  });
  return { id, status: nextStatus, message: nextStatus === 'published' ? '赛事已发布' : nextStatus === 'closed' ? '赛事已下架' : '已转为草稿' };
}

/**
 * 分类列表。
 * event_cnt 始终是「当前筛选条件下该分类的赛事数」，
 * 与 EventModel.list 使用完全相同的筛选口径（排除草稿、可选只看报名中、可选关键词），
 * 因此「各分类数字之和」一定等于「下方列表的条数」。
 */
async function categories(req) {
  const q = getQuery(req);
  const keyword = (q.keyword || '').trim();
  const onlyOpen = q.onlyOpen === '1';

  const cats = await CategoryModel.list();
  const { map, total } = await CategoryModel.countByFilter({ keyword, onlyOpen });

  return {
    rows: cats.map((c) => ({ ...c, event_cnt: map[c.id] ?? 0 })),
    total,
    filtered: true,
    keyword,
    onlyOpen,
  };
}

export default withHandler(async (req, res) => {
  const action = getQuery(req).action;
  switch (action) {
    case 'categories': return await categories(req);
    case 'detail': return await detail(req);
    default:
      if (req.method === 'GET') return await list(req);
      if (req.method === 'POST') return await create(req);
      if (req.method === 'PUT') return await update(req);
      if (req.method === 'PATCH') return await patch(req);
      if (req.method === 'DELETE') return await remove(req);
      throw bad('不支持的操作');
  }
}, ['GET', 'POST', 'PUT', 'PATCH', 'DELETE']);
