/**
 * lib/notify.js —— 站内通知 + 邮件发送的业务封装
 *
 * 设计要点：
 * 1. 业务写入与邮件发送解耦：先落库为 queued，再尝试发送并回写状态。
 *    邮件失败绝不影响报名 / 审核 / 成绩等主流程。
 * 2. 站内通知始终生成，学生在「通知中心」可查看全部消息，
 *    即使没有配置邮件服务，功能依然完整可演示。
 * 3. 提供 formatResultNotice() 等文案构造函数，保证邮件与站内消息一致。
 */
import { query, queryOne } from './db.js';
import { sendMail, renderTemplate, mailChannel } from './mailer.js';

/* ------------------------------------------------------------------ *
 * 基础写库 + 发送
 * ------------------------------------------------------------------ */
/**
 * 创建一条通知并尝试发送邮件。
 * @param {{userId:number, type:string, title:string, content:string, link?:string,
 *          toEmail?:string, mailSubject?:string, mailHtml?:string}} d
 */
export async function pushNotification(d) {
  const toEmail = d.toEmail || null;
  const rows = await query(
    `INSERT INTO notifications(user_id, type, title, content, link, to_email, mail_status)
     VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING id`,
    [d.userId, d.type, d.title, d.content, d.link || null, toEmail,
     toEmail ? 'queued' : 'skipped']
  );
  const id = rows[0].id;

  if (!toEmail) {
    await query(`UPDATE notifications SET mail_error = $1 WHERE id = $2`,
      ['用户未填写邮箱，仅站内通知', id]);
    return { id, mail: 'skipped' };
  }

  // 配置缺失时直接标记 skipped，避免请求变慢
  if (mailChannel() === 'demo') {
    await query(`UPDATE notifications SET mail_status='skipped', mail_error=$1 WHERE id=$2`,
      ['未配置邮件服务，已转为站内通知', id]);
    return { id, mail: 'skipped' };
  }

  const res = await sendMail({
    to: toEmail,
    subject: d.mailSubject || d.title,
    html: d.mailHtml || renderTemplate({
      title: d.title,
      greeting: '同学你好：',
      lines: [d.content],
      link: d.link ? `${process.env.APP_BASE_URL || ''}${d.link}` : '',
    }),
  });
  await query(
    `UPDATE notifications
        SET mail_status = $1, mail_error = $2, sent_at = $3
      WHERE id = $4`,
    [res.status, res.error || null, res.ok ? new Date().toISOString() : null, id]
  );
  return { id, mail: res.status };
}

/** 重新发送某条失败的邮件（管理员操作） */
export async function retryNotification(id) {
  const n = await queryOne('SELECT * FROM notifications WHERE id = $1', [id]);
  if (!n) return { ok: false, error: '通知不存在' };
  if (!n.to_email) return { ok: false, error: '该通知没有收件邮箱' };
  const res = await sendMail({
    to: n.to_email,
    subject: n.title,
    html: renderTemplate({
      title: n.title,
      greeting: '同学你好：',
      lines: [n.content],
      link: n.link ? `${process.env.APP_BASE_URL || ''}${n.link}` : '',
    }),
  });
  await query(
    `UPDATE notifications SET mail_status=$1, mail_error=$2, sent_at=$3 WHERE id=$4`,
    [res.status, res.error || null, res.ok ? new Date().toISOString() : null, id]
  );
  return { ok: res.ok, status: res.status, error: res.error };
}

/* ------------------------------------------------------------------ *
 * 业务文案
 * ------------------------------------------------------------------ */
const BADGE = {
  approved: { text: '审核通过', color: '#16a34a' },
  rejected: { text: '审核未通过', color: '#dc2626' },
  result: { text: '成绩公布', color: '#7c5cf6' },
};

