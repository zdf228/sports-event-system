/**
 * api/setup.js —— 系统初始化（首次访问时自动建表 + 灌入演示数据）
 *   GET  /api/setup?action=status   查看数据库连通性与表是否就绪
 *   POST /api/setup?action=init     建表并初始化演示数据（幂等，可重复调用）
 *   POST /api/setup?action=reset    危险：清空业务数据后重新初始化
 *
 * 部署到 Vercel 后第一次打开网站会自动调用 init，因此无需任何手工操作
 * 即可看到完整数据；这也是满足「数据库内容需要初始化」要求的关键实现。
 */
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { getQuery, withHandler, bad } from '../lib/http.js';
import { query, isSchemaReady, healthCheck, applySchema } from '../lib/db.js';
import { seedDatabase } from '../lib/seed.js';
import { requireAdmin, getCurrentUser } from '../lib/auth.js';
// 把建表脚本作为字符串内联进来：Serverless 打包（esbuild）不会带上 .sql 文件，
// 用 import 让构建器把它作为模块依赖处理，保证线上也能拿到完整 DDL。
import SCHEMA_SQL from '../lib/schema.sql.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SCHEMA_PATH = path.join(__dirname, '..', 'lib', 'schema.sql');

/**
 * 读取建表脚本。
 * 优先用内联的 SCHEMA_SQL（Serverless 打包后仍可用）；
 * 本地开发时如果存在实体文件，则以文件内容为准（方便边改边测）。
 */
async function readSchema() {
  try {
    const fromFile = await readFile(SCHEMA_PATH, 'utf8');
    if (fromFile && fromFile.trim()) return fromFile;
  } catch { /* 打包环境下文件不存在，走内联字符串 */ }
  return SCHEMA_SQL;
}

/**
 * 数据库状态诊断。
 * 返回驱动名、连接串来源、初始化错误与建表状态，
 * 便于在部署后一眼看出「变量没注入」「驱动加载失败」还是「表没建」。
 */
async function status() {
  const health = await healthCheck();
  let ready = false;
  let schemaError = null;
  try {
    ready = await isSchemaReady();
  } catch (e) {
    schemaError = e.message;
  }
  return {
    health,
    schemaReady: ready,
    schemaError,
    env: {
      hasDatabaseUrl: Boolean(process.env.DATABASE_URL),
      hasNetlifyDatabaseUrl: Boolean(process.env.NETLIFY_DATABASE_URL),
      hasPostgresUrl: Boolean(process.env.POSTGRES_URL),
      hasJwtSecret: Boolean(process.env.JWT_SECRET),
      nodeVersion: process.version,
    },
  };
}

async function init(req) {
  const url = new URL(req.url, 'http://localhost');
  const force = url.searchParams.get('force') === '1';
  // 已建表时，只有管理员能触发「重新灌数据」，避免被匿名调用
  if (await isSchemaReady()) {
    const me = await getCurrentUser(req);
    if (!me || me.role !== 'admin') {
      return { already: true, message: '数据库已初始化' };
    }
    if (!force) {
      // 结构已就绪时，仍执行一次幂等建表，用于补齐后续版本新增的表 / 字段
      const sql2 = await readSchema();
      const n2 = await applySchema(sql2);
      return { already: true, statements: n2, message: `表结构已是最新（执行了 ${n2} 条幂等语句）` };
    }
  }

  const sql = await readSchema();
  // 逐条执行 DDL（去掉注释与空语句），兼容 Neon HTTP 驱动不支持多语句的约束
  const count = await applySchema(sql);

  const report = await seedDatabase();
  return { initialized: true, statements: count, report, message: '初始化完成' };
}

async function reset(req) {
  const admin = await requireAdmin(req);
  if (!admin) throw bad('需要管理员权限');
  await query('TRUNCATE registrations, events, categories, announcements, audit_logs RESTART IDENTITY CASCADE');
  await query(`DELETE FROM users WHERE role <> 'admin'`);
  const report = await seedDatabase();
  return { reset: true, report, message: '数据已重置为演示初始状态' };
}

export default withHandler(async (req, res) => {
  const action = getQuery(req).action || 'status';
  if (req.method === 'GET') {
    if (action === 'status') return await status();
    if (action === 'init') return await init(req);
    throw bad('未知操作');
  }
  if (req.method === 'POST') {
    if (action === 'init') return await init(req);
    if (action === 'reset') return await reset(req);
    throw bad('未知操作');
  }
  throw bad('不支持的方法');
}, ['GET', 'POST']);
