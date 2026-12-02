/**
 * netlify/functions/api.mjs —— Netlify Functions v2 统一入口
 *
 * 作用：把 Netlify 的 Web 标准请求（Request / Response）翻译成
 *      本项目现有控制器所期望的 Node 风格（req / res），
 *      从而让 api/*.js 这些没有任何改动的控制器直接跑在 Netlify 上。
 *
 * 依赖 netlify.toml 里的重定向规则：
 *   /api/*  →  /.netlify/functions/api/:splat
 * 因此 /api/events?action=detail&id=1 会以 splat = "events" 进入本函数。
 *
 * 设计要点：
 * 1. 只做「协议翻译」，不掺业务逻辑，保证与 Vercel 版本行为完全一致；
 * 2. 完整转发 Cookie、Content-Type、x-forwarded-for 等关键头，
 *    否则登录态与限流都会失效；
 * 3. 把控制器产出的 JSON / Set-Cookie 原样写回 Response。
 */
import { fileURLToPath } from 'node:url';
import path from 'node:path';

/* ------------------------------------------------------------------ *
 * 控制器静态导入表
 *
 * 关键设计：必须使用「静态 import」而不是「运行时动态 import(path)」。
 *
 * 原因：Netlify 用 esbuild 打包函数，它通过静态分析确定要打进产物的文件。
 * 如果写成 await import(pathToFileURL(file))，路径是运行时计算的，
 * esbuild 无法分析，api/ 与 lib/ 目录不会被打包，线上会报
 *   Cannot find module '/var/task/api/setup.js'
 *
 * 改为静态导入后，esbuild 能顺着 import 关系把全部控制器及其依赖
 * （lib/*.js、node_modules/*）一并打进函数产物。
 * ------------------------------------------------------------------ */
import authController from '../../api/auth.js';
import eventsController from '../../api/events.js';
import registrationsController from '../../api/registrations.js';
import usersController from '../../api/users.js';
import statsController from '../../api/stats.js';
import setupController from '../../api/setup.js';
import resultsController from '../../api/results.js';
import notificationsController from '../../api/notifications.js';

/** 控制器名 → 处理函数映射（同时充当白名单，防止任意路径访问） */
const CONTROLLERS = {
  auth: authController,
  events: eventsController,
  registrations: registrationsController,
  users: usersController,
  stats: statsController,
  setup: setupController,
  results: resultsController,
  notifications: notificationsController,
};

const ALLOWED = new Set(Object.keys(CONTROLLERS));

/**
 * 把 Node 风格的 res 包装成可 await 的 Promise。
 * 控制器调用 res.writeHead() / res.end() 后，这里负责生成最终 Response。
 */
function createResBridge() {
  let status = 200;
  let headers = {};
  let finished = false;
  let bodyText = '';
  let resolveDone;
  const done = new Promise((r) => { resolveDone = r; });

  const res = {
    statusCode: 200,
    headersSent: false,
    writableEnded: false,

    setHeader(name, value) {
      headers[name.toLowerCase()] = value;
      return this;
    },
    getHeader(name) {
      return headers[name.toLowerCase()];
    },
    removeHeader(name) {
      delete headers[name.toLowerCase()];
    },
    writeHead(code, hdrs) {
      status = code;
      this.statusCode = code;
      // 支持 writeHead(200, { 'Set-Cookie': [...] })
      if (hdrs && typeof hdrs === 'object') {
        for (const [k, v] of Object.entries(hdrs)) headers[k.toLowerCase()] = v;
      }
      this.headersSent = true;
      return this;
    },
    write(chunk) {
      bodyText += typeof chunk === 'string' ? chunk : Buffer.from(chunk).toString('utf8');
      return true;
    },
    end(chunk) {
      if (chunk) bodyText += typeof chunk === 'string' ? chunk : Buffer.from(chunk).toString('utf8');
      this.writableEnded = true;
      if (!finished) {
        finished = true;
        resolveDone({ status, headers, body: bodyText });
      }
      return this;
    },
    // 控制器里可能用到的少量辅助方法
    get headersSentFlag() { return this.headersSent; },
  };

  return { res, done };
}

/** 生成 Node 风格的 req：带 headers / method / url / body / socket */
function createReqBridge(request, splat) {
  const url = new URL(request.url);

  // 还原成控制器期望的 /api/xxx?query 形式
  const pathname = `/api/${splat || ''}`.replace(/\/$/, '');
  const fakeUrl = pathname + (url.search || '');

  // 收集请求体（GET / HEAD 不读）
  return {
    method: request.method,
    url: fakeUrl,
    headers: Object.fromEntries(request.headers.entries()),
    socket: { remoteAddress: request.headers.get('x-nf-client-connection-ip') || 'unknown' },
    async *[Symbol.asyncIterator]() {
      if (request.body) {
        const reader = request.body.getReader();
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          yield Buffer.from(value);
        }
      }
    },
  };
}

