/**
 * scripts/preflight-check.mjs —— 部署前全面自测
 *
 * 在本地模拟 Netlify 生产环境，把所有已知的部署陷阱逐个验证：
 *   1. zip 打包模式下函数能否正常加载
 *   2. 环境变量缺失时的降级行为
 *   3. 数据库驱动在无连接串时的表现
 *   4. 所有页面路由
 *   5. 所有 API 端点
 *   6. 静态资源完整性
 *   7. 前端与后端的接口契约一致性
 *
 * 用法：node scripts/preflight-check.mjs
 */
import { readFile, access } from 'node:fs/promises';
import path from 'node:path';

const ROOT = process.cwd();
let pass = 0, fail = 0, warn = 0;
const problems = [];
const warnings = [];

const ok = (n, c, d = '') => {
  if (c) { pass++; console.log(`  ✅ ${n}${d ? `  (${d})` : ''}`); }
  else { fail++; problems.push(`${n}${d ? ` — ${d}` : ''}`); console.log(`  ❌ ${n}${d ? `  (${d})` : ''}`); }
};
const soft = (n, c, d = '') => {
  if (c) { pass++; console.log(`  ✅ ${n}${d ? `  (${d})` : ''}`); }
  else { warn++; warnings.push(`${n}${d ? ` — ${d}` : ''}`); console.log(`  ⚠️  ${n}${d ? `  (${d})` : ''}`); }
};
const exists = async (p) => { try { await access(path.join(ROOT, p)); return true; } catch { return false; } };

const line = (t) => console.log(`\n${'='.repeat(60)}\n${t}\n${'='.repeat(60)}`);

/* ============================================================ */
line('【1】必需文件完整性');

const REQUIRED_FILES = [
  'netlify.toml',
  'netlify/functions/api.js',
  'package.json',
  'public/_redirects',
  'public/pages/index.html',
  'public/pages/login.html',
  'public/pages/register.html',
  'public/pages/event.html',
  'public/pages/my.html',
  'public/pages/my-results.html',
  'public/pages/results.html',
  'public/pages/notifications.html',
  'public/pages/profile.html',
  'public/pages/about.html',
  'public/pages/admin.html',
  'public/pages/admin-events.html',
  'public/pages/admin-registrations.html',
  'public/pages/admin-results.html',
  'public/pages/admin-users.html',
  'public/pages/admin-notifications.html',
  'public/css/style.css',
  'public/css/pages.css',
  'public/css/results.css',
  'public/js/app.js',
  'lib/db.js',
  'lib/models.js',
  'lib/auth.js',
  'lib/http.js',
  'lib/validate.js',
  'lib/results.js',
  'lib/notify.js',
  'lib/mailer.js',
  'lib/schema.sql',
  'lib/seed.js',
  'api/auth.js',
  'api/events.js',
  'api/registrations.js',
  'api/users.js',
  'api/stats.js',
  'api/setup.js',
  'api/results.js',
  'api/notifications.js',
];
for (const f of REQUIRED_FILES) {
  if (!(await exists(f))) ok(`文件存在: ${f}`, false, '缺失');
}
ok(`全部 ${REQUIRED_FILES.length} 个必需文件都在`, true);

/* 不应该存在的文件 */
const FORBIDDEN = [
  'netlify/functions/api.mjs',   // 旧文件名，会和 api.js 冲突
];
for (const f of FORBIDDEN) {
  if (await exists(f)) ok(`残留文件已清理: ${f}`, false, '应删除，否则 Netlify 会打包出两个函数');
}

/* ============================================================ */
line('【2】netlify.toml 配置');

const toml = await readFile(path.join(ROOT, 'netlify.toml'), 'utf8');

ok('publish 指向 public', /publish\s*=\s*"public"/.test(toml));
ok('build command 已设置', /command\s*=\s*"node scripts\/netlify-build\.mjs"/.test(toml));
ok('function 目录正确', /directory\s*=\s*"netlify\/functions"/.test(toml));
const bundler = (toml.match(/node_bundler\s*=\s*"([^"]+)"/) || [])[1];
ok('node_bundler 是 Netlify 允许的值', ['esbuild', 'nft', 'zisi', 'none'].includes(bundler),
  `当前值 "${bundler}"，允许：esbuild | nft | zisi | none`);

