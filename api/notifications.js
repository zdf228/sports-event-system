/**
 * api/notifications.js —— 通知中心与邮件发送记录
 *
 *   GET   /api/notifications                 学生：我的通知列表 + 未读数
 *   PATCH /api/notifications?id=3            学生：标记单条已读
 *   PATCH /api/notifications?action=readAll  学生：全部标为已读
 *   GET   /api/notifications?action=admin    管理员：全部邮件发送记录 + 统计
 *   POST  /api/notifications?id=3            管理员：重发失败的邮件
 *   GET   /api/notifications?action=status   公开：邮件通道配置状态
 */
import { getQuery, withHandler, bad, notFound } from '../lib/http.js';
import { requireUser, requireAdmin } from '../lib/auth.js';
import { NotificationModel, retryNotification } from '../lib/notify.js';
import { mailChannel, isMailConfigured } from '../lib/mailer.js';

async function mine(req) {
  const me = await requireUser(req);
  const [rows, unread] = await Promise.all([
    NotificationModel.listByUser(me.id, 60),
    NotificationModel.unreadCount(me.id),
  ]);
  return { rows, unread, channel: mailChannel() };
}

async function markRead(req) {
  const me = await requireUser(req);
  const q = getQuery(req);
  if (q.action === 'readAll') {
    const rows = await NotificationModel.markAllRead(me.id);
    return { updated: rows.length, message: '已全部标为已读' };
  }
  const id = Number(q.id);
  if (!id) throw bad('缺少通知 id');
  const rows = await NotificationModel.markRead(id, me.id);
  if (!rows.length) throw notFound('通知不存在');
  return { id, message: '已标为已读' };
}

async function adminView(req) {
  await requireAdmin(req);
  const [rows, stats] = await Promise.all([
    NotificationModel.adminList(60),
    NotificationModel.mailStats(),
  ]);
  return { rows, stats, channel: mailChannel(), configured: isMailConfigured() };
}

async function resend(req) {
  await requireAdmin(req);
  const id = Number(getQuery(req).id);
  if (!id) throw bad('缺少通知 id');
  const r = await retryNotification(id);
  if (!r.ok) throw bad(r.error || '发送失败');
  return { id, message: '邮件已重新发送' };
}

function status() {
  const channel = mailChannel();
  const tips = {
    resend: '已配置 Resend，邮件可正常发送',
    smtp: '已配置 SMTP，邮件可正常发送',
    demo: '未配置邮件服务：通知仍会生成，但不会真实投递（可在 README 中查看配置方法）',
  };
  return { channel, configured: channel !== 'demo', tips: tips[channel] };
}

export default withHandler(async (req, res) => {
  const q = getQuery(req);
  if (req.method === 'GET') {
    if (q.action === 'admin') return await adminView(req);
    if (q.action === 'status') return status();
    return await mine(req);
  }
  if (req.method === 'PATCH') return await markRead(req);
  if (req.method === 'POST') return await resend(req);
  throw bad('不支持的操作');
}, ['GET', 'PATCH', 'POST']);