/** 报名审核结果通知 */
export async function notifyReviewResult({ user, reg, status, note, adminId }) {
  const base = process.env.APP_BASE_URL || '';
  const link = `/my`;
  const isOk = status === 'approved';
  const title = isOk
    ? `报名审核通过：${reg.event_title}`
    : `报名未通过：${reg.event_title}`;
  const content = isOk
    ? `你报名的「${reg.event_title}」已通过审核，请于 ${fmtTime(reg.sign_end)} 前留意赛事安排，按时到 ${reg.event_location || '指定场地'} 参赛。`
    : `你报名的「${reg.event_title}」未通过审核。原因：${note}。可在报名截止前修改信息后重新提交。`;

  const html = renderTemplate({
    title,
    greeting: `${user.real_name || user.username} 同学：`,
    badge: isOk ? BADGE.approved : BADGE.rejected,
    lines: isOk
      ? [
          `赛事名称：<b>${reg.event_title}</b>`,
          `比赛时间：${fmtTime(reg.event_time)}`,
          `比赛地点：${reg.event_location || '待定'}`,
          `审核意见：${note || '符合参赛条件，同意报名'}`,
        ]
      : [`审核意见：<b>${note}</b>`, '如有疑问请联系赛事管理员，或在报名截止前重新提交。'],
    link: `${base}${link}`,
    footer: '本邮件为报名审核结果通知，请勿直接回复。',
  });

  return await pushNotification({
    userId: user.id,
    type: 'review',
    title,
    content,
    link,
    toEmail: user.email,
    mailSubject: `【${isOk ? '报名成功' : '报名未通过'}】${reg.event_title}`,
    mailHtml: html,
  });
}

/** 成绩公布通知 */
export async function notifyResultPublished({ user, eventTitle, rankNo, scoreText, award, eventId }) {
  const base = process.env.APP_BASE_URL || '';
  const link = `/results?eventId=${eventId}`;
  const medal = award ? `，获得 <b>${award}</b>` : '';
  const title = `成绩公布：${eventTitle} 第 ${rankNo} 名`;
  const content = `你在「${eventTitle}」中的成绩为 ${scoreText || '—'}，排名第 ${rankNo} 名${award ? `，获得${award}` : ''}。`;

  const html = renderTemplate({
    title,
    greeting: `${user.real_name || user.username} 同学：`,
    badge: BADGE.result,
    lines: [
      `赛事名称：<b>${eventTitle}</b>`,
      `你的成绩：<b>${scoreText || '—'}</b>`,
      `最终名次：<b>第 ${rankNo} 名</b>${medal}`,
      '完整成绩单与排名可在系统「成绩公示」页查看。',
    ],
    link: `${base}${link}`,
    footer: '本邮件为成绩公布通知，请勿直接回复。',
  });

  return await pushNotification({
    userId: user.id,
    type: 'result',
    title,
    content,
    link,
    toEmail: user.email,
    mailSubject: `【成绩公布】${eventTitle} · 第 ${rankNo} 名`,
    mailHtml: html,
  });
}

function fmtTime(v) {
  if (!v) return '待定';
  const d = new Date(v);
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

/* ------------------------------------------------------------------ *
 * 查询
 * ------------------------------------------------------------------ */
export const NotificationModel = {
  listByUser: (userId, limit = 50) => query(
    `SELECT id, type, title, content, link, mail_status, is_read, created_at
       FROM notifications WHERE user_id = $1
      ORDER BY is_read ASC, id DESC LIMIT $2`, [userId, limit]),

  unreadCount: async (userId) => {
    const r = await queryOne(
      `SELECT COUNT(*)::int AS n FROM notifications WHERE user_id = $1 AND is_read = 0`, [userId]);
    return r?.n ?? 0;
  },

  markRead: (id, userId) => query(
    `UPDATE notifications SET is_read = 1 WHERE id = $1 AND user_id = $2 RETURNING id`, [id, userId]),

  markAllRead: (userId) => query(
    `UPDATE notifications SET is_read = 1 WHERE user_id = $1 AND is_read = 0 RETURNING id`, [userId]),

  /** 管理端：最近的邮件发送记录 */
  adminList: (limit = 50) => query(
    `SELECT n.id, n.type, n.title, n.to_email, n.mail_status, n.mail_error, n.sent_at, n.created_at,
            u.real_name, u.username
       FROM notifications n LEFT JOIN users u ON u.id = n.user_id
      ORDER BY n.id DESC LIMIT $1`, [limit]),

  /** 邮件发送统计 */
  mailStats: () => queryOne(`
    SELECT COUNT(*)::int AS total,
           SUM(CASE WHEN mail_status='sent'    THEN 1 ELSE 0 END)::int AS sent,
           SUM(CASE WHEN mail_status='queued'  THEN 1 ELSE 0 END)::int AS queued,
           SUM(CASE WHEN mail_status='failed'  THEN 1 ELSE 0 END)::int AS failed,
           SUM(CASE WHEN mail_status='skipped' THEN 1 ELSE 0 END)::int AS skipped
      FROM notifications`),
};
