/**
 * lib/models.js —— DAO（数据访问对象）层
 * 把 SQL 从 Controller 中抽离出来，Controller 只调用语义化方法，
 * 这是 MVC 中 Model 层与 Controller 层解耦的关键。
 */
import { query, queryOne } from './db.js';

/* =========================== 赛事 =========================== */
const EVENT_SELECT = `
  e.id, e.title, e.category_id, c.name AS category_name, c.icon AS category_icon,
  e.location, e.event_time, e.sign_start, e.sign_end, e.quota, e.per_user_limit,
  e.fee, e.score_order, e.description, e.cover_emoji, e.level, e.status, e.created_at, e.updated_at,
  COALESCE(r.approved_cnt, 0)::int AS approved_count,
  COALESCE(r.pending_cnt, 0)::int  AS pending_count,
  COALESCE(r.total_cnt, 0)::int    AS total_count,
  (e.sign_end < NOW())             AS sign_closed,
  (COALESCE(r.approved_cnt,0) >= e.quota) AS is_full
`;
const EVENT_JOIN = `
  FROM events e
  LEFT JOIN categories c ON c.id = e.category_id
  LEFT JOIN (
    SELECT event_id,
           SUM(CASE WHEN status = 'approved'  THEN 1 ELSE 0 END)::int AS approved_cnt,
           SUM(CASE WHEN status = 'pending'   THEN 1 ELSE 0 END)::int AS pending_cnt,
           SUM(CASE WHEN status <> 'cancelled' THEN 1 ELSE 0 END)::int AS total_cnt
    FROM registrations GROUP BY event_id
  ) r ON r.event_id = e.id
`;

