/**
 * scripts/gen-schema-js.mjs —— 由 lib/schema.sql 生成 lib/schema.sql.js
 *
 * 背景：Serverless 打包器（esbuild）只打包被 import 的 JS 模块，
 *      不会包含 .sql 文件，导致线上第一次访问时读不到建表脚本。
 *      因此把 DDL 转成一个 JS 字符串模块，让打包器能带进函数产物。
 *
 * 用法：npm run gen:schema
 *      修改 lib/schema.sql 后务必执行一次，并提交生成的文件。
 */
import { readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';

const ROOT = process.cwd();
const SRC = path.join(ROOT, 'lib', 'schema.sql');
const OUT = path.join(ROOT, 'lib', 'schema.sql.js');

const sql = await readFile(SRC, 'utf8');

const content = `/**
 * lib/schema.sql.js —— 建表脚本的 JS 模块形式
 *
 * 由 lib/schema.sql 自动生成（scripts/gen-schema-js.mjs）。
 * 目的：Serverless 打包器（esbuild）只会打包被 import 的 JS 模块，
 * 不会带上 .sql 文件，因此把 DDL 同时以字符串形式导出，
 * 保证第一次访问时仍能自动建表。
 *
 * 修改表结构时请改 lib/schema.sql，然后运行 npm run gen:schema 重新生成本文件。
 */
export default ${JSON.stringify(sql)};
`;

await writeFile(OUT, content, 'utf8');
console.log(`✅ 已生成 ${path.relative(ROOT, OUT)}（${sql.length} 字符）`);
