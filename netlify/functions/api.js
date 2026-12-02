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
import { pathToFileURL, fileURLToPath } from 'node:url';
import path from 'node:path';

/**
 * 项目根目录。
 * 注意：不能直接对 import.meta.url 做字符串处理——当项目路径含中文（如 D:\作业\…）时，
 * URL 中的百分号编码会被二次编码，导致文件找不到。必须用 fileURLToPath 正确解码。
 *   netlify/functions/api.mjs → 上两级即项目根
 */
const CURRENT_FILE = fileURLToPath(import.meta.url);
const ROOT = path.resolve(path.dirname(CURRENT_FILE), '../..');

/** 允许调用的控制器白名单，防止被任意路径读取文件 */
const ALLOWED = new Set(['auth', 'events', 'registrations', 'users', 'stats', 'setup', 'results', 'notifications']);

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

  // splat 后缀：Netlify 通过 query 参数转发，取不到时回退解析路径
  let splat = url.searchParams.get('splat');
  if (splat === null) {
    // /.netlify/functions/api/events → events
    const m = url.pathname.match(/\/\.netlify\/functions\/api\/?(.*)$/);
    splat = m ? m[1] : '';
  }
  splat = (splat || '').replace(/^\/+/, '');

  // 健康检查：便于部署后快速验证
  if (splat === '' || splat === 'health') {
    return new Response(JSON.stringify({
      success: true,
      data: { platform: 'netlify', functionVersion: 2, time: new Date().toISOString() },
    }), { status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8' } });
  }

  if (!ALLOWED.has(splat)) {
    return new Response(JSON.stringify({ success: false, message: '接口不存在' }), {
      status: 404,
      headers: { 'Content-Type': 'application/json; charset=utf-8' },
    });
  }

  const file = path.join(ROOT, 'api', `${splat}.js`);

  try {
    const mod = await import(pathToFileURL(file).href);
    const handler = mod.default;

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
    return new Response(JSON.stringify({
      success: false,
      code: 'SERVER_ERROR',
      message: '服务器内部错误，请稍后重试',
    }), { status: 500, headers: { 'Content-Type': 'application/json; charset=utf-8' } });
  }
};

/**
 * 注意：这里刻意 **不导出** config = { path: '/api/*' }。
 * Functions v2 的 config.path 会与 netlify.toml 里的 [[redirects]] 重复声明路由，
 * 导致 Netlify 无法确定入口，所有 /api/* 请求都返回 404。
 * 统一由 redirects 负责路由：
 *   /api/*  →  /.netlify/functions/api/:splat
 */