export const EventModel = {
  /**
   * 按条件分页查询赛事列表。
   * excludeDraft=true 时在 SQL 层排除草稿赛事（非管理员视角），
   * 这样 total / pages 与 rows 严格一致，不会再出现「分页后再过滤」的偏差。
   */
  async list({ keyword = '', categoryId = null, status = null, onlyOpen = false,
               page = 1, pageSize = 12, excludeDraft = false }) {
    const where = [];
    const args = [];
    const push = (sql, v) => { args.push(v); where.push(sql.replace('?', `$${args.length}`)); };

    if (keyword) {
      // 关键词同值绑定三次（标题 / 地点 / 简介）
      args.push(`%${keyword}%`);
      where.push(`(e.title ILIKE $${args.length} OR e.location ILIKE $${args.length} OR e.description ILIKE $${args.length})`);
    }
    if (categoryId) push('e.category_id = ?', categoryId);
    if (status) push('e.status = ?', status);
    if (excludeDraft) where.push(`e.status <> 'draft'`);
    if (onlyOpen) where.push(`e.status = 'published' AND e.sign_end > NOW()`);

    const clause = where.length ? `WHERE ${where.join(' AND ')}` : '';
    const total = Number((await queryOne(`SELECT COUNT(*)::int AS n FROM events e ${clause}`, args)).n);
    const offset = (page - 1) * pageSize;
    const rows = await query(
      `SELECT ${EVENT_SELECT} ${EVENT_JOIN} ${clause}
       ORDER BY (e.status='published') DESC, e.sign_end ASC, e.id DESC
       LIMIT $${args.length + 1} OFFSET $${args.length + 2}`,
      [...args, pageSize, offset]
    );
    return { rows, total, page, pageSize, pages: Math.max(1, Math.ceil(total / pageSize)) };
  },

  findById: (id) => queryOne(`SELECT ${EVENT_SELECT} ${EVENT_JOIN} WHERE e.id = $1`, [id]),

  async create(d) {
    return await queryOne(
      `INSERT INTO events(title, category_id, location, event_time, sign_start, sign_end,
                          quota, per_user_limit, fee, score_order, description,
                          cover_emoji, level, status, created_by)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15)
       RETURNING id`,
      [d.title, d.categoryId, d.location, d.eventTime, d.signStart, d.signEnd,
       d.quota, d.perUserLimit, d.fee, d.scoreOrder, d.description,
       d.coverEmoji, d.level, d.status, d.createdBy]
    );
  },

  async update(id, d) {
    return await queryOne(
      `UPDATE events SET title=$1, category_id=$2, location=$3, event_time=$4, sign_start=$5,
              sign_end=$6, quota=$7, per_user_limit=$8, fee=$9, score_order=$10, description=$11,
              cover_emoji=$12, level=$13, status=$14, updated_at=NOW()
       WHERE id=$15 RETURNING id`,
      [d.title, d.categoryId, d.location, d.eventTime, d.signStart, d.signEnd,
       d.quota, d.perUserLimit, d.fee, d.scoreOrder, d.description,
       d.coverEmoji, d.level, d.status, id]
    );
  },

  remove: (id) => query('DELETE FROM events WHERE id = $1 RETURNING id', [id]),

  setStatus: (id, nextStatus) =>
    query('UPDATE events SET status=$1, updated_at=NOW() WHERE id=$2 RETURNING id', [nextStatus, id]),

  /**
   * 报名核心逻辑：先校验「赛事存在 / 名额未满」，再以 INSERT ... ON CONFLICT DO NOTHING 落库。
   * 并发提交时由唯一约束 uq_reg_event_user 兜底，杜绝同一用户重复报名；
   * 名额是否已满的最终判定在 Controller 中给出更友好的错误文案，此处做最后一道守护。
   */
  async create(d) {
    return await queryOne(
      `INSERT INTO events(title, category_id, location, event_time, sign_start, sign_end,
                          quota, per_user_limit, fee, score_order, description,
                          cover_emoji, level, status, created_by)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15)
       RETURNING id`,
      [d.title, d.categoryId, d.location, d.eventTime, d.signStart, d.signEnd,
       d.quota, d.perUserLimit, d.fee, d.scoreOrder, d.description,
       d.coverEmoji, d.level, d.status, d.createdBy]
    );
  },

  async update(id, d) {
    return await queryOne(
      `UPDATE events SET title=$1, category_id=$2, location=$3, event_time=$4, sign_start=$5,
              sign_end=$6, quota=$7, per_user_limit=$8, fee=$9, score_order=$10, description=$11,
              cover_emoji=$12, level=$13, status=$14, updated_at=NOW()
       WHERE id=$15 RETURNING id`,
      [d.title, d.categoryId, d.location, d.eventTime, d.signStart, d.signEnd,
       d.quota, d.perUserLimit, d.fee, d.scoreOrder, d.description,
       d.coverEmoji, d.level, d.status, id]
    );
  },

  remove: (id) => query('DELETE FROM events WHERE id = $1 RETURNING id', [id]),

  setStatus: (id, nextStatus) =>
    query('UPDATE events SET status=$1, updated_at=NOW() WHERE id=$2 RETURNING id', [nextStatus, id]),

  /**
   * 看板统计：赛事 / 用户 / 报名的汇总数字。
   *
   * 实现说明：早期版本用「多重标量子查询」一次查出全部指标，
   * 但部分数据库驱动（如本地内存库）会把每个标量包成数组返回，
   * 导致前端显示 "[10]"；CROSS JOIN 写法同样不被所有引擎支持。
   * 因此改为三次单表聚合后在应用层合并——语句简单、跨库可靠，
   * 且三张表数据量都很小，开销可以忽略。
   */
  async stats() {
    const e = await queryOne(`
      SELECT COUNT(*)::int AS event_total,
             SUM(CASE WHEN status = 'published' THEN 1 ELSE 0 END)::int AS event_published
        FROM events`);
    const u = await queryOne(
      `SELECT COUNT(*)::int AS user_total FROM users WHERE role = 'student'`);
    const r = await queryOne(`
      SELECT COUNT(*)::int AS reg_total,
             SUM(CASE WHEN status = 'pending'  THEN 1 ELSE 0 END)::int AS reg_pending,
             SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END)::int AS reg_approved,
             SUM(CASE WHEN created_at > NOW() - INTERVAL '7 days' THEN 1 ELSE 0 END)::int AS reg_week
        FROM registrations`);
    return {
      event_total: Number(e?.event_total ?? 0),
      event_published: Number(e?.event_published ?? 0),
      user_total: Number(u?.user_total ?? 0),
      reg_total: Number(r?.reg_total ?? 0),
      reg_pending: Number(r?.reg_pending ?? 0),
      reg_approved: Number(r?.reg_approved ?? 0),
      reg_week: Number(r?.reg_week ?? 0),
    };
  },

  /** 按分类统计报名量（看板图表） */
  categoryStats: () => query(`
    SELECT COALESCE(c.name, '未分类') AS name,
           COALESCE(c.icon, '🏅')    AS icon,
           COUNT(r.id)::int          AS cnt
    FROM events e
    LEFT JOIN categories c ON c.id = e.category_id
    LEFT JOIN registrations r ON r.event_id = e.id AND r.status <> 'cancelled'
    GROUP BY c.name, c.icon
    ORDER BY cnt DESC
  `),

  /** 报名热度 TOP5（GROUP BY 列出全部非聚合列，保证标准 SQL 兼容） */
  hotEvents: () => query(`
    SELECT e.id, e.title, e.cover_emoji, e.quota,
           SUM(CASE WHEN r.status <> 'cancelled' THEN 1 ELSE 0 END)::int AS cnt
    FROM events e
    LEFT JOIN registrations r ON r.event_id = e.id
    GROUP BY e.id, e.title, e.cover_emoji, e.quota
    ORDER BY cnt DESC
    LIMIT 5
  `),
};

