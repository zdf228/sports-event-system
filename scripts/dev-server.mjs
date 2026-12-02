/**
 * scripts/dev-server.mjs —— 本地开发服务器
 * 作用：在没有 Vercel CLI 的情况下，用 Node 原生 http 模块模拟
 *       Vercel 的 /api/* 与 /public 静态资源路由，行为与线上保持一致。
 * 用法：node scripts/dev-server.mjs  （默认 http://127.0.0.1:3000）
 *
 * 数据库选择：
 *   - .env.local 中配置了真实 DATABASE_URL（本地 PostgreSQL / Neon）→ 连真实库
 *   - 未配置 → 自动落回 pg-mem 内存库（离线演示 / 课堂展示均可直接跑）
 */
import http from 'node:http';
import { readFile, stat } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(__dirname, '..');
const PUBLIC = path.join(ROOT, 'public');
const PORT = Number(process.env.PORT || 3000);

await loadEnv(path.join(ROOT, '.env.local'));

async function loadEnv(file) {
  try {
    const raw = await readFile(file, 'utf8');
    for (const line of raw.split(/\r?\n/)) {
      if (/^\s*#/.test(line)) continue;
      const m = line.match(/^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$/i);
      if (m && !process.env[m[1]]) process.env[m[1]] = m[2].replace(/^["']|["']$/g, '');
    }
    console.log('[env] 已加载 .env.local');
  } catch { /* 无 env 文件则忽略 */ }
}

/* 等待 database 模块可用的初始化脚本 */
const { query, healthCheck, isSchemaReady, applySchema } = await import('../lib/db.js');
const { seedDatabase } = await import('../lib/seed.js');
const health = await healthCheck();
console.log(`[db] 驱动 ${health.driver} · 连通 ${health.ok ? '成功' : '失败'}`);
if (!(await isSchemaReady())) {
  const sql = await readFile(path.join(ROOT, 'lib', 'schema.sql'), 'utf8');
  const n = await applySchema(sql);
  const rep = await seedDatabase();
  console.log(`[db] 首次启动，已执行 ${n} 条建表语句并灌入演示数据:`, rep);
} else {
  // 表已存在时也执行一次幂等建表，用于结构升级（新增表 / 字段）
  const sql = await readFile(path.join(ROOT, 'lib', 'schema.sql'), 'utf8');
  await applySchema(sql);
  console.log('[db] 表结构已是最新');
}

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.ico': 'image/x-icon',
  '.woff2': 'font/woff2',
};

const PRETTY = {
  '/': '/pages/index.html',
  '/login': '/pages/login.html',
  '/register': '/pages/register.html',
  '/events': '/pages/index.html',
  '/event': '/pages/event.html',
  '/my': '/pages/my.html',
  '/my-results': '/pages/my-results.html',
  '/results': '/pages/results.html',
  '/notifications': '/pages/notifications.html',
  '/profile': '/pages/profile.html',
  '/about': '/pages/about.html',
  '/admin': '/pages/admin.html',
  '/admin/events': '/pages/admin-events.html',
  '/admin/registrations': '/pages/admin-registrations.html',
  '/admin/results': '/pages/admin-results.html',
  '/admin/users': '/pages/admin-users.html',
  '/admin/notifications': '/pages/admin-notifications.html',
};

async function serveStatic(req, res) {
  let pathname = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (PRETTY[pathname]) pathname = PRETTY[pathname];

  let file = path.join(PUBLIC, pathname);
  if (!file.startsWith(PUBLIC)) {
    res.writeHead(403).end('Forbidden');
    return;
  }
  try {
    const s = await stat(file);
    if (s.isDirectory()) file = path.join(file, 'index.html');
    const data = await readFile(file);
    res.writeHead(200, {
      'Content-Type': MIME[path.extname(file).toLowerCase()] || 'application/octet-stream',
      'Cache-Control': 'no-store',
    });
    res.end(data);
  } catch {
    res.writeHead(404, { 'Content-Type': 'text/html; charset=utf-8' });
    res.end(`<h1>404 页面不存在</h1><p><a href="/">返回首页</a></p>`);
  }
}

async function handleApi(req, res) {
  const name = new URL(req.url, 'http://x').pathname.replace(/^\/api\//, '').replace(/\/$/, '');
  const file = path.join(ROOT, 'api', `${name}.js`);
  try {
    await stat(file);
  } catch {
    res.writeHead(404, { 'Content-Type': 'application/json; charset=utf-8' });
    return res.end(JSON.stringify({ success: false, message: '接口不存在' }));
  }
  if (['POST', 'PUT', 'PATCH'].includes(req.method)) {
    const chunks = [];
    for await (const c of req) chunks.push(c);
    const raw = Buffer.concat(chunks).toString('utf8');
    try { req.body = raw ? JSON.parse(raw) : {}; } catch { req.body = {}; }
  }
  const mod = await import(pathToFileURL(file).href);
  await mod.default(req, res);
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://x');
  const t0 = Date.now();
  res.on('finish', () => {
    console.log(`${req.method} ${url.pathname}${url.search} → ${res.statusCode} (${Date.now() - t0}ms)`);
  });
  try {
    if (url.pathname.startsWith('/api/')) await handleApi(req, res);
    else await serveStatic(req, res);
  } catch (e) {
    console.error(e);
    if (!res.headersSent) res.writeHead(500);
    res.end(JSON.stringify({ success: false, message: e.message }));
  }
});

server.listen(PORT, '127.0.0.1', () => {
  console.log(`\n  校园赛事报名管理系统 · 本地开发服务器`);
  console.log(`  ➜ 本地地址:  http://127.0.0.1:${PORT}`);
  console.log(`  ➜ 管理后台:  http://127.0.0.1:${PORT}/admin`);
  console.log(`  ➜ 数据库:    ${process.env.DATABASE_URL ? '真实数据库' : 'pg-mem 内存演示模式'}\n`);
});
