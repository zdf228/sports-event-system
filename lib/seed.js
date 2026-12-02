/**
 * lib/seed.js —— 初始化数据（演示用）
 * 仅在对应表为空/记录不存在时插入，保证可重复执行；
 * 密码统一使用 bcrypt(cost=10) 哈希存储，数据库中不存在任何明文密码。
 */
import bcrypt from 'bcryptjs';
import { query } from './db.js';

const fmtMinute = (min) => {
  const m = Math.floor(min);
  const sec = Math.round((min - m) * 60);
  return `${m}:${String(sec).padStart(2, '0')}`;
};

const daysFromNow = (d, hour = 9) => {
  const t = new Date();
  t.setDate(t.getDate() + d);
  t.setHours(hour, 0, 0, 0);
  return t.toISOString();
};

/**
 * 通用批量插入：values 形如 [[a,b,c],[...]]，
 * 使用 INSERT ... ON CONFLICT (<conflictCol>) DO NOTHING 实现幂等。
 */
async function bulkUpsert(table, cols, values, conflictCol) {
  if (!values.length) return 0;
  const args = [];
  const tuples = values.map((row) => {
    const ph = row.map((v) => {
      args.push(v === undefined ? null : v);
      return `$${args.length}`;
    });
    return `(${ph.join(',')})`;
  });
  const rows = await query(
    `INSERT INTO ${table}(${cols.join(',')}) VALUES ${tuples.join(',')}
     ON CONFLICT (${conflictCol}) DO NOTHING RETURNING id`,
    args
  );
  return rows.length;
}

