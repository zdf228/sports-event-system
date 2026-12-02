/**
 * lib/db.js —— 数据访问层（Model 层的基础设施）
 *
 * 设计要点：
 * 1. 环境自适应：线上 Vercel 使用 @neondatabase/serverless（HTTP 驱动，连接池由 Neon 托管）；
 *    本地开发使用 postgres 驱动连接本地 PostgreSQL，二者对外暴露同一个 query() 接口，
 *    因此上层 DAO 与 API（Controller）代码完全无需修改即可在两种环境下运行。
 * 2. 统一使用参数化查询（$1, $2 ...），从根本上杜绝 SQL 注入。
 * 3. 提供事务封装 withTransaction()，用于「报名」这类多表写入的一致性保证。
 */

import { neon } from '@neondatabase/serverless';

/**
 * 数据库连接串来源，按优先级依次尝试：
 *   1) DATABASE_URL            —— 通用 / Vercel 手动配置
 *   2) NETLIFY_DATABASE_URL    —— Netlify DB（内置 Neon）自动注入
 *   3) POSTGRES_URL            —— 部分 Neon / Vercel 集成使用的别名
 * 这样同一份代码在 Vercel、Netlify 与本地都能直接运行，无需改环境变量名。
 */
const CONN =
  process.env.DATABASE_URL ||
  process.env.NETLIFY_DATABASE_URL ||
  process.env.POSTGRES_URL ||
  '';

/** 是否使用 Neon 的 Serverless HTTP 驱动（Vercel / Netlify DB 线上环境） */
const USE_NEON_HTTP = CONN.includes('neon.tech');
/** 本地离线演示模式：aggregate=local 时启用内存数据库 pg-mem */
const USE_MEMORY = !CONN || CONN.startsWith('memory:');

let neonSql = null;      // Neon HTTP 驱动实例
let pgPool = null;       // 本地 postgres 驱动实例
let memPool = null;      // pg-mem 内存库实例

/* ------------------------------------------------------------------ *
 * 驱动初始化
 * ------------------------------------------------------------------ */

if (USE_MEMORY) {
  // 内存模式：用于没有数据库服务器的离线演示与自动化测试
  const { newDb } = await import('pg-mem');
  const db = newDb({ autoCreateForeignKeyIndices: true });
  db.public.registerFunction({ name: 'version', returns: 'text', implementation: () => 'pg-mem 16.0 (local demo)' });
  db.public.registerFunction({ name: 'current_database', returns: 'text', implementation: () => 'sports_event' });
  memPool = { raw: db, pg: db.adapters.createPg() };
  const pgClient = new memPool.pg.Pool();
  globalThis.__MEM_POOL__ = pgClient;
} else if (USE_NEON_HTTP) {
  neonSql = neon(CONN);
} else {
  const { default: postgres } = await import('postgres');
  pgPool = postgres(CONN, {
    max: 5,               // 本地/传统连接的连接池上限
    idle_timeout: 20,
    onnotice: () => {},   // 屏蔽 NOTICE 噪声
  });
}

/**
 * 把 pg 风格占位符（$1、$2）转换为 postgres.js 的模板占位符。
 * postgres.js 原生支持 `sql.unsafe(text, params)`，此处直接复用其参数绑定能力，
 * 保持与 Neon 驱动一致的调用签名。
 */
function pgQuery(text, params = []) {
  return pgPool.unsafe(text, params);
}

/* ------------------------------------------------------------------ *
 * 对外查询接口
 * ------------------------------------------------------------------ */

/**
 * 执行一条 SQL，返回结果行数组。
 * @param {string} text 含 $1、$2… 占位符的 SQL 语句
 * @param {any[]} params 参数数组（严格按顺序绑定）
 * @returns {Promise<any[]>}
 */
export async function query(text, params = []) {
  if (neonSql) {
    // Neon HTTP 驱动：neon() 返回 Promise，参数通过模板自动绑定
    return await neonSql.query(text, params);
  }
  if (memPool) {
    // 内存库：与 pg 驱动相同的 { rows } 结构
    const r = await globalThis.__MEM_POOL__.query(text, params);
    return r.rows;
  }
  if (pgPool) {
    return await pgQuery(text, params);
  }
  throw new Error('DATABASE_URL 未配置，无法连接数据库');
}

/** 查询单行，无结果返回 null */
export async function queryOne(text, params = []) {
  const rows = await query(text, params);
  return rows.length ? rows[0] : null;
}

/**
 * 在事务中执行一组操作。
 * Neon HTTP 驱动不支持长连接事务，因此采用「原子 SQL」+ 「CTE 单语句」策略；
 * 本地 postgres 驱动则使用原生 BEGIN / COMMIT。
 *
 * @param {(tq: (text: string, params?: any[]) => Promise<any[]>) => Promise<any>} fn
 */
export async function withTransaction(fn) {
  if (memPool) {
    return await fn(query);
  }
  if (pgPool) {
    return await pgPool.begin(async (tx) => {
      return await fn((text, params = []) => tx.unsafe(text, params));
    });
  }
  // Neon：退化为直接执行（我们的业务 SQL 已用单条 CTE 保证原子性）
  return await fn(query);
}

/** 健康检查：返回数据库连通性与服务器时间，用于首页状态角标 */
export async function healthCheck() {
  try {
    const row = await queryOne('SELECT NOW() AS now, version() AS ver');
    return {
      ok: true,
      driver: neonSql ? 'neon-http' : memPool ? 'pg-mem(内存演示)' : 'postgres',
      now: row?.now ?? null,
      version: String(row?.ver || '').split(',')[0],
    };
  } catch (e) {
    return { ok: false, driver: neonSql ? 'neon-http' : memPool ? 'pg-mem' : 'postgres', error: e.message };
  }
}

/** 判断某张表在 public schema 下是否已存在 */
export async function tableExists(name) {
  try {
    const row = await queryOne(
      `SELECT table_name FROM information_schema.tables
        WHERE table_name = $1 AND table_schema = 'public'`, [name]);
    return Boolean(row);
  } catch {
    return false;
  }
}

/** 表结构是否就绪：核心表齐全才认为已初始化（新增 results / notifications 后也能识别旧库） */
export async function isSchemaReady() {
  const required = ['users', 'events', 'registrations', 'results', 'notifications'];
  for (const t of required) {
    if (!(await tableExists(t))) return false;
  }
  return true;
}

/**
 * 执行建表脚本（幂等，可重复调用）。
 * 供 api/setup.js 与本地开发服务器共用；语句按分号切分后逐条执行，
 * 以兼容 Neon HTTP 驱动不支持多语句请求的限制。
 */
export async function applySchema(sqlText) {
  const statements = sqlText
    .split(/;\s*(?:\r?\n|$)/)
    .map((s) => s.replace(/^\s*--.*$/gm, '').trim())
    .filter(Boolean);
  for (const stmt of statements) {
    await query(stmt);
  }
  return statements.length;
}

export default { query, queryOne, withTransaction, healthCheck, isSchemaReady, tableExists, applySchema };
