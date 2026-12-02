/**
 * api/results.js —— 成绩录入与排名控制器
 *
 *   GET    /api/results?action=ranking&eventId=1   公开：某场赛事成绩榜
 *   GET    /api/results?action=medals              公开：奖牌榜
 *   GET    /api/results?action=my                  学生：我的成绩
 *   GET    /api/results?action=overview            管理员：待录入成绩的赛事概览
 *   GET    /api/results?action=candidates&eventId  管理员：该赛事可录入成绩的参赛者
 *   POST   /api/results                            管理员：录入 / 修改成绩（自动重算名次）
 *   DELETE /api/results?id=5                       管理员：删除成绩（自动重算名次）
 *   POST   /api/results?action=publish             管理员：公布成绩并发送邮件通知
 */
import { getQuery, readJson, withHandler, bad, notFound, forbidden } from '../lib/http.js';
import { requireUser, requireAdmin } from '../lib/auth.js';
import { ResultModel, recalcRank } from '../lib/results.js';
import { EventModel, LogModel, UserModel } from '../lib/models.js';
import { notifyResultPublished } from '../lib/notify.js';
import { query, queryOne } from '../lib/db.js';
import * as V from '../lib/validate.js';

/* ------------------------------ 查询 ------------------------------ */
async function ranking(req) {
  const q = getQuery(req);
  const eventId = Number(q.eventId);
  if (!eventId) throw bad('缺少赛事 id');
  const event = await EventModel.findById(eventId);
  if (!event) throw notFound('赛事不存在');

  // 草稿赛事不对外公示
  const me = await (async () => { try { return await requireUser(req); } catch { return null; } })();
  if (event.status === 'draft' && me?.role !== 'admin') throw notFound('赛事不存在');

  const rows = await ResultModel.ranking(eventId);
  const medals = {
    gold: rows.filter((r) => r.rank_no === 1).length,
    silver: rows.filter((r) => r.rank_no === 2).length,
    bronze: rows.filter((r) => r.rank_no === 3).length,
  };
  return { event, rows, medals, total: rows.length };
}

async function medals() {
  return { rows: await ResultModel.medalBoard(10) };
}

/** 公开：已公布成绩的赛事列表（无需登录） */
async function published() {
  return { rows: await ResultModel.publishedEvents() };
}

async function myResults(req) {
  const me = await requireUser(req);
  const [rows, stats] = await Promise.all([
    ResultModel.myResults(me.id),
    ResultModel.myStats(me.id),
  ]);
  return { rows, stats };
}

async function overview(req) {
  await requireAdmin(req);
  return { rows: await ResultModel.overviewByEvent() };
}

/** 可录入成绩的参赛者：报名状态为 approved，并带出是否已录入 */
async function candidates(req) {
  await requireAdmin(req);
  const eventId = Number(getQuery(req).eventId);
  if (!eventId) throw bad('缺少赛事 id');
  const rows = await query(`
    SELECT r.id AS reg_id, r.user_id, r.real_name, r.student_no, r.class_name, r.phone,
           res.id AS result_id, res.score, res.score_text, res.rank_no, res.remark
    FROM registrations r
    LEFT JOIN results res ON res.event_id = r.event_id AND res.user_id = r.user_id
    WHERE r.event_id = $1 AND r.status = 'approved'
    ORDER BY res.rank_no ASC NULLS LAST, r.id ASC`, [eventId]);
  return { rows };
}