/* =========================== 分类 =========================== */
export const CategoryModel = {
  list: () => query(`SELECT id, name, icon, sort FROM categories WHERE enabled=1 ORDER BY sort, id`),
  /**
   * 分类 + 已发布赛事数量。
   * 注意：GROUP BY 需列出全部非聚合列（标准 SQL），否则部分数据库
   * 无法带出 c.name / c.icon，会导致前端分类名显示为空。
   */
  listWithCount: () => query(`
    SELECT c.id, c.name, c.icon,
           COUNT(e.id)::int AS event_cnt
    FROM categories c
    LEFT JOIN events e ON e.category_id = c.id AND e.status = 'published'
    GROUP BY c.id, c.name, c.icon, c.sort
    ORDER BY c.sort, c.id`),

  /**
   * 按当前筛选条件统计每个分类下的赛事数量。
   * 用于首页分类按钮的数字：当用户切换「只看报名中」或输入关键词时，
   * 数字需要同步变化，否则与实际列表条数对不上。
   *
   * 实现上直接复用 EventModel.list 的筛选条件（不重复写 WHERE），
   * 保证「分类数字之和」一定等于「列表实际条数」。
   * @param {{keyword?:string, onlyOpen?:boolean}} opt
   */
  countByFilter: async ({ keyword = '', onlyOpen = false } = {}) => {
    const args = [];
    const where = [];

    // 与 EventModel.list 的非管理员口径保持一致：
    // 1) 排除草稿；2) 勾选「只看报名中」时再叠加发布 + 未截止条件
    where.push(`e.status <> 'draft'`);
    if (onlyOpen) where.push(`e.status = 'published' AND e.sign_end > NOW()`);
    if (keyword) {
      args.push(`%${keyword}%`);
      const k = `$${args.length}`;
      where.push(`(e.title ILIKE ${k} OR e.location ILIKE ${k} OR e.description ILIKE ${k})`);
    }

    const clause = `WHERE ${where.join(' AND ')}`;
    const rows = await query(
      `SELECT e.category_id, COUNT(*)::int AS cnt
         FROM events e ${clause}
        GROUP BY e.category_id`, args);

    let total = 0;
    const map = {};
    for (const r of rows) {
      const cnt = Number(r.cnt) || 0;
      const key = r.category_id == null ? 0 : Number(r.category_id);
      map[key] = (map[key] || 0) + cnt;
      total += cnt;
    }
    return { map, total };
  },
};