export default async (request, context) => {
  const url = new URL(request.url);
  const rawPath = url.pathname;

  /**
   * 解析控制器名（splat）。
   *
   * 关键：Netlify 通过 redirects 把 /api/events 重写为
   *   /.netlify/functions/api/events
   * 但实际进入函数时 path 可能有几种形态，因此这里做多级兜底：
   *   1) 查询参数 splat（部分版本会传）
   *   2) 路径中 /.netlify/functions/api/ 之后的部分
   *   3) 路径中 /api/ 之后的部分
   *   4) 直接取最后一段
   * 任一命中即可，避免全部落到 health 分支（曾导致所有接口都返回 platform 字段）。
   */
  let splat = '';

  const fromQuery = url.searchParams.get('splat');
  if (fromQuery) {
    splat = fromQuery;
  } else {
    const patterns = [
      /\/\.netlify\/functions\/api\/?(.*)$/,
      /\/api\/?(.*)$/,
    ];
    for (const re of patterns) {
      const m = rawPath.match(re);
      if (m && m[1] !== undefined && m[1] !== '') {
        splat = m[1];
        break;
      }
    }
    // 仍未取到：取路径最后一段（排除函数名本身）
    if (!splat) {
      const segs = rawPath.split('/').filter(Boolean);
      const last = segs[segs.length - 1];
      if (last && last !== 'api') splat = last;
    }
  }

  // 去掉可能的扩展名与查询残留（如 "setup.js"、"events/"）
  splat = String(splat)
    .split('?')[0]
    .split('&')[0]
    .replace(/\.(js|mjs|json)$/i, '')
    .replace(/^\/+|\/+$/g, '');

  // 调试信息：只在带 ?debug=1 时返回，便于线上排查
  if (url.searchParams.get('debug') === '1') {
    return new Response(JSON.stringify({
      success: true,
      data: {
        rawPath,
        search: url.search,
        splat,
        allowed: [...ALLOWED],
      },
    }), { status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8' } });
  }

  // 环境自检：不加载任何业务模块，直接返回运行时信息
  if (splat === 'env') {
    const ok = (n) => { try { return Boolean(n); } catch { return false; } };
    return new Response(JSON.stringify({
      success: true,
      data: {
        node: process.version,
        platform: 'netlify',
        env: {
          DATABASE_URL: ok(process.env.DATABASE_URL),
          NETLIFY_DATABASE_URL: ok(process.env.NETLIFY_DATABASE_URL),
          POSTGRES_URL: ok(process.env.POSTGRES_URL),
          JWT_SECRET: ok(process.env.JWT_SECRET),
        },
        // 只显示连接串的协议头与主机，不泄露密码
        dbHost: (() => {
          const c = process.env.DATABASE_URL || process.env.NETLIFY_DATABASE_URL || process.env.POSTGRES_URL;
          if (!c) return null;
          try { return new URL(c).host; } catch { return 'parse-error'; }
        })(),
      },
    }), { status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8' } });
  }

  // 健康检查：便于部署后快速验证
  if (splat === '' || splat === 'health') {
    return new Response(JSON.stringify({
      success: true,
      data: {
        platform: 'netlify',
        functionVersion: 2,
        rawPath,
        time: new Date().toISOString(),
        tip: '若要检查某个接口，请访问 /api/setup?action=status 或 /api/events',
      },
    }), { status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8' } });
  }

  if (!ALLOWED.has(splat)) {
    return new Response(JSON.stringify({ success: false, message: '接口不存在' }), {
      status: 404,
      headers: { 'Content-Type': 'application/json; charset=utf-8' },
    });
  }

  // 从静态映射表取控制器（esbuild 因此能把所有依赖打包进产物）
  const handler = CONTROLLERS[splat];

  try {
    const { res, done } = createResBridge();
    const req = createReqBridge(request, splat);

    // 控制器是 async 的，正常结束后再读结果
    const result = await Promise.race([
      handler(req, res).then(() => 'ok'),
      // 控制器若直接 end 了，done 会先完成
      done.then(() => 'done'),
      new Promise((_, rej) => setTimeout(() => rej(new Error('函数执行超时')), 14000)),
    ]);

    const out = result === 'done' ? await done : await done;

    // 组装 Response
    const respHeaders = new Headers();
    let hasContentType = false;
    for (const [k, v] of Object.entries(out.headers)) {
      if (Array.isArray(v)) {
        v.forEach((item) => respHeaders.append(k, item));
      } else if (v !== undefined && v !== null) {
        respHeaders.append(k, String(v));
        if (k === 'content-type') hasContentType = true;
      }
    }
    if (!hasContentType) respHeaders.set('Content-Type', 'application/json; charset=utf-8');

    return new Response(out.body || '', { status: out.status || 200, headers: respHeaders });
  } catch (err) {
    console.error('[netlify-api] 未捕获异常:', err);
    // 携带 ?trace=1 时返回完整错误信息，用于线上排障
    const wantTrace = new URL(request.url).searchParams.get('trace') === '1';
    const body = wantTrace
      ? {
          success: false,
          code: 'SERVER_ERROR',
          message: err.message,
          stack: (err.stack || '').split('\n').slice(0, 12),
          name: err.name,
        }
      : {
          success: false,
          code: 'SERVER_ERROR',
          message: '服务器内部错误，请稍后重试',
        };
    return new Response(JSON.stringify(body), {
      status: 500,
      headers: { 'Content-Type': 'application/json; charset=utf-8' },
    });
  }
};

/**
 * 注意：这里刻意 **不导出** config = { path: '/api/*' }。
 * Functions v2 的 config.path 会与 netlify.toml 里的 [[redirects]] 重复声明路由，
 * 导致 Netlify 无法确定入口，所有 /api/* 请求都返回 404。
 * 统一由 redirects 负责路由：
 *   /api/*  →  /.netlify/functions/api/:splat
 */
