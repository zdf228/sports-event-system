/**
 * lib/auth.js —— 认证与鉴权（安全性的核心实现）
 *
 * 1. 密码：使用 bcrypt（cost=10）单向哈希存储，登录时 compare 校验，数据库中永不留明文。
 * 2. 凭证：登录成功后签发 JWT，写入 HttpOnly + SameSite=Lax 的 Cookie，
 *    前端 JavaScript 无法读取，可有效抵御 XSS 窃取令牌。
 * 3. 鉴权：服务端在每一个受保护接口上重新解析 Token 并查询用户，
 *    不信任前端传来的 role 字段（防止越权）。
 */
import bcrypt from 'bcryptjs';
import { SignJWT, jwtVerify } from 'jose';
import { queryOne } from './db.js';

const SECRET = new TextEncoder().encode(
  process.env.JWT_SECRET || 'sports-event-system-dev-secret-2026'
);
const COOKIE_NAME = 'ses_token';
const MAX_AGE = 60 * 60 * 8; // 8 小时

/* ---------------------------- 密码 ---------------------------- */
export const hashPassword = (plain) => bcrypt.hash(plain, 10);
export const verifyPassword = (plain, hash) => bcrypt.compare(String(plain ?? ''), String(hash ?? ''));

/* ---------------------------- 令牌 ---------------------------- */
export async function signToken(payload) {
  return await new SignJWT({ ...payload })
    .setProtectedHeader({ alg: 'HS256' })
    .setIssuedAt()
    .setIssuer('sports-event-system')
    .setExpirationTime(`${MAX_AGE}s`)
    .sign(SECRET);
}

export async function verifyToken(token) {
  try {
    const { payload } = await jwtVerify(token, SECRET, { issuer: 'sports-event-system' });
    return payload;
  } catch {
    return null;
  }
}

/* --------------------------- Cookie --------------------------- */
/**
 * 判断当前是否 HTTPS 生产环境。
 * 涵盖三种部署平台 + 显式开关：
 *   · Vercel       → process.env.VERCEL
 *   · Netlify      → process.env.NETLIFY 或 NETLIFY_DEV 之外的上下文
 *   · 通用生产环境  → NODE_ENV=production
 *   · 手动覆盖     → FORCE_SECURE_COOKIE=1
 * 早期版本只判断了 Vercel，导致 Netlify 上 Cookie 缺少 Secure 标志。
 */
function isSecureContext() {
  return Boolean(
    process.env.VERCEL ||
    process.env.NETLIFY ||
    process.env.NETLIFY_SITE_ID ||
    process.env.NODE_ENV === 'production' ||
    process.env.FORCE_SECURE_COOKIE === '1'
  );
}

export function buildAuthCookie(token) {
  const parts = [
    `${COOKIE_NAME}=${token}`,
    'Path=/',
    'HttpOnly',
    'SameSite=Lax',
    `Max-Age=${MAX_AGE}`,
  ];
  if (isSecureContext()) parts.push('Secure');
  return parts.join('; ');
}

export function buildClearCookie() {
  const parts = [`${COOKIE_NAME}=`, 'Path=/', 'HttpOnly', 'SameSite=Lax', 'Max-Age=0'];
  if (isSecureContext()) parts.push('Secure');
  return parts.join('; ');
}

/* --------------------------- 解析 --------------------------- */
function parseCookies(header = '') {
  const out = {};
  for (const seg of String(header).split(';')) {
    const i = seg.indexOf('=');
    if (i < 0) continue;
    out[seg.slice(0, i).trim()] = decodeURIComponent(seg.slice(i + 1).trim());
  }
  return out;
}

/** 从请求中还原当前登录用户（无效/过期返回 null） */
export async function getCurrentUser(req) {
  const cookies = parseCookies(req.headers?.cookie || '');
  const token = cookies[COOKIE_NAME];
  if (!token) return null;
  const payload = await verifyToken(token);
  if (!payload?.uid) return null;
  const user = await queryOne(
    `SELECT id, username, role, real_name, student_no, class_name, phone, email, gender, status
       FROM users WHERE id = $1`,
    [payload.uid]
  );
  if (!user || user.status !== 1) return null;
  return user;
}

/**
 * 守卫：要求已登录（可选要求指定角色）。
 * 未通过时直接抛出带 status 的错误，由 handler 统一转成 401/403 JSON。
 */
export async function requireUser(req, role = null) {
  const user = await getCurrentUser(req);
  if (!user) {
    const e = new Error('未登录或登录已过期，请重新登录');
    e.status = 401;
    throw e;
  }
  if (role && user.role !== role) {
    const e = new Error('没有访问该资源的权限');
    e.status = 403;
    throw e;
  }
  return user;
}

export const requireAdmin = (req) => requireUser(req, 'admin');

/* ------------------------- 登录限流 ------------------------- */
/**
 * 简易滑动窗口限流：同一 IP 对登录接口 1 分钟内最多 20 次，
 * 用于抵御暴力破解（Serverless 实例内内存有效，属于轻量防护）。
 */
const buckets = new Map();
/**
 * 默认阈值：每个 IP 每分钟 30 次登录。
 * 自动化测试等场景可通过环境变量 AUTH_RATE_LIMIT 放大上限。
 */
const LOGIN_LIMIT = Number(process.env.AUTH_RATE_LIMIT || 30);

export function rateLimit(key, limit = LOGIN_LIMIT, windowMs = 60_000) {
  const now = Date.now();
  const arr = (buckets.get(key) || []).filter((t) => now - t < windowMs);
  arr.push(now);
  buckets.set(key, arr);
  return arr.length <= limit;
}