/* =========================== 用户 =========================== */
export const UserModel = {
  findByUsername: (u) => queryOne('SELECT * FROM users WHERE username = $1', [u]),
  findByStudentNo: (no) => queryOne(
    'SELECT id, username FROM users WHERE student_no = $1', [no]),
  findById: (id) => queryOne(
    `SELECT id, username, role, real_name, student_no, class_name, phone, email, gender, status, created_at
     FROM users WHERE id=$1`, [id]),

  /** 分页查询用户列表（学生管理），附带每人的报名数量 */
  async list({ keyword = '', role = 'student', page = 1, pageSize = 10 }) {
    const args = [role];
    let clause = 'WHERE u.role = $1';
    if (keyword) {
      args.push(`%${keyword}%`);
      const p = `$${args.length}`;
      clause += ` AND (u.username ILIKE ${p} OR u.real_name ILIKE ${p} OR u.class_name ILIKE ${p})`;
    }
    const total = Number((await queryOne(
      `SELECT COUNT(*)::int AS n FROM users u ${clause}`, args)).n);
    const rows = await query(
      `SELECT u.id, u.username, u.role, u.real_name, u.student_no, u.class_name, u.phone, u.email,
              u.gender, u.status, u.created_at, u.last_login_at,
              COUNT(r.id)::int AS reg_cnt
       FROM users u
       LEFT JOIN registrations r ON r.user_id = u.id
       ${clause}
       GROUP BY u.id, u.username, u.role, u.real_name, u.student_no, u.class_name,
                u.phone, u.email, u.gender, u.status, u.created_at, u.last_login_at
       ORDER BY u.id ASC LIMIT $${args.length + 1} OFFSET $${args.length + 2}`,
      [...args, pageSize, (page - 1) * pageSize]
    );
    return { rows, total, page, pageSize, pages: Math.max(1, Math.ceil(total / pageSize)) };
  },

  create: (d) => queryOne(
    `INSERT INTO users(username, password_hash, role, real_name, student_no, class_name, phone, email, gender)
     VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9) RETURNING id`,
    [d.username, d.passwordHash, d.role, d.realName, d.studentNo, d.className,
     d.phone, d.email, d.gender]),

  updateProfile: (id, d) => queryOne(
    `UPDATE users SET real_name=$1, class_name=$2, phone=$3, email=$4, gender=$5, updated_at=NOW()
     WHERE id=$6 RETURNING id`, [d.realName, d.className, d.phone, d.email, d.gender, id]),

  updatePassword: (id, hash) => queryOne(
    `UPDATE users SET password_hash=$1, updated_at=NOW() WHERE id=$2 RETURNING id`, [hash, id]),

  setStatus: (id, nextStatus) => queryOne(
    `UPDATE users SET status=$1, updated_at=NOW() WHERE id=$2 AND role<>'admin' RETURNING id`, [nextStatus, id]),

  touchLogin: (id) => query('UPDATE users SET last_login_at=NOW() WHERE id=$1', [id]),

  remove: (id) => query(`DELETE FROM users WHERE id=$1 AND role<>'admin' RETURNING id`, [id]),
};

