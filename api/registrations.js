/**
 * api/registrations.js —— 报名控制器（业务核心：报名的并发安全与审核状态机）
 *
 *   GET    /api/registrations?scope=my            参赛者：我的报名
 *   GET    /api/registrations?status=pending      管理员：报名审核列表
 *   POST   /api/registrations                     参赛者：提交报名
 *   PATCH  /api/registrations?id=5&action=cancel  参赛者：撤销报名
 *   PATCH  /api/registrations?id=5&action=review  管理员：审核（approved/rejected）
 *   DELETE /api/registrations?id=5                管理员：删除报名记录
 */
import { getQuery, readJson, withHandler, bad, notFound, forbidden } from '../lib/http.js';
import { requireUser, requireAdmin } from '../lib/auth.js';
import { RegistrationModel, EventModel, LogModel, UserModel } from '../lib/models.js';
import { notifyReviewResult } from '../lib/notify.js';
import * as V from '../lib/validate.js';

/**
 * 审核通过 / 驳回后，向报名学生发送「站内通知 + 邮件」。
 * 通知失败不影响审核结果本身，因此这里用 try/catch 包裹只记录日志。
 */
async function afterReview(reg, status, note, adminId) {
  if (status !== 'approved' && status !== 'rejected') return null;
  try {
    const user = await UserModel.findById(reg.user_id);
    if (!user) return null;
    return await notifyReviewResult({
      user: {
        id: user.id,
        username: user.username,
        real_name: user.real_name,
        email: reg.user_email || user.email,
      },
      reg: {
        event_title: reg.event_title,
        event_time: reg.event_time,
        event_location: reg.event_location,
        sign_end: reg.sign_end,
      },
      status, note, adminId,
    });
  } catch (e) {
    console.error('[notify] 审核通知发送失败:', e.message);
    return { mail: 'failed', error: e.message };
  }
}

async function list(req) {
  const q = getQuery(req);
  const me = await requireUser(req);
  const page = Math.max(1, Number(q.page || 1));
  const pageSize = Math.min(100, Math.max(1, Number(q.pageSize || 10)));

  // 越权防护：普通学生强制只看自己的记录，忽略传入的 userId
  const isAdmin = me.role === 'admin' && q.scope !== 'my';
  const result = await RegistrationModel.list({
    keyword: (q.keyword || '').trim(),
    status: V.oneOf(q.status, '状态', ['pending', 'approved', 'rejected', 'cancelled']),
    eventId: q.eventId ? Number(q.eventId) : null,
    userId: isAdmin ? (q.userId ? Number(q.userId) : null) : me.id,
    page,
    pageSize,
  });
  const stats = isAdmin ? null : await RegistrationModel.myStats(me.id);
  return { ...result, stats, scope: isAdmin ? 'admin' : 'my' };
}


/** 把时间格式化为「2026-11-14 23:00」，用于错误提示 */
function fmtDate(v) {
  if (!v) return '未知时间';
  const d = new Date(v);
  const p2 = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())} ${p2(d.getHours())}:${p2(d.getMinutes())}`;
}

async function create(req) {
  const me = await requireUser(req);
  if (me.role !== 'student') throw forbidden('管理员账号不能报名，请使用学生账号');
  const body = await readJson(req);
  const eventId = V.int(body.eventId, '赛事', { min: 1, required: true });

  const ev = await EventModel.findById(eventId);
  if (!ev) throw notFound('赛事不存在');

  /**
   * 报名前置校验：按「不可变的客观原因」优先判断，
   * 让用户看到的提示与他能观察到的现象一致（例如赛事已结束，
   * 就不要笼统说「尚未发布」）。
   */
  if (new Date(ev.sign_end) < new Date()) {
    throw bad(`「${ev.title}」的报名已于 ${fmtDate(ev.sign_end)} 截止`);
  }
  if (ev.status === 'closed') throw bad(`「${ev.title}」已经结束，不再接受报名`);
  if (ev.status === 'draft') throw bad('该赛事尚未发布，无法报名');
  const remain = Math.max(0, ev.quota - ev.approved_count);
  if (remain <= 0) throw bad('该赛事名额已满');

  // 报名表单：默认取用户资料，可覆盖填写
  const profile = await UserModel.findById(me.id);
  const realName = V.str(body.realName || profile.real_name, '姓名', { min: 2, max: 20, required: true });
  const studentNo = V.studentNo(body.studentNo || profile.student_no);
  const className = V.str(body.className || profile.class_name, '班级', { max: 30 });
  const phone = V.phone(body.phone || profile.phone, '手机号', { required: true });
  const remark = V.str(body.remark, '备注', { max: 300 });

  // 防重复报名（已取消的允许重新报名）
  const { queryOne } = await import('../lib/db.js');
  const exist = await queryOne(
    `SELECT id, status FROM registrations WHERE event_id=$1 AND user_id=$2`, [eventId, me.id]);
  if (exist) {
    if (exist.status === 'cancelled') {
      await RegistrationModel.resubmit(exist.id, me.id, { realName, studentNo, className, phone, remark });
      await LogModel.add({ userId: me.id, username: me.username, action: 'REGISTER_AGAIN', target: `event#${eventId}` });
      return { id: exist.id, message: '已重新提交报名，等待审核' };
    }
    throw bad(exist.status === 'pending' ? '你已提交报名，请等待审核' : '你已报名该赛事');
  }

  const rows = await RegistrationModel.create({
    eventId, userId: me.id, realName, studentNo, className, phone, remark,
  });
  if (!rows.length) {
    // ON CONFLICT / WHERE 守卫未命中：并发下名额刚被抢光或被重复提交
    throw bad('报名失败：名额可能刚刚已满，请刷新后重试');
  }
  await LogModel.add({
    userId: me.id, username: me.username, action: 'REGISTER',
    target: `event#${eventId}`, detail: ev.title,
  });
  return { id: rows[0].id, message: '报名提交成功，请等待管理员审核' };
}

