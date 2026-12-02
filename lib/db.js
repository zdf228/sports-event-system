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
 *
 * 注意：这里必须做「失败兜底」。
 * 早期版本在未配置连接串时会去加载 pg-mem（devDependency），
 * 生产环境不安装 devDependencies，导致顶层 await import 抛错、
 * 整个 db.js 模块加载失败，所有接口都返回 500。
 * 因此：
 *   1) 有连接串 → 用 Neon / postgres 驱动；
 *   2) 无连接串且能加载 pg-mem → 内存模式（本地开发）；
 *   3) 无连接串且加载不到 pg-mem → 记录错误，查询时给出明确提示，
 *      而不是让整个模块崩溃。
 * ------------------------------------------------------------------ */

let initError = null;

if (USE_MEMORY) {
  try {
    const { newDb } = await import('pg-mem');
    const db = newDb({ autoCreateForeignKeyIndices: true });
    db.public.registerFunction({ name: 'version', returns: 'text', implementation: () => 'pg-mem 16.0 (local demo)' });
    db.public.registerFunction({ name: 'current_database', returns: 'text', implementation: () => 'sports_event' });
    memPool = { raw: db, pg: db.adapters.createPg() };
    globalThis.__MEM_POOL__ = new memPool.pg.Pool();
  } catch (e) {
    // 生产环境没装 pg-mem 会走到这里：不要让模块崩溃
    initError = `数据库未配置且无法加载内存库（${e.message}）。请在环境变量中设置 DATABASE_URL 或 NETLIFY_DATABASE_URL。`;
    console.error('[db]', initError);
  }
} else if (USE_NEON_HTTP) {
  neonSql = neon(CONN);
} else {
  try {
    const { default: postgres } = await import('postgres');
    pgPool = postgres(CONN, {
      max: 5,               // 本地/传统连接的连接池上限
      idle_timeout: 20,
      onnotice: () => {},   // 屏蔽 NOTICE 噪声
    });
  } catch (e) {
    initError = `无法加载 postgres 驱动：${e.message}`;
    console.error('[db]', initError);
  }
}

/** 当前使用的驱动名，供健康检查与调试接口使用 */
export function driverName() {
  if (neonSql) return 'neon-http';
  if (pgPool) return 'postgres';
  if (memPool) return 'pg-mem(内存演示)';
  return 'none';
}

/** 初始化错误（若有），供 /api/setup?action=status 暴露给运维排查 */
export function getInitError() {
  return initError;
}

/** 连接串来源（隐藏敏感部分），用于判断变量是否注入成功 */
export function connSource() {
  if (process.env.DATABASE_URL) return 'DATABASE_URL';
  if (process.env.NETLIFY_DATABASE_URL) return 'NETLIFY_DATABASE_URL';
  if (process.env.POSTGRES_URL) return 'POSTGRES_URL';
  return '未设置';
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
  // 走到这里说明数据库完全不可用：给出可操作的提示，而不是模糊的内部错误
  throw new Error(initError || '数据库未配置：请在环境变量中设置 DATABASE_URL 或 NETLIFY_DATABASE_URL');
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
  // 先报告驱动与连接串来源，便于线上快速定位「变量没注入」这类问题
  const base = {
    driver: driverName(),
    connSource: connSource(),
    initError,
  };
  if (!neonSql && !pgPool && !memPool) {
    return { ok: false, ...base, error: initError || '数据库驱动未初始化' };
  }
  try {
    const row = await queryOne('SELECT NOW() AS now, version() AS ver');
    return {
      ok: true,
      ...base,
      now: row?.now ?? null,
      version: String(row?.ver || '').split(',')[0],
    };
  } catch (e) {
    return { ok: false, ...base, error: e.message };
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