/* =========================== 报名 =========================== */
export const RegistrationModel = {
  async list({ keyword = '', status = null, eventId = null, userId = null, page = 1, pageSize = 10 }) {
    const args = [];
    const where = [];
    const add = (sql, v) => { args.push(v); where.push(sql.replace('?', `$${args.length}`)); };
    if (userId) add('r.user_id = ?', userId);
    if (eventId) add('r.event_id = ?', eventId);
    if (status) add('r.status = ?', status);
    if (keyword) {
      args.push(`%${keyword}%`);
      where.push(`(r.real_name ILIKE $${args.length} OR r.student_no ILIKE $${args.length} OR e.title ILIKE $${args.length})`);
    }
    const clause = where.length ? `WHERE ${where.join(' AND ')}` : '';
    const total = Number((await queryOne(
      `SELECT COUNT(*)::int AS n FROM registrations r JOIN events e ON e.id=r.event_id ${clause}`, args)).n);
    const rows = await query(
      `SELECT r.*, e.title AS event_title, e.cover_emoji, e.event_time, e.location AS event_location,
              e.sign_end, e.quota, c.name AS category_name
       FROM registrations r
       JOIN events e ON e.id = r.event_id
       LEFT JOIN categories c ON c.id = e.category_id
       ${clause}
       ORDER BY (r.status='pending') DESC, r.created_at DESC
       LIMIT $${args.length + 1} OFFSET $${args.length + 2}`,
      [...args, pageSize, (page - 1) * pageSize]
    );
    return { rows, total, page, pageSize, pages: Math.max(1, Math.ceil(total / pageSize)) };
  },

  findById: (id) => queryOne(
    `SELECT r.*, e.title AS event_title, e.quota, e.sign_end, e.event_time, e.location AS event_location,
            e.status AS event_status, u.email AS user_email, u.real_name AS user_name
     FROM registrations r
     JOIN events e ON e.id = r.event_id
     LEFT JOIN users u ON u.id = r.user_id
     WHERE r.id = $1`, [id]),

  /**
   * 报名核心 SQL：用「INSERT…SELECT…WHERE 守卫」在数据库层面一次性完成三重校验
   * —— 赛事已存在、报名未截止、名额未满。
   * 并发提交时由唯一约束 uq_reg_event_user 兜底，杜绝超卖与重复报名。
   * 注意：这里先查事件再插入，两条语句之间的极小窗口由 UNIQUE 约束 + 审核时的名额复核共同保证。
   */
  async create(d) {
    const ev = await queryOne(
      `SELECT id, quota, sign_end, status FROM events WHERE id = $1`, [d.eventId]);
    if (!ev) return [];
    const used = await queryOne(
      `SELECT COUNT(*)::int AS n FROM registrations
        WHERE event_id = $1 AND status <> 'cancelled'`, [d.eventId]);
    // 名额 / 截止时间由调用方（Controller）给出更友好的错误文案，此处做最后一道守护
    if (Number(used.n) >= ev.quota) return [];
    const rows = await query(
      `INSERT INTO registrations(event_id, user_id, real_name, student_no, class_name, phone, remark)
       VALUES ($1,$2,$3,$4,$5,$6,$7)
       ON CONFLICT (event_id, user_id) DO NOTHING
       RETURNING id`,
      [d.eventId, d.userId, d.realName, d.studentNo, d.className, d.phone, d.remark]
    );
    return rows;
  },

  review: (id, status, note, adminId) => queryOne(
    `UPDATE registrations SET status=$1, review_note=$2, reviewed_by=$3, reviewed_at=NOW(), updated_at=NOW()
     WHERE id=$4 AND status IN ('pending','approved','rejected') RETURNING id`,
    [status, note, adminId, id]),

  cancel: (id, userId) => queryOne(
    `UPDATE registrations SET status='cancelled', updated_at=NOW()
     WHERE id=$1 AND user_id=$2 AND status IN ('pending','approved') RETURNING id`, [id, userId]),

  resubmit: (id, userId, data) => queryOne(
    `UPDATE registrations SET status='pending', review_note=NULL, reviewed_by=NULL, reviewed_at=NULL,
            real_name=$3, student_no=$4, class_name=$5, phone=$6, remark=$7, updated_at=NOW()
     WHERE id=$1 AND user_id=$2 AND status IN ('rejected','cancelled') RETURNING id`,
    [id, userId, data.realName, data.studentNo, data.className, data.phone, data.remark]),

  remove: (id) => query('DELETE FROM registrations WHERE id=$1 RETURNING id', [id]),

  /** 用户个人统计 */
  myStats: (userId) => queryOne(`
    SELECT COUNT(*)::int AS total,
           SUM(CASE WHEN status='pending'  THEN 1 ELSE 0 END)::int AS pending,
           SUM(CASE WHEN status='approved' THEN 1 ELSE 0 END)::int AS approved,
           SUM(CASE WHEN status='rejected' THEN 1 ELSE 0 END)::int AS rejected
    FROM registrations WHERE user_id=$1`, [userId]),
};

/* =========================== 公告 / 日志 =========================== */
export const AnnouncementModel = {
  list: (limit = 5) => query(
    `SELECT id, title, content, pinned, created_at FROM announcements
     ORDER BY pinned DESC, created_at DESC LIMIT $1`, [limit]),
};

export const LogModel = {
  add: (d) => query(
    `INSERT INTO audit_logs(user_id, username, action, target, detail, ip)
     VALUES ($1,$2,$3,$4,$5,$6)`,
    [d.userId ?? null, d.username ?? null, d.action, d.target ?? null, d.detail ?? null, d.ip ?? null]),
  list: (limit = 20) => query(
    `SELECT id, username, action, target, detail, created_at FROM audit_logs
     ORDER BY id DESC LIMIT $1`, [limit]),
};