async function cancel(req) {
  const me = await requireUser(req);
  const id = Number(getQuery(req).id);
  const reg = await RegistrationModel.findById(id);
  if (!reg) throw notFound('报名记录不存在');
  if (reg.user_id !== me.id) throw forbidden('只能撤销自己的报名');
  if (!['pending', 'approved'].includes(reg.status)) throw bad('该报名当前状态不支持撤销');
  if (new Date(reg.sign_end) < new Date()) throw bad('报名已截止，无法撤销，请联系管理员');
  await RegistrationModel.cancel(id, me.id);
  await LogModel.add({ userId: me.id, username: me.username, action: 'REGISTER_CANCEL', target: `reg#${id}` });
  return { id, message: '已撤销报名' };
}

async function review(req) {
  const admin = await requireAdmin(req);
  const id = Number(getQuery(req).id);
  const body = await readJson(req);
  const status = V.oneOf(body.status, '审核结果', ['approved', 'rejected']);
  if (!status) throw bad('缺少审核结果');
  const note = V.str(body.note, '审核意见', { max: 300 });
  if (status === 'rejected' && !note) throw bad('驳回时必须填写审核意见');

  const reg = await RegistrationModel.findById(id);
  if (!reg) throw notFound('报名记录不存在');
  if (status === 'approved') {
    const { queryOne } = await import('../lib/db.js');
    const used = await queryOne(
      `SELECT COUNT(*)::int AS n FROM registrations WHERE event_id=$1 AND status='approved'`,
      [reg.event_id]);
    if (used.n >= reg.quota) throw bad('该赛事名额已满，不能再通过新的报名');
  }
  await RegistrationModel.review(id, status, note, admin.id);
  const notice = await afterReview(reg, status, note, admin.id);
  await LogModel.add({
    userId: admin.id, username: admin.username, action: `REVIEW_${status.toUpperCase()}`,
    target: `reg#${id}`, detail: `${reg.real_name} @ ${reg.event_title}`,
  });
  const mailTip = !notice ? ''
    : notice.mail === 'sent' ? '，已发送邮件通知'
    : notice.mail === 'failed' ? '，邮件发送失败（站内通知已生成）'
    : '，已生成站内通知';
  return {
    id, status, mail: notice?.mail || null,
    message: (status === 'approved' ? '已通过审核' : '已驳回该报名') + mailTip,
  };
}

async function batchReview(req) {
  const admin = await requireAdmin(req);
  const body = await readJson(req);
  const ids = Array.isArray(body.ids) ? body.ids.map(Number).filter(Boolean) : [];
  const status = V.oneOf(body.status, '审核结果', ['approved', 'rejected', 'cancelled']);
  if (!ids.length) throw bad('请选择要处理的报名记录');
  if (!status) throw bad('缺少审核结果');
  let done = 0;
  const skipped = [];
  for (const id of ids) {
    const reg = await RegistrationModel.findById(id);
    if (!reg) { skipped.push(`${id}:不存在`); continue; }
    if (status === 'cancelled') {
      await RegistrationModel.review(id, 'cancelled', body.note || '批量作废', admin.id);
      done++;
      continue;
    }
    if (status === 'approved') {
      const { queryOne } = await import('../lib/db.js');
      const used = await queryOne(
        `SELECT COUNT(*)::int AS n FROM registrations WHERE event_id=$1 AND status='approved'`,
        [reg.event_id]);
      if (used.n >= reg.quota) { skipped.push(`${reg.real_name}:名额已满`); continue; }
    }
    await RegistrationModel.review(id, status, body.note || '', admin.id);
    await afterReview(reg, status, body.note || '', admin.id);
    done++;
  }
  await LogModel.add({
    userId: admin.id, username: admin.username, action: `BATCH_${status.toUpperCase()}`,
    target: `${done} 条`, detail: skipped.join('; '),
  });
  return {
    done, skipped,
    message: `成功处理 ${done} 条${skipped.length ? `，跳过 ${skipped.length} 条` : ''}，已生成站内通知`,
  };
}

async function remove(req) {
  const admin = await requireAdmin(req);
  const id = Number(getQuery(req).id);
  const reg = await RegistrationModel.findById(id);
  if (!reg) throw notFound('报名记录不存在');
  await RegistrationModel.remove(id);
  await LogModel.add({
    userId: admin.id, username: admin.username, action: 'REGISTER_DELETE', target: `reg#${id}`,
    detail: `${reg.real_name} @ ${reg.event_title}`,
  });
  return { id, message: '报名记录已删除' };
}

export default withHandler(async (req, res) => {
  const q = getQuery(req);
  if (req.method === 'GET') return await list(req);
  if (req.method === 'POST') {
    if (q.action === 'batch') return await batchReview(req);
    return await create(req);
  }
  if (req.method === 'PATCH') {
    if (q.action === 'cancel') return await cancel(req);
    if (q.action === 'review') return await review(req);
    throw bad('未知的操作');
  }
  if (req.method === 'DELETE') return await remove(req);
  throw bad('不支持的操作');
}, ['GET', 'POST', 'PATCH', 'DELETE']);
