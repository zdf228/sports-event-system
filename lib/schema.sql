-- =====================================================================
--  校园赛事报名管理系统 —— 数据库初始化脚本（PostgreSQL / Neon）
--  说明：全部语句幂等，可重复执行，不会破坏已有数据。
-- =====================================================================

-- ---------------------------------------------------------------------
-- 0. 系统元信息表：记录结构版本、初始化时间，用于判断是否需要建表
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sys_meta (
  key         VARCHAR(64)  PRIMARY KEY,
  value       TEXT,
  updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------
-- 1. 用户表（统一存放学生与管理员，用 role 区分）
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
  id            SERIAL       PRIMARY KEY,
  username      VARCHAR(50)  NOT NULL UNIQUE,
  password_hash VARCHAR(120) NOT NULL,
  role          VARCHAR(10)  NOT NULL DEFAULT 'student'
                CHECK (role IN ('admin', 'student')),
  real_name     VARCHAR(50)  NOT NULL DEFAULT '',
  student_no    VARCHAR(20)  UNIQUE,
  class_name    VARCHAR(50),
  phone         VARCHAR(20),
  email         VARCHAR(120),                      -- 用于报名审核结果与成绩通知
  gender        VARCHAR(4),
  status        SMALLINT     NOT NULL DEFAULT 1,   -- 1 正常 / 0 禁用
  last_login_at TIMESTAMPTZ,
  created_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
  updated_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
COMMENT ON TABLE  users IS '用户表：管理员与参赛者共用';
COMMENT ON COLUMN users.role IS 'admin=赛事管理员, student=参赛学生';
COMMENT ON COLUMN users.status IS '账号状态：1=正常, 0=被禁用';

-- ---------------------------------------------------------------------
-- 2. 赛事分类表
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS categories (
  id      SERIAL      PRIMARY KEY,
  name    VARCHAR(30) NOT NULL UNIQUE,
  icon    VARCHAR(10),
  sort    INTEGER     NOT NULL DEFAULT 0,
  enabled SMALLINT    NOT NULL DEFAULT 1
);

-- ---------------------------------------------------------------------
-- 3. 赛事表（被管理的主数据，增删改查的核心对象）
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS events (
  id             SERIAL       PRIMARY KEY,
  title          VARCHAR(100) NOT NULL,
  category_id    INTEGER      REFERENCES categories(id) ON DELETE SET NULL,
  location       VARCHAR(100) NOT NULL DEFAULT '',
  event_time     TIMESTAMPTZ,                       -- 比赛开始时间
  sign_start     TIMESTAMPTZ  NOT NULL DEFAULT NOW(), -- 报名开放时间
  sign_end       TIMESTAMPTZ  NOT NULL,             -- 报名截止时间
  quota          INTEGER      NOT NULL DEFAULT 50 CHECK (quota >= 0),
  per_user_limit INTEGER      NOT NULL DEFAULT 1 CHECK (per_user_limit >= 1),
  fee            NUMERIC(8,2) NOT NULL DEFAULT 0,
  score_order    VARCHAR(6)   NOT NULL DEFAULT 'asc', -- asc=成绩越小越好（计时类）, desc=越大越好（距离类）
  description    TEXT,
  cover_emoji    VARCHAR(8)   DEFAULT '🏅',
  level          VARCHAR(20)  DEFAULT '校级',
  status         VARCHAR(10)  NOT NULL DEFAULT 'draft'
                 CHECK (status IN ('draft', 'published', 'closed')),
  created_by     INTEGER      REFERENCES users(id) ON DELETE SET NULL,
  created_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
  updated_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
COMMENT ON TABLE  events IS '赛事表：管理员增删改查的主数据';
COMMENT ON COLUMN events.status IS 'draft=草稿（不对外）, published=已发布（可报名）, closed=已结束';
CREATE INDEX IF NOT EXISTS idx_events_status   ON events(status);
CREATE INDEX IF NOT EXISTS idx_events_sign_end ON events(sign_end);

-- ---------------------------------------------------------------------
-- 4. 报名记录表（核心业务表，含审核状态机）
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS registrations (
  id          SERIAL       PRIMARY KEY,
  event_id    INTEGER      NOT NULL REFERENCES events(id) ON DELETE CASCADE,
  user_id     INTEGER      NOT NULL REFERENCES users(id)  ON DELETE CASCADE,
  real_name   VARCHAR(50)  NOT NULL,
  student_no  VARCHAR(20)  NOT NULL,
  class_name  VARCHAR(50),
  phone       VARCHAR(20),
  remark      TEXT,
  status      VARCHAR(12)  NOT NULL DEFAULT 'pending'
              CHECK (status IN ('pending', 'approved', 'rejected', 'cancelled')),
  review_note TEXT,
  reviewed_by INTEGER      REFERENCES users(id) ON DELETE SET NULL,
  reviewed_at TIMESTAMPTZ,
  created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
  updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
  CONSTRAINT uq_reg_event_user UNIQUE (event_id, user_id)
);
COMMENT ON TABLE  registrations IS '报名记录表';
COMMENT ON COLUMN registrations.status IS 'pending=待审核, approved=已通过, rejected=已驳回, cancelled=已取消';
CREATE INDEX IF NOT EXISTS idx_reg_status ON registrations(status);
CREATE INDEX IF NOT EXISTS idx_reg_user   ON registrations(user_id);

-- ---------------------------------------------------------------------
-- 5. 公告表
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS announcements (
  id         SERIAL       PRIMARY KEY,
  title      VARCHAR(120) NOT NULL,
  content    TEXT         NOT NULL,
  pinned     SMALLINT     NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------
-- 6. 操作审计日志表
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_logs (
  id         SERIAL       PRIMARY KEY,
  user_id    INTEGER      REFERENCES users(id) ON DELETE SET NULL,
  username   VARCHAR(50),
  action     VARCHAR(40)  NOT NULL,
  target     VARCHAR(80),
  detail     TEXT,
  ip         VARCHAR(60),
  created_at TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_log_created ON audit_logs(created_at DESC);

-- ---------------------------------------------------------------------
-- 7. 成绩表：管理员为「已通过审核」的报名录入比赛成绩，并据此生成排名
--    score 为数值成绩（跑步/游泳等按用时或得分填写），rank_no 为该赛事内的名次
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS results (
  id          SERIAL       PRIMARY KEY,
  event_id    INTEGER      NOT NULL REFERENCES events(id) ON DELETE CASCADE,
  user_id     INTEGER      NOT NULL REFERENCES users(id)  ON DELETE CASCADE,
  score       NUMERIC(10,3) NOT NULL DEFAULT 0,   -- 成绩数值，越小越好还是越大越好由 events.score_order 决定
  score_text  VARCHAR(40),                         -- 成绩展示文本，如 "2:08:31"、"13.5 秒"
  rank_no     INTEGER,                             -- 名次（按赛事内成绩排序后写入，1 为第一名）
  award       VARCHAR(20),                         -- 奖项：冠军/亚军/季军/优秀奖
  remark      TEXT,
  created_by  INTEGER      REFERENCES users(id) ON DELETE SET NULL,
  created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
  updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
  CONSTRAINT uq_result_event_user UNIQUE (event_id, user_id)
);
COMMENT ON TABLE  results IS '赛事成绩表：每条记录对应一位参赛者在一场赛事中的成绩';
COMMENT ON COLUMN results.score IS '数值成绩，用于排序；rank_no 由系统自动计算';
CREATE INDEX IF NOT EXISTS idx_result_event ON results(event_id);
CREATE INDEX IF NOT EXISTS idx_result_user  ON results(user_id);

-- ---------------------------------------------------------------------
-- 8. 邮件通知表：审核结果、成绩公布的站内通知 + 邮件发送状态
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS notifications (
  id          SERIAL       PRIMARY KEY,
  user_id     INTEGER      NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  type        VARCHAR(20)  NOT NULL DEFAULT 'system'
              CHECK (type IN ('review', 'result', 'system')),
  title       VARCHAR(120) NOT NULL,
  content     TEXT         NOT NULL,
  link        VARCHAR(200),                        -- 点击通知后跳转的站内地址
  to_email    VARCHAR(120),                        -- 收件邮箱（可为空，为空则仅站内通知）
  mail_status VARCHAR(12)  NOT NULL DEFAULT 'queued'
              CHECK (mail_status IN ('queued', 'sent', 'failed', 'skipped')),
  mail_error  VARCHAR(300),
  is_read     SMALLINT     NOT NULL DEFAULT 0,
  sent_at     TIMESTAMPTZ,
  created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
COMMENT ON TABLE  notifications IS '站内通知与邮件发送记录';
COMMENT ON COLUMN notifications.mail_status IS 'queued=待发送, sent=已发送, failed=失败, skipped=未配置邮箱';
CREATE INDEX IF NOT EXISTS idx_noti_user   ON notifications(user_id);
CREATE INDEX IF NOT EXISTS idx_noti_status ON notifications(mail_status);

INSERT INTO sys_meta(key, value) VALUES ('schema_version', '1.1.0')
  ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = NOW();