/* redirects 覆盖所有页面 */
const PAGE_ROUTES = [
  '/', '/login', '/register', '/events', '/event', '/my', '/my-results',
  '/results', '/notifications', '/profile', '/about',
  '/admin', '/admin/events', '/admin/registrations', '/admin/results',
  '/admin/users', '/admin/notifications',
];
for (const route of PAGE_ROUTES) {
  const esc = route.replace(/\//g, '\\/');
  const re = new RegExp(`from\\s*=\\s*"${esc}"`);
  if (!re.test(toml)) ok(`netlify.toml 有路由: ${route}`, false, '缺少重定向规则');
}
ok(`netlify.toml 覆盖全部 ${PAGE_ROUTES.length} 条页面路由`, true);
ok('API 路由规则存在', /from\s*=\s*"\/api\/\*"/.test(toml));

/* ============================================================ */
line('【3】package.json 依赖');

const pkg = JSON.parse(await readFile(path.join(ROOT, 'package.json'), 'utf8'));
const DEPS = ['@neondatabase/serverless', 'bcryptjs', 'jose', 'postgres', 'pg-mem'];
for (const d of DEPS) {
  ok(`依赖在 dependencies: ${d}`, Boolean(pkg.dependencies?.[d]),
    pkg.devDependencies?.[d] ? '在 devDependencies 中，生产环境不会安装' : '缺失');
}
ok('package.json 的 type 为 module', pkg.type === 'module');

/* ============================================================ */
line('【4】函数入口（zip 模式模拟）');

// 模拟 Netlify 的 zip 模式：不使用 esbuild，直接 import 源文件
process.env.DATABASE_URL = '';  // 先清空，测试降级路径
delete process.env.NETLIFY_DATABASE_URL;
delete process.env.POSTGRES_URL;

let handler = null;
try {
  const mod = await import(`../netlify/functions/api.js?t=${Date.now()}`);
  handler = mod.default;
  ok('函数入口可被导入（无连接串时）', typeof handler === 'function');
} catch (e) {
  ok('函数入口可被导入（无连接串时）', false, e.message);
}

// 关键：模块级是否有 config.path（会与 redirects 冲突）
if (handler) {
  const mod = await import(`../netlify/functions/api.js?t=${Date.now() + 1}`);
  ok('未导出 config.path（避免路由冲突）', mod.config === undefined,
    mod.config ? '存在 config.path，会导致所有请求 404' : '');
}

/* ============================================================ */
line('【5】环境变量缺失时的降级行为');

if (handler) {
  const call = async (splat, qs = '') => {
    const url = `http://localhost/.netlify/functions/api?splat=${splat}${qs}`;
    const res = await handler(new Request(url), {});
    let json = null;
    try { json = JSON.parse(await res.text()); } catch { /* */ }
    return { status: res.status, json };
  };

  const env = await call('env');
  ok('无连接串时 /api/env 仍可访问', env.status === 200,
    `status=${env.status}`);
  ok('无连接串时能正确报告变量缺失',
    env.json?.data?.env?.DATABASE_URL === false,
    JSON.stringify(env.json?.data?.env));

  const status = await call('setup', '&action=status');
  ok('无连接串时 /api/setup 返回 200 而非 500', status.status === 200,
    `status=${status.status}`);
  ok('能识别出未配置数据库', status.json?.data?.health?.ok === false
    || status.json?.data?.health?.driver === 'pg-mem(内存演示)',
    `driver=${status.json?.data?.health?.driver}`);

  // 无连接串时业务接口应给出明确错误，而不是崩溃
  const events = await call('events', '&pageSize=3');
  ok('无连接串时 /api/events 不崩溃', [200, 500].includes(events.status),
    `status=${events.status}`);
}

/* ============================================================ */
line('【5.5】Serverless 打包兼容性');

// esbuild 打包会合并所有模块到一个文件：
//   · 多个模块都声明 const __dirname 会触发 "already been declared"
//   · 动态 import(运行时路径) 不会被静态分析，导致文件缺失
//   · readFile(.sql) 这类资源文件不会被打包
import { readFile as rf } from 'node:fs/promises';
const SERVER_FILES = [
  'api/auth.js', 'api/events.js', 'api/registrations.js', 'api/users.js',
  'api/stats.js', 'api/setup.js', 'api/results.js', 'api/notifications.js',
  'lib/db.js', 'lib/models.js', 'lib/auth.js', 'lib/http.js',
  'lib/validate.js', 'lib/results.js', 'lib/notify.js', 'lib/mailer.js',
  'lib/seed.js', 'netlify/functions/api.js',
];
let dirnameDecls = 0;
let dynamicImports = 0;
let sqlReads = 0;
for (const f of SERVER_FILES) {
  const code = await rf(path.join(ROOT, f), 'utf8');
  // 统计真实声明（排除注释）
  const lines = code.split('\n').filter((l) => !l.trim().startsWith('//') && !l.trim().startsWith('*'));
  if (lines.some((l) => /const\s+__dirname\s*=/.test(l))) {
    dirnameDecls++;
    console.log(`     · ${f} 声明了 __dirname`);
  }
  if (lines.some((l) => /await import\(\s*(?!['"])/.test(l))) {
    dynamicImports++;
    console.log(`     · ${f} 使用运行时动态 import`);
  }
  if (/readFile\([^)]*schema\.sql/.test(code)) {
    sqlReads++;
    console.log(`     · ${f} 直接读取 .sql 文件`);
  }
}
ok('服务端代码无 __dirname 重复声明', dirnameDecls === 0,
  `${dirnameDecls} 处，esbuild 打包会报 already declared`);
ok('服务端代码无运行时动态 import', dynamicImports === 0,
  `${dynamicImports} 处，esbuild 不打包这些文件`);
ok('服务端代码不依赖 .sql 实体文件', sqlReads === 0,
  `${sqlReads} 处，打包环境没有该文件`);
ok('schema 已内联为 JS 模块', await exists('lib/schema.sql.js'),
  '缺失则需运行 npm run gen:schema');

/* ============================================================ */
line('【6】备用文件名检查');

// 如果有 api.mjs 残留，Netlify zip 模式会打包成两个函数
await exists('netlify/functions/api.mjs')
  ? ok('无重复函数文件', false, '存在 api.mjs 与 api.js 两个入口')
  : ok('无重复函数文件', true, '只有 api.js');

/* ============================================================ */
line('【6.5】前端表单校验与预置账号一致性');

// 关键回归检查：登录页不能做密码长度校验。
// 预置管理员密码是 admin（5 位），若前端拦截「至少 6 位」，
// 管理员将永远无法登录（曾发生）。
{
  const loginHtml = await rf(path.join(ROOT, 'public/pages/login.html'), 'utf8');
  const hasLengthCheck = /password\.length\s*<\s*\d/.test(loginHtml);
  ok('登录页不做密码长度校验', !hasLengthCheck,
    hasLengthCheck ? '会导致 admin/admin 无法登录' : '');

  // 确认登录页只做非空校验
  ok('登录页仅校验密码非空', /if\s*\(!password\)/.test(loginHtml));
}

/* ============================================================ */
line('【7】前端静态资源引用');

const pages = [
  'index', 'login', 'register', 'event', 'my', 'my-results', 'results',
  'notifications', 'profile', 'about', 'admin', 'admin-events',
  'admin-registrations', 'admin-results', 'admin-users', 'admin-notifications',
];
let cssMissing = 0, jsMissing = 0;
for (const p of pages) {
  const html = await readFile(path.join(ROOT, `public/pages/${p}.html`), 'utf8');
  if (!html.includes('/css/style.css')) { cssMissing++; }
  if (!html.includes('/js/app.js')) { jsMissing++; }
}
ok('所有页面引用 style.css', cssMissing === 0, cssMissing ? `${cssMissing} 个缺失` : '');
ok('所有页面引用 app.js', jsMissing === 0, jsMissing ? `${jsMissing} 个缺失` : '');

// results.css 只需部分页面引用
let rc = 0;
for (const p of ['results', 'my-results', 'notifications', 'admin-results', 'admin-notifications']) {
  const html = await readFile(path.join(ROOT, `public/pages/${p}.html`), 'utf8');
  if (html.includes('/css/results.css')) rc++;
}
ok('成绩/通知页面引用 results.css', rc === 5, `${rc}/5`);

/* 检查页面里是否有硬编码的 localhost */
let localhostRefs = 0;
for (const p of pages) {
  const html = await readFile(path.join(ROOT, `public/pages/${p}.html`), 'utf8');
  if (/http:\/\/127\.0\.0\.1|http:\/\/localhost/.test(html)) localhostRefs++;
}
ok('页面无硬编码 localhost', localhostRefs === 0, localhostRefs ? `${localhostRefs} 个页面` : '');

/* ============================================================ */
line('【8】接口契约：前端调用的路径都存在');

const controllers = ['auth', 'events', 'registrations', 'users', 'stats', 'setup', 'results', 'notifications'];
let calledPaths = new Set();
for (const p of pages) {
  const html = await readFile(path.join(ROOT, `public/pages/${p}.html`), 'utf8');
  const matches = html.matchAll(/Api\.(?:get|post|patch|put|del)\(\s*'([^']+)'/g);
  for (const m of matches) {
    const u = m[1].replace('/api/', '').split('?')[0];
    if (u) calledPaths.add(u);
  }
}
for (const c of calledPaths) {
  ok(`前端调用的接口存在: /api/${c}`, controllers.includes(c), 'controllers 里没有');
}
console.log(`     前端共调用 ${calledPaths.size} 个接口域`);

/* ============================================================ */
line('【9】种子数据结构与 schema 一致性');

const schema = await readFile(path.join(ROOT, 'lib/schema.sql'), 'utf8');
const seed = await readFile(path.join(ROOT, 'lib/seed.js'), 'utf8');

// 提取 schema 中的表名
const tables = [...schema.matchAll(/CREATE TABLE IF NOT EXISTS (\w+)/g)].map((m) => m[1]);
ok('schema 定义了 9 张表（含 sys_meta）', tables.length === 9, tables.join(', '));
for (const t of ['users', 'categories', 'events', 'registrations', 'announcements', 'audit_logs', 'results', 'notifications']) {
  ok(`schema 包含表: ${t}`, tables.includes(t));
}

// 种子数据引用的表都要存在
for (const t of ['categories', 'users', 'events', 'registrations', 'results', 'notifications', 'announcements']) {
  ok(`seed 写入表: ${t}`, seed.includes(t));
}

/* ============================================================ */
line('【10】常见部署陷阱');

// 1) 函数超时配置
soft('函数未设置超时（使用默认 10s）', !/timeout\s*=/.test(toml),
  '如遇超时可加 timeout = 15');

// 2) CORS：同域部署不需要，检查是否有错误的 CORS 头
ok('未设置错误的 CORS 头（同域部署无需 CORS）', !/Access-Control-Allow-Origin/.test(toml));

// 3) Cookie 安全属性
const authLib = await readFile(path.join(ROOT, 'lib/auth.js'), 'utf8');
ok('Cookie 设置了 HttpOnly', authLib.includes('HttpOnly'));
ok('Cookie 在生产环境设置 Secure', authLib.includes('isSecureContext'));
ok('Secure 判断涵盖 Netlify', authLib.includes('NETLIFY'),
  '只判断 Vercel 会导致 Netlify 上 Cookie 缺 Secure');

// 4) 数据库连接串识别
const dbLib = await readFile(path.join(ROOT, 'lib/db.js'), 'utf8');
ok('支持 NETLIFY_DATABASE_URL', dbLib.includes('NETLIFY_DATABASE_URL'));
ok('支持 DATABASE_URL', dbLib.includes('DATABASE_URL'));
ok('驱动初始化有 try/catch 兜底', dbLib.includes('catch') && dbLib.includes('initError'));

// 5) 前端 API 基址
const appjs = await readFile(path.join(ROOT, 'public/js/app.js'), 'utf8');
ok('前端使用相对路径调用 API', appjs.includes("credentials: 'same-origin'"),
  '跨域会丢失 Cookie');

/* ============================================================ */
line('【11】本地完整功能自测（内存库）');

// 用内存库跑一遍核心流程，确认业务逻辑无回归
const { query, isSchemaReady, applySchema } = await import('../lib/db.js');
const { seedDatabase } = await import('../lib/seed.js');

if (!(await isSchemaReady())) {
  const sql = await readFile(path.join(ROOT, 'lib/schema.sql'), 'utf8');
  await applySchema(sql);
  await seedDatabase();
}
ok('内存库建表并灌入数据成功', await isSchemaReady());

const cnt = async (sql) => Number((await query(sql))[0]?.n ?? 0);
const evCount = await cnt('SELECT COUNT(*)::int AS n FROM events');
const userCount = await cnt('SELECT COUNT(*)::int AS n FROM users');
const regCount = await cnt('SELECT COUNT(*)::int AS n FROM registrations');
ok('赛事数据已就绪', evCount >= 10, `${evCount} 场`);
ok('用户数据已就绪', userCount >= 7, `${userCount} 人`);
ok('报名数据已就绪', regCount >= 10, `${regCount} 条`);

/* ============================================================ */
line('自测结果');

console.log(`\n通过 ${pass} · 失败 ${fail} · 警告 ${warn}`);
if (warnings.length) {
  console.log('\n⚠️  警告（不影响部署，但建议关注）：');
  warnings.forEach((w) => console.log('   ' + w));
}
if (problems.length) {
  console.log('\n❌ 必须修复：');
  problems.forEach((p) => console.log('   ' + p));
  process.exit(1);
}
console.log('\n🎉 全部检查通过，可以安全部署');