/* ------------------------------ 录入 ------------------------------ */
async function save(req) {
  const admin = await requireAdmin(req);
  const body = await readJson(req);
  const eventId = V.int(body.eventId, '赛事', { min: 1, required: true });
  const userId = V.int(body.userId, '参赛者', { min: 1, required: true });

  const ev = await EventModel.findById(eventId);
  if (!ev) throw notFound('赛事不存在');

  // 只有「审核通过」的报名者才能录入成绩
  const reg = await queryOne(
    `SELECT id, status FROM registrations WHERE event_id = $1 AND user_id = $2`, [eventId, userId]);
  if (!reg) throw bad('该用户没有报名此赛事');
  if (reg.status !== 'approved') throw bad('该用户报名尚未通过审核，不能录入成绩');

  if (body.score === '' || body.score == null) throw bad('请填写成绩数值');
  const score = Number(body.score);
  if (!Number.isFinite(score)) throw bad('成绩必须是数字');
  if (score < 0) throw bad('成绩不能为负数');
  if (score > 1e7) throw bad('成绩超出合理范围');

  const scoreText = V.str(body.scoreText, '成绩展示', { max: 40 }) || String(score);
  const remark = V.str(body.remark, '备注', { max: 200 });

  const row = await ResultModel.upsert({
    eventId, userId, score, scoreText, remark, createdBy: admin.id,
  });
  const count = await recalcRank(eventId);

  await LogModel.add({
    userId: admin.id, username: admin.username, action: 'RESULT_SAVE',
    target: `event#${eventId}/user#${userId}`, detail: `${scoreText}（成绩榜共 ${count} 条）`,
  });
  const after = await ResultModel.findById(row.id);
  return {
    id: row.id,
    rankNo: after?.rank_no,
    award: after?.award,
    message: `成绩已保存，当前名次第 ${after?.rank_no} 名`,
  };
}

async function remove(req) {
  const admin = await requireAdmin(req);
  const id = Number(getQuery(req).id);
  const row = await ResultModel.findById(id);
  if (!row) throw notFound('成绩记录不存在');
  await ResultModel.remove(id);
  await recalcRank(row.event_id);
  await LogModel.add({
    userId: admin.id, username: admin.username, action: 'RESULT_DELETE',
    target: `result#${id}`, detail: row.event_title,
  });
  return { id, message: '成绩已删除，名次已重新计算' };
}

/* ---------------------------- 公布成绩 ---------------------------- */
async function publish(req) {
  const admin = await requireAdmin(req);
  const body = await readJson(req);
  const eventId = V.int(body.eventId, '赛事', { min: 1, required: true });
  const onlyTop3 = body.scope === 'top3';

  const ev = await EventModel.findById(eventId);
  if (!ev) throw notFound('赛事不存在');
  const rows = await ResultModel.ranking(eventId);
  if (!rows.length) throw bad('该赛事还没有成绩记录，无法公布');

  const targets = onlyTop3 ? rows.filter((r) => r.rank_no <= 3) : rows;
  let sent = 0, skipped = 0, failed = 0;
  const detail = [];

  for (const r of targets) {
    const u = await UserModel.findById(r.user_id);
    const res = await notifyResultPublished({
      user: u,
      eventTitle: ev.title,
      rankNo: r.rank_no,
      scoreText: r.score_text,
      award: r.award,
      eventId,
    });
    if (res.mail === 'sent') sent++;
    else if (res.mail === 'failed') failed++;
    else skipped++;
    detail.push(`${r.real_name}#${r.rank_no}`);
  }

  // 成绩公布后把赛事状态置为已结束
  if (ev.status === 'published') {
    await EventModel.setStatus(eventId, 'closed');
  }
  await LogModel.add({
    userId: admin.id, username: admin.username, action: 'RESULT_PUBLISH',
    target: `event#${eventId}`, detail: `通知 ${targets.length} 人（成功 ${sent}/跳过 ${skipped}/失败 ${failed}）`,
  });

  return {
    total: targets.length, sent, skipped, failed,
    message: `已向 ${targets.length} 位参赛者发送成绩通知（邮件成功 ${sent}，站内通知 ${targets.length}）`,
  };
}

export default withHandler(async (req, res) => {
  const q = getQuery(req);
  if (req.method === 'GET') {
    switch (q.action) {
      case 'ranking': return await ranking(req);
      case 'medals': return await medals();
      case 'published': return await published();
      case 'my': return await myResults(req);
      case 'overview': return await overview(req);
      case 'candidates': return await candidates(req);
      default: throw bad('未知的查询操作');
    }
  }
  if (req.method === 'POST') {
    if (q.action === 'publish') return await publish(req);
    return await save(req);
  }
  if (req.method === 'DELETE') return await remove(req);
  throw bad('不支持的操作');
}, ['GET', 'POST', 'DELETE']);