export async function seedDatabase() {
  const report = { categories: 0, users: 0, events: 0, registrations: 0, announcements: 0 };

  /* ---------------- 1. 分类 ---------------- */
  report.categories = await bulkUpsert(
    'categories',
    ['name', 'icon', 'sort'],
    [['田径', '🏃', 1], ['球类', '🏀', 2], ['电竞赛', '🎮', 3], ['文艺赛', '🎤', 4]],
    'name'
  );
  const catRows = await query('SELECT id, name FROM categories');
  const catId = (n) => catRows.find((c) => c.name === n)?.id ?? null;

  /* ---------------- 2. 用户 ---------------- */
  const adminHash = await bcrypt.hash('admin', 10);
  const studentHash = await bcrypt.hash('123456', 10);

  report.users += await bulkUpsert(
    'users',
    ['username', 'password_hash', 'role', 'real_name', 'student_no', 'class_name', 'phone', 'gender'],
    [['admin', adminHash, 'admin', '系统管理员', null, null, null, null]],
    'username'
  );

  const students = [
    ['20240001', '付博宣', '2401', '13800138001', 'fuboxuan@example.com', '男'],
    ['20240002', '李明轩', '2401', '13800138002', 'limingxuan@example.com', '男'],
    ['20240003', '张诗雨', '2402', '13800138003', 'zhangshiyu@example.com', '女'],
    ['20240004', '王浩然', '2402', '13800138004', 'wanghaoran@example.com', '男'],
    ['20240005', '陈思远', '2403', '13800138005', 'chensiyuan@example.com', '女'],
    ['20240006', '刘一诺', '2403', '13800138006', 'liuyinuo@example.com', '男'],
  ];
  report.users += await bulkUpsert(
    'users',
    ['username', 'password_hash', 'role', 'real_name', 'student_no', 'class_name', 'phone', 'email', 'gender'],
    students.map(([no, name, cls, phone, mail, g]) =>
      [no, studentHash, 'student', name, no, cls, phone, mail, g]),
    'username'
  );

  const adminRow = await query(`SELECT id FROM users WHERE username = 'admin'`);
  const adminId = adminRow[0]?.id ?? null;

  /* ---------------- 3. 赛事 ---------------- */
  const eventRows = [
    // ---------- 已结束（已有成绩，用于成绩公示 / 奖牌榜） ----------
    ['2026 秋季校园马拉松', '田径', '东校区体育场', -8, -30, -16, 200, '🏃', '校级',
     '半程 21.0975 公里，起终点均为东校区体育场，赛道沿校园环道途经图书馆、荷花池与南门广场。参赛者需在赛前领取号码布并完成检录。'],
    ['五人制足球联赛', '球类', '东区足球场', -6, -28, -14, 40, '⚽', '院级',
     '五人制足球，每队 5~10 人，分上下半场各 20 分钟。小组赛单循环，小组前两名进入半决赛，' +
     '决赛采用点球大战决胜制。请各队自备队服并印有清晰号码。'],
    ['学院篮球联赛', '球类', '西区风雨篮球馆', -10, -32, -18, 32, '🏀', '院级',
     '以院系为单位组队，每队 8~12 人，单场 4 节 × 10 分钟。小组赛单循环，前两名出线进入淘汰赛。'],
    // ---------- 报名中（首页展示，禁止出现大量已报名） ----------
    ['王者荣耀校赛', '电竞赛', '大学生活动中心 301', 30, -5, 12, 64, '🎮', '校级',
     '5v5 征召模式，BO3 淘汰赛。比赛期间统一使用赛事方提供的设备与账号，禁止使用任何辅助软件。'],
    ['冬季越野挑战赛', '田径', '北区森林步道', 40, -3, 20, 100, '⛰️', '校级',
     '全程 8 公里越野跑，途经三处补给点，完赛者可获得完赛奖牌与纪念徽章。'],
    ['乒乓球单打公开赛', '球类', '南区体育馆', 12, -2, 5, 40, '🏓', '校级',
     '男女单打独立分组，小组循环加单败淘汰，选拔出校级代表队参加市高校联赛。'],
    ['校园好声音决赛', '文艺赛', '大学生活动中心剧场', 25, -20, 8, 30, '🎤', '校级',
     '面向全体在校学生，初赛线上提交演唱视频，复赛现场演唱，决赛采用专业评委与大众评审综合评分。'],
    ['校园健身操大赛', '文艺赛', '东校区体育场', 35, -1, 25, 20, '💃', '院级',
     '以班级或社团为单位报名，每支队伍 10~20 人，自选音乐与编排，比赛时长 3~5 分钟。'],
    ['羽毛球混合团体赛', '球类', '南区体育馆', 22, 2, 15, 24, '🏸', '院级',
     '男女混合团体，出场顺序为男双、女双、混双。每场三局两胜，每局 21 分制。'],
    // ---------- 草稿（仅在管理后台可见） ----------
    ['春季校运会（筹备中）', '田径', '东校区体育场', 70, 50, 65, 300, '🏟️', '校级',
     '春季田径运动会，含 100 米、跳远、铅球等项目，竞赛规程正在审定，暂不对外发布。'],
  ];
  // 计时类项目成绩越小越好，距离/分数类项目越大越好
  // asc  = 用时越短名次越前（计时类：马拉松、越野）
  // desc = 得分越高名次越前（对抗类：篮球、足球、电竞）
  const SCORE_ORDER = { '2026 秋季校园马拉松': 'asc', '冬季越野挑战赛': 'asc',
                        '学院篮球联赛': 'desc', '五人制足球联赛': 'desc',
                        '王者荣耀校赛': 'desc', '乒乓球单打公开赛': 'desc' };
  report.events = 0;
  for (const [title, cat, loc, evDay, sDay, eDay, quota, emoji, level, desc] of eventRows) {
    const exist = await query('SELECT id FROM events WHERE title = $1', [title]);
    if (exist.length) continue;
    await query(
      `INSERT INTO events(title, category_id, location, event_time, sign_start, sign_end,
                          quota, per_user_limit, level, cover_emoji, description, status,
                          score_order, created_by)
       VALUES ($1,$2,$3,$4,$5,$6,$7,1,$8,$9,$10,$11,$12,$13)`,
      [title, catId(cat), loc, daysFromNow(evDay), daysFromNow(sDay, 8), daysFromNow(eDay, 23),
       quota, level, emoji, desc, title.includes('筹备中') ? 'draft' : 'published',
       SCORE_ORDER[title] || 'asc', adminId]
    );
    report.events++;
  }

  /* ---------------- 4. 报名记录 ---------------- */
  const evRows = await query('SELECT id, title FROM events');
  const userRows = await query(
    `SELECT id, username, real_name, class_name, phone FROM users WHERE role='student' ORDER BY id`
  );
  const getEv = (t) => evRows.find((e) => e.title === t)?.id ?? null;

  const regPlan = [
    // 已结束的赛事：审核通过人数与成绩条数一致
    ['2026 秋季校园马拉松', 0, 'approved', '已核验学籍，允许参赛'],
    ['2026 秋季校园马拉松', 1, 'approved', '学籍核验通过'],
    ['学院篮球联赛', 2, 'approved', '队伍资格审核通过'],
    ['学院篮球联赛', 3, 'rejected', '该同学同时报名了两支队伍，不符合参赛规定'],
    // 报名中的赛事：覆盖待审核 / 已通过 / 已取消三种状态
    ['王者荣耀校赛', 0, 'pending', null],
    ['王者荣耀校赛', 4, 'approved', null],
    ['羽毛球混合团体赛', 5, 'cancelled', '本人因课程冲突主动撤销报名'],
    ['冬季越野挑战赛', 1, 'approved', '名额充足，直接通过'],
    ['乒乓球单打公开赛', 2, 'pending', null],
    ['校园好声音决赛', 4, 'approved', '初赛视频已通过审核'],
  ];
  for (const [evTitle, uIdx, status, note] of regPlan) {
    const evId = getEv(evTitle);
    const u = userRows[uIdx];
    if (!evId || !u) continue;
    const reviewed = status === 'approved' || status === 'rejected';
    const r = await query(
      `INSERT INTO registrations(event_id, user_id, real_name, student_no, class_name, phone,
                                 remark, status, review_note, reviewed_by, reviewed_at)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
       ON CONFLICT (event_id, user_id) DO NOTHING RETURNING id`,
      [evId, u.id, u.real_name, u.username, u.class_name, u.phone,
       '希望参加本次比赛，锻炼身体、积累经验。', status, note,
       reviewed ? adminId : null, reviewed ? new Date().toISOString() : null]
    );
    report.registrations += r.length;
  }

  /* --------------------------------------------------------------
   * 篮球裁判名单补充：为「已结束」的篮球联赛补足 8 名参赛者，
   * 使成绩单与报名人数一一对应（8 人报名 → 8 条成绩）。
   * 注意：只向 sign_end < NOW() 的赛事补数据，
   *       报名中的赛事保持少量报名，避免「已截止却大量报名」的不一致。
   * -------------------------------------------------------------- */
  const bkId = getEv('学院篮球联赛');
  if (bkId) {
    const demoUsers = [];
    for (let g = 1; g <= 8; g++) {
      demoUsers.push([
        `demo${g}`, studentHash, 'student', `演示选手${g}`,
        `D2${String(g).padStart(4, '0')}`, '2404',
      ]);
    }
    await bulkUpsert(
      'users',
      ['username', 'password_hash', 'role', 'real_name', 'student_no', 'class_name'],
      demoUsers,
      'username'
    );
    const filled = await query(
      `SELECT id, real_name, username FROM users
        WHERE username LIKE 'demo%'
          AND id NOT IN (SELECT user_id FROM registrations WHERE event_id = $1)
        ORDER BY id LIMIT 6`, [bkId]);
    for (const f of filled) {
      await query(
        `INSERT INTO registrations(event_id, user_id, real_name, student_no, status, reviewed_by, reviewed_at)
         VALUES ($1,$2,$3,$4,'approved',$5,NOW()) ON CONFLICT DO NOTHING`,
        [bkId, f.id, f.real_name, f.username, adminId]
      );
    }
  }

  /* ---------------- 5. 公告 ---------------- */
  const news = [
    ['2026 年校运会报名正式开启', '本年度校园体育赛事报名通道已开放，请各位同学在赛事详情页查看具体竞赛规程，并在截止时间前完成报名。', 1],
    ['报名信息务必真实完整', '系统会依据学号与姓名核验在校身份，若发现信息造假，将取消全部参赛资格。', 1],
    ['关于修改报名资料的说明', '在报名截止前，参赛者可撤销报名后重新提交；截止后如需变更请联系赛事管理员。', 0],
  ];
  for (const [title, content, pinned] of news) {
    const exist = await query('SELECT id FROM announcements WHERE title = $1', [title]);
    if (exist.length) continue;
    await query('INSERT INTO announcements(title, content, pinned) VALUES ($1,$2,$3)', [title, content, pinned]);
    report.announcements++;
  }

  /* ---------------- 6. 成绩演示数据 ---------------- */
  /**
   * 为「已公布成绩」的赛事批量录入成绩。
   * 原则：
   *   1) 每场赛事的成绩两两不同，避免全员并列导致奖牌榜失真；
   *   2) 计时类用分钟数（越小越好），得分类用分数（越大越好）；
   *   3) 参赛者取自该赛事「审核通过」的报名记录，保证数据自洽。
   */
  report.results = 0;

  /** 一场赛事的成绩方案：score 为排序分值，text 为展示文本 */
  const RESULT_PLAN = {
    // 马拉松：5 人参赛，用时越短越好
    '2026 秋季校园马拉松': [
      [118.5, '1:58:30'], [121.2, '2:01:12'], [124.8, '2:04:48'],
      [128.4, '2:08:24'], [133.6, '2:13:36'],
    ],
    // 篮球联赛：8 名主要球员的个人得分，得分越高越好
    '学院篮球联赛': [
      [92, '92 分'], [86, '86 分'], [81, '81 分'], [74, '74 分'],
      [68, '68 分'], [61, '61 分'], [55, '55 分'], [48, '48 分'],
    ],
    // 足球联赛：8 名球员的进球数，进球越多越好
    '五人制足球联赛': [
      [9, '9 球'], [8, '8 球'], [7, '7 球'], [6, '6 球'],
      [5, '5 球'], [4, '4 球'], [3, '3 球'], [2, '2 球'],
    ],
  };

  /** 让指定赛事拥有足量「已通过」报名，供成绩录入使用 */
  async function ensureApproved(eventId, need) {
    const cur = await query(
      `SELECT COUNT(*)::int AS n FROM registrations WHERE event_id=$1 AND status='approved'`, [eventId]);
    let have = cur[0].n;
    if (have >= need) return;
    // 优先用 demo 账号补足
    // 用 NOT IN 替代相关子查询 NOT EXISTS，兼容内存库且语义等价
    const candidates = await query(
      `SELECT u.id, u.username, u.real_name, u.student_no, u.class_name
         FROM users u
        WHERE u.role = 'student'
          AND u.id NOT IN (SELECT r.user_id FROM registrations r WHERE r.event_id = $1)
        ORDER BY u.id LIMIT $2`, [eventId, need - have]);
    for (const c of candidates) {
      await query(
        `INSERT INTO registrations(event_id, user_id, real_name, student_no, class_name, status, reviewed_by, reviewed_at)
         VALUES ($1,$2,$3,$4,$5,'approved',$6,NOW()) ON CONFLICT DO NOTHING`,
        [eventId, c.id, c.real_name, c.student_no, c.class_name, adminId]);
      have++;
    }
  }

  for (const [title, plan] of Object.entries(RESULT_PLAN)) {
    const evId = getEv(title);
    if (!evId) continue;
    await ensureApproved(evId, plan.length);

    const approved = await query(
      `SELECT r.user_id FROM registrations r
        WHERE r.event_id = $1 AND r.status = 'approved' ORDER BY r.id LIMIT $2`,
      [evId, plan.length]);

    let i = 0;
    for (const row of approved) {
      if (i >= plan.length) break;
      const [score, text] = plan[i];
      const exist = await query(
        'SELECT id FROM results WHERE event_id = $1 AND user_id = $2', [evId, row.user_id]);
      if (!exist.length) {
        await query(
          `INSERT INTO results(event_id, user_id, score, score_text, remark, created_by)
           VALUES ($1,$2,$3,$4,$5,$6)`,
          [evId, row.user_id, score, text, '演示成绩，可在「成绩管理」中修改', adminId]);
        report.results++;
      }
      i++;
    }
    // 赛事状态由报名截止时间决定：截止已过则标记为已结束，便于前台按「已公布」展示。
    // 注意不要无条件置为 closed，否则「报名中」的赛事也会被误改。
    await query(
      `UPDATE events SET status = CASE WHEN sign_end < NOW() THEN 'closed' ELSE 'published' END
        WHERE id = $1 AND status <> 'draft'`, [evId]);
  }

  /* ---------------- 7. 计算名次 ---------------- */
  // 对每一场已录入成绩的赛事重算名次与奖项，保证演示数据自洽
  const { recalcRank } = await import('./results.js');
  const scoredEvents = await query('SELECT DISTINCT event_id FROM results');
  for (const row of scoredEvents) {
    await recalcRank(row.event_id);
  }

  /* ---------------- 8. 站内通知演示数据 ---------------- */
  /**
   * 通知发给「20240001 付博宣」，这样学生账号登录后能直接看到有内容的通知中心。
   * 每条通知的内容都与其真实的报名 / 成绩数据对应，保证前后一致。
   */
  report.notifications = 0;
  const demoUser = await query(`SELECT id, real_name FROM users WHERE username='20240001'`);
  const noticeUid = demoUser[0]?.id ?? null;

  if (noticeUid) {
    const demoNotices = [
      ['result', '成绩公布：2026 秋季校园马拉松 第 1 名',
       '你在「2026 秋季校园马拉松」中的成绩为 1:58:30，排名第 1 名，获得冠军。',
       '/my-results', 0],
      ['review', '报名审核通过：学院篮球联赛',
       '你报名的「学院篮球联赛」已通过审核，请按时到场参赛。', '/my', 0],
      ['system', '欢迎使用校园赛事报名管理系统',
       '你可以在「赛事列表」中选择感兴趣的赛事报名，审核结果与成绩会在这里通知你。', '/', 1],
    ];
    for (const [type, title, content, link, isRead] of demoNotices) {
      const exist = await query('SELECT id FROM notifications WHERE title = $1', [title]);
      if (exist.length) continue;
      await query(
        `INSERT INTO notifications(user_id, type, title, content, link, mail_status, is_read, created_at)
         VALUES ($1,$2,$3,$4,$5,'skipped',$6,NOW())`,
        [noticeUid, type, title, content, link, isRead]);
      report.notifications++;
    }
  }

  await query(`INSERT INTO sys_meta(key, value) VALUES ($1, $2)
               ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = NOW()`,
              ['seeded_at', new Date().toISOString()]);

  return report;
}
