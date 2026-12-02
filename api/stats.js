/**
 * api/stats.js —— 数据看板与公共数据控制器
 *   GET /api/stats                 管理员：看板统计（总量 + 分类分布 + 热门赛事 + 最近审核）
 *   GET /api/stats?action=public   公开：首页统计 + 分类 + 公告
 *   GET /api/stats?action=logs     管理员：操作日志
 */
import { getQuery, withHandler } from '../lib/http.js';
import { requireAdmin, getCurrentUser } from '../lib/auth.js';
import { EventModel, CategoryModel, AnnouncementModel, LogModel, RegistrationModel } from '../lib/models.js';

async function adminStats() {
  const [overview, byCategory, hot, recent] = await Promise.all([
    EventModel.stats(),
    EventModel.categoryStats(),
    EventModel.hotEvents(),
    RegistrationModel.list({ status: 'pending', page: 1, pageSize: 6 }),
  ]);
  return { overview, byCategory, hot, recentPending: recent.rows };
}

async function publicStats() {
  const [cats, news] = await Promise.all([
    CategoryModel.listWithCount(),
    AnnouncementModel.list(5),
  ]);
  const [row] = await import('../lib/db.js').then((m) => m.query(`
    SELECT
      (SELECT COUNT(*)::int FROM events WHERE status='published' AND sign_end > NOW()) AS open_events,
      (SELECT COUNT(*)::int FROM registrations WHERE status<>'cancelled')              AS total_regs,
      (SELECT COUNT(*)::int FROM users WHERE role='student')                           AS total_users
  `));
  return { cats, news, overview: row };
}

export default withHandler(async (req, res) => {
  const q = getQuery(req);
  if (q.action === 'public') return await publicStats();
  if (q.action === 'logs') {
    await requireAdmin(req);
    return { rows: await LogModel.list(30) };
  }
  await requireAdmin(req);
  return await adminStats();
}, ['GET']);
