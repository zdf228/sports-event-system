/**
 * scripts/init-db.mjs —— 命令行初始化数据库（建表 + 演示数据）
 * 用法：node scripts/init-db.mjs
 */
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(__dirname, '..');

try {
  const raw = await readFile(path.join(ROOT, '.env.local'), 'utf8');
  for (const line of raw.split(/\r?\n/)) {
    const m = line.match(/^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$/i);
    if (m && !process.env[m[1]]) process.env[m[1]] = m[2].replace(/^["']|["']$/g, '');
  }
} catch { /* ignore */ }

const { query, healthCheck } = await import('../lib/db.js');
const { seedDatabase } = await import('../lib/seed.js');

const health = await healthCheck();
console.log('数据库连通性:', health);

const sql = await readFile(path.join(ROOT, 'lib', 'schema.sql'), 'utf8');
const statements = sql
  .split(/;\s*(?:\r?\n|$)/)
  .map((s) => s.replace(/^\s*--.*$/gm, '').trim())
  .filter(Boolean);
for (const s of statements) await query(s);
console.log(`已执行 ${statements.length} 条建表语句`);

const report = await seedDatabase();
console.log('演示数据初始化结果:', report);
console.log('默认管理员: admin / admin    演示学生: 20240001~20240006 / 123456');
process.exit(0);
