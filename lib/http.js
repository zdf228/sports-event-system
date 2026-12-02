/**
 * lib/http.js —— Controller 层的统一出入口
 *
 * 实现思路：把每个 api/*.js 写成一个纯函数 (req, res, ctx) => {...}，
 * 由 withHandler 负责：解析路径参数 → 捕获异常 → 统一 JSON 响应头 → 写日志。
 * 这样 12 个接口文件里都看不到一行 res.setHeader/writeHead 的样板代码，
 * 符合 MVC 中「Controller 只负责业务流转」的原则。
 */

/** 业务异常：带 HTTP 状态码，可直接抛出 */
export class ApiError extends Error {
  constructor(message, status = 400, code = 'BAD_REQUEST') {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export const bad = (msg) => new ApiError(msg, 400, 'INVALID_INPUT');
export const notFound = (msg = '资源不存在') => new ApiError(msg, 404, 'NOT_FOUND');
export const conflict = (msg) => new ApiError(msg, 409, 'CONFLICT');
export const forbidden = (msg = '没有权限') => new ApiError(msg, 403, 'FORBIDDEN');

/* ---------------------------- 响应 ---------------------------- */
export function ok(res, data, extraCookies = []) {
  const headers = { 'Content-Type': 'application/json; charset=utf-8' };
  if (extraCookies.length) headers['Set-Cookie'] = extraCookies;
  res.writeHead(200, headers);
  res.end(JSON.stringify({ success: true, data }));
}
export const fail = ok;

/* ---------------------------- 请求 ---------------------------- */
/** 读取并解析 JSON 请求体（限制 1MB，防大包攻击） */
export async function readJson(req) {
  if (req.body && typeof req.body === 'object') return req.body; // Vercel 已解析
  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > 1024 * 1024) throw bad('请求体过大');
    chunks.push(chunk);
  }
  const raw = Buffer.concat(chunks).toString('utf8');
  if (!raw.trim()) return {};
  try {
    return JSON.parse(raw);
  } catch {
    throw bad('请求体不是合法的 JSON');
  }
}

/** 是否 Vercel Serverless 环境 */
export const isVercel = () => Boolean(process.env.VERCEL);

/** 从 URL 中解析查询参数对象 */
export function getQuery(req) {
  const url = new URL(req.url, 'http://localhost');
  return Object.fromEntries(url.searchParams.entries());
}

/** 取客户端 IP（Vercel 走代理头） */
export function getIp(req) {
  return (
    req.headers['x-forwarded-for']?.split(',')[0]?.trim() ||
    req.socket?.remoteAddress ||
    'unknown'
  );
}

/** 取路径尾部参数：/api/events/12 → 12 */
export function pathParam(req, index = -1) {
  const url = new URL(req.url, 'http://localhost');
  const segs = url.pathname.split('/').filter(Boolean);
  const i = index < 0 ? segs.length + index : index;
  return segs[i] || null;
}

/* --------------------------- 包装器 --------------------------- */
/**
 * 统一包装 Controller 函数：
 * - 任何抛出的 ApiError 都转成 { success:false, message } 的 JSON
 * - 未知异常统一 500，且不向前端泄漏堆栈
 * - 支持方法白名单
 */
export function withHandler(handler, allow = ['GET']) {
  return async function wrapped(req, res) {
    try {
      if (!allow.includes(req.method)) {
        throw new ApiError(`不支持的请求方法 ${req.method}`, 405, 'METHOD_NOT_ALLOWED');
      }
      const result = await handler(req, res);
      // handler 内部已经写过响应（如 set-cookie）时返回 undefined
      if (res.writableEnded || res.headersSent) return;
      if (result !== undefined) ok(res, result, result?.__cookies || []);
    } catch (e) {
      const status = e?.status || 500;
      const body = {
        success: false,
        code: e?.code || 'SERVER_ERROR',
        message: status === 500 ? '服务器内部错误，请稍后重试' : e.message,
      };
      if (status === 500) console.error('[server]', e);
      if (!res.headersSent) {
        res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8' });
      }
      res.end(JSON.stringify(body));
    }
  };
}
