/**
 * scripts/netlify-build.mjs —— Netlify 构建脚本
 *
 * 本项目是「静态页面 + Serverless 函数」，本身没有需要编译的前端代码，
 * 但 Netlify 的函数打包器依赖 node_modules 中的第三方包：
 *   @neondatabase/serverless、bcryptjs、jose、postgres
 * 因此构建阶段必须确保依赖已安装，并做一次函数语法自检，
 * 让问题在构建日志里暴露，而不是被静默丢弃成 404。
 *
 * Netlify 在构建前会自动执行 npm install，这里额外做：
 *   1. 校验关键依赖是否可解析；
 *   2. 校验函数入口文件与所有控制器能否被 Node 正确加载；
 *   3. 输出诊断信息，便于排查。
 */
import { existsSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const ROOT = process.cwd();
const log = (...a) => console.log('[netlify-build]', ...a);

let failed = false;

/* ---------------- 1. 检查依赖是否安装 ---------------- */
const REQUIRED = ['@neondatabase/serverless', 'bcryptjs', 'jose'];
for (const dep of REQUIRED) {
  const pkgJson = path.join(ROOT, 'node_modules', dep, 'package.json');
  if (existsSync(pkgJson)) {
    log(`✅ 依赖已安装: ${dep}`);
  } else {
    log(`❌ 缺失依赖: ${dep}（请确认 npm install 已执行）`);
    failed = true;
  }
}

/* ---------------- 2. 检查文件结构 ---------------- */
const CHECKS = [
  'netlify/functions/api.js',
  'lib/db.js',
  'lib/models.js',
  'lib/auth.js',
  'api/auth.js',
  'api/events.js',
  'api/registrations.js',
  'api/users.js',
  'api/stats.js',
  'api/setup.js',
  'api/results.js',
  'api/notifications.js',
  'public/pages/index.html',
  'public/_redirects',
];
for (const f of CHECKS) {
  if (existsSync(path.join(ROOT, f))) {
    log(`✅ 文件存在: ${f}`);
  } else {
    log(`❌ 文件缺失: ${f}`);
    failed = true;
  }
}

/* ---------------- 3. 尝试加载函数入口 ---------------- */
try {
  const entry = pathToFileURL(path.join(ROOT, 'netlify/functions/api.js')).href;
  const mod = await import(entry);
  if (typeof mod.default === 'function') {
    log('✅ 函数入口可加载（default 导出为函数）');
  } else {
    log('❌ 函数入口未导出 default 函数');
    failed = true;
  }
} catch (e) {
  log('❌ 函数入口加载失败:', e.message);
  // 常见原因：依赖未安装、路径写错
  console.error(e);
  failed = true;
}

/* ---------------- 4. 汇总 ---------------- */
if (failed) {
  log('构建检查未通过，请查看上方日志');
  process.exit(1);
}

log('全部检查通过，可以部署 ✅');
