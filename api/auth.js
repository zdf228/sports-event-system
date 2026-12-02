/**
 * api/auth.js —— 认证控制器（登录 / 注册 / 登出 / 当前用户）
 *
 * 路由约定（统一走一个文件，减少 Serverless 函数数量，冷启动更快）：
 *   POST /api/auth?action=login      登录
 *   POST /api/auth?action=register   学生注册
 *   POST /api/auth?action=logout     登出
 *   GET  /api/auth?action=me         获取当前登录用户
 */
import { getQuery, readJson, withHandler, bad, conflict } from '../lib/http.js';
import { getCurrentUser, hashPassword, verifyPassword, signToken, buildAuthCookie, buildClearCookie, rateLimit } from '../lib/auth.js';
import { UserModel, LogModel } from '../lib/models.js';
import * as V from '../lib/validate.js';

async function login(req, res) {
  const ip = req.headers['x-forwarded-for'] || 'local';
  // 默认每个 IP 每分钟 30 次；自动化测试等场景可用 AUTH_RATE_LIMIT 放宽
  const limit = Number(process.env.AUTH_RATE_LIMIT || 30);
  if (!rateLimit(`login:${ip}`, limit, 60_000)) throw bad('尝试过于频繁，请 1 分钟后再试');

  const body = await readJson(req);
  const username = V.username(body.username);
  const password = String(body.password ?? '');
  if (!password) throw bad('密码不能为空');

  const user = await UserModel.findByUsername(username);
  // 统一提示，避免通过报错差异枚举用户名
  if (!user || !(await verifyPassword(password, user.password_hash))) {
    await LogModel.add({ username, action: 'LOGIN_FAIL', detail: '用户名或密码错误', ip });
    throw bad('用户名或密码错误');
  }
  if (user.status !== 1) throw bad('该账号已被禁用，请联系管理员');

  const token = await signToken({ uid: user.id, role: user.role, username: user.username });
  await UserModel.touchLogin(user.id);
  await LogModel.add({ userId: user.id, username: user.username, action: 'LOGIN', detail: `角色 ${user.role}`, ip });

  res.setHeader('Set-Cookie', buildAuthCookie(token));
  return {
    user: { id: user.id, username: user.username, role: user.role, realName: user.real_name },
    redirect: user.role === 'admin' ? '/admin' : '/',
  };
}

async function register(req, res) {
  const body = await readJson(req);
  const username = V.username(body.username);
  const pwd = V.password(body.password);
  if (pwd !== String(body.confirmPassword ?? pwd)) throw bad('两次输入的密码不一致');
  const realName = V.str(body.realName, '姓名', { min: 2, max: 20, required: true });
  const studentNo = V.studentNo(body.studentNo);
  const className = V.str(body.className, '班级', { max: 30 });
  const phone = V.phone(body.phone, '手机号');
  const email = String(body.email ?? '').trim();
  if (email && !/^[\w.+-]+@[\w-]+(\.[\w-]+)+$/.test(email)) throw bad('邮箱格式不正确');
  const gender = V.oneOf(body.gender, '性别', ['男', '女'], '');

  const exists = await UserModel.findByUsername(username);
  if (exists) throw conflict('该用户名已被注册');
  const byNo = await UserModel.findByStudentNo(studentNo);
  if (byNo) throw conflict('该学号已被注册');

  const hash = await hashPassword(pwd);
  let row;
  try {
    row = await UserModel.create({
      username, passwordHash: hash, role: 'student',
      realName, studentNo, className, phone, gender,
    });
  } catch (e) {
    // 并发注册同名/同学号时，由数据库唯一约束兜底
    if (String(e?.code) === '23505' || /duplicate key/i.test(e?.message || '')) {
      throw conflict('该用户名或学号已被注册');
    }
    throw e;
  }
  await LogModel.add({ userId: row.id, username, action: 'REGISTER', detail: `学号 ${studentNo}` });
  return { id: row.id, message: '注册成功，请使用该账号登录' };
}

async function logout(req, res) {
  const me = await getCurrentUser(req);
  if (me) await LogModel.add({ userId: me.id, username: me.username, action: 'LOGOUT' });
  res.setHeader('Set-Cookie', buildClearCookie());
  return { message: '已安全退出' };
}

async function me(req) {
  const u = await getCurrentUser(req);
  if (!u) return { user: null };
  return {
    user: {
      id: u.id, username: u.username, role: u.role, realName: u.real_name,
      studentNo: u.student_no, className: u.class_name, phone: u.phone,
      email: u.email, gender: u.gender,
    },
  };
}

export default withHandler(async (req, res) => {
  const action = getQuery(req).action || 'me';
  switch (action) {
    case 'login': return await login(req, res);
    case 'register': return await register(req, res);
    case 'logout': return await logout(req, res);
    case 'me': return await me(req);
    default: throw bad('未知的操作');
  }
}, ['GET', 'POST']);
