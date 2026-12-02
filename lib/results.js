/**
 * lib/results.js —— 成绩与排名业务
 *
 * 排名规则：
 *   · 名次在「同一赛事内」按 score 排序，越小越好（田径、游泳等计时类项目）
 *   · 若赛事的 score_order = 'desc'，则越大越好（跳远、投掷等距离类项目）
 *   · 名次并列时占用相同名次，不跳号（1, 2, 2, 3）
 */
import { query, queryOne } from './db.js';

/** 根据赛事内全部成绩重算名次（每次录入 / 修改 / 删除后调用） */
export async function recalcRank(eventId) {
  const ev = await queryOne('SELECT score_order FROM events WHERE id = $1', [eventId]);
  const dir = ev?.score_order === 'desc' ? 'DESC' : 'ASC';
  const rows = await query(
    `SELECT id, score FROM results WHERE event_id = $1 ORDER BY score ${dir}, id ASC`,
    [eventId]
  );
  if (!rows.length) return 0;

  let rank = 0;
  let lastScore = null;
  for (let i = 0; i < rows.length; i++) {
    const s = Number(rows[i].score);
    if (lastScore === null || s !== lastScore) rank = i + 1;  // 并列不跳号
    lastScore = s;
    const award = rank === 1 ? '冠军' : rank === 2 ? '亚军' : rank === 3 ? '季军' : null;
    await query(
      `UPDATE results SET rank_no = $1, award = $2, updated_at = NOW() WHERE id = $3`,
      [rank, award, rows[i].id]
    );
  }
  return rows.length;
}

export const ResultModel = {
  /** 某场赛事的成绩榜（含参赛者信息） */
  ranking: (eventId) => query(`
    SELECT r.id, r.user_id, r.score, r.score_text, r.rank_no, r.award, r.remark, r.updated_at,
           u.real_name, u.student_no, u.class_name
    FROM results r
    JOIN users u ON u.id = r.user_id
    WHERE r.event_id = $1
    ORDER BY r.rank_no ASC NULLS LAST, r.id ASC`, [eventId]),

  findById: (id) => queryOne(
    `SELECT r.*, e.title AS event_title, e.quota
       FROM results r JOIN events e ON e.id = r.event_id WHERE r.id = $1`, [id]),

  findByEventUser: (eventId, userId) => queryOne(
    `SELECT * FROM results WHERE event_id = $1 AND user_id = $2`, [eventId, userId]),

  upsert: (d) => queryOne(`
    INSERT INTO results(event_id, user_id, score, score_text, remark, created_by)
    VALUES ($1,$2,$3,$4,$5,$6)
    ON CONFLICT (event_id, user_id) DO UPDATE
      SET score = EXCLUDED.score, score_text = EXCLUDED.score_text,
          remark = EXCLUDED.remark, updated_at = NOW()
    RETURNING id`,
    [d.eventId, d.userId, d.score, d.scoreText, d.remark, d.createdBy]),

  update: (id, d) => queryOne(
    `UPDATE results SET score=$1, score_text=$2, remark=$3, updated_at=NOW()
      WHERE id=$4 RETURNING id`, [d.score, d.scoreText, d.remark, id]),

  remove: (id) => query('DELETE FROM results WHERE id = $1 RETURNING event_id', [id]),

  /** 学生的个人成绩（按赛事时间倒序），并统计该场赛事的总参赛人数 */
  myResults: (userId) => query(`
    SELECT r.id, r.event_id, r.user_id, r.score, r.score_text, r.rank_no, r.award,
           r.remark, r.updated_at,
           e.title AS event_title, e.event_time, e.location, e.cover_emoji,
           c.name AS category_name,
           COUNT(x.id)::int AS total_players
    FROM results r
    JOIN events e ON e.id = r.event_id
    LEFT JOIN categories c ON c.id = e.category_id
    LEFT JOIN results x ON x.event_id = r.event_id
    WHERE r.user_id = $1
    GROUP BY r.id, r.event_id, r.user_id, r.score, r.score_text, r.rank_no, r.award,
             r.remark, r.updated_at, e.title, e.event_time, e.location, e.cover_emoji, c.name
    ORDER BY e.event_time DESC NULLS LAST`, [userId]),

  /**
   * 管理端：所有赛事的成绩录入概览。
   * recorded = 已录入成绩人数，approved = 审核通过的参赛人数。
   * 用两个「预先聚合」的派生表 LEFT JOIN，避免相关子查询与 COUNT(DISTINCT CASE)，
   * 在 PostgreSQL 与本地内存库中行为完全一致。
   */
  overviewByEvent: () => query(`
    SELECT e.id, e.title, e.cover_emoji, e.status, e.event_time,
           COALESCE(rc.cnt, 0)::int AS recorded,
           COALESCE(ac.cnt, 0)::int AS approved
    FROM events e
    LEFT JOIN (SELECT event_id, COUNT(*) AS cnt FROM results       GROUP BY event_id) rc
           ON rc.event_id = e.id
    LEFT JOIN (SELECT event_id, COUNT(*) AS cnt FROM registrations
                WHERE status = 'approved' GROUP BY event_id) ac
           ON ac.event_id = e.id
    ORDER BY e.event_time DESC NULLS LAST`),

  /**
   * 公开接口：列出「已公布成绩」的赛事（供成绩公示页的下拉框使用）。
   * 只返回赛事基本信息与成绩条数，不暴露报名审核人数等管理数据。
   */
  publishedEvents: () => query(`
    SELECT e.id, e.title, e.cover_emoji, e.event_time, e.location,
           c.name AS category_name,
           COUNT(r.id)::int AS recorded
      FROM events e
      LEFT JOIN categories c ON c.id = e.category_id
      JOIN results r ON r.event_id = e.id
     GROUP BY e.id, e.title, e.cover_emoji, e.event_time, e.location, c.name
     ORDER BY e.event_time DESC NULLS LAST`),

  /** 个人成绩统计（用于我的成绩页概览卡） */
  myStats: (userId) => queryOne(`
    SELECT COUNT(*)::int AS total,
           SUM(CASE WHEN rank_no = 1  THEN 1 ELSE 0 END)::int AS first,
           SUM(CASE WHEN rank_no <= 3 THEN 1 ELSE 0 END)::int AS top3,
           MIN(rank_no)::int AS best_rank
      FROM results WHERE user_id = $1`, [userId]),

  /**
   * 奖牌榜：按金/银/铜数量降序排列（公开页）。
   * 使用 SUM(CASE WHEN ...) 分别统计三个名次，
   * 避免 FILTER 子句与 ORDER BY 别名在部分引擎上解析不一致。
   */
  medalBoard: (limit = 10) => query(`
    SELECT u.real_name, u.class_name,
           SUM(CASE WHEN r.rank_no = 1 THEN 1 ELSE 0 END)::int AS gold,
           SUM(CASE WHEN r.rank_no = 2 THEN 1 ELSE 0 END)::int AS silver,
           SUM(CASE WHEN r.rank_no = 3 THEN 1 ELSE 0 END)::int AS bronze,
           COUNT(*)::int AS total
      FROM results r
      JOIN users u ON u.id = r.user_id
     WHERE r.rank_no IS NOT NULL AND r.rank_no <= 3
     GROUP BY u.id, u.real_name, u.class_name
     ORDER BY gold DESC, silver DESC, bronze DESC, total DESC
     LIMIT $1`, [limit]),
};
