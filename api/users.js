/**
 * api/users.js —— 用户控制器
 *   GET    /api/users?role=student&keyword=张   管理员：学生列表（含报名数）
 *   PATCH  /api/users?id=5&action=status         管理员：启用 / 禁用账号
 *   PATCH  /api/users?id=5&action=reset          管理员：重置密码为 123456
 *   DELETE /api/users?id=5                       管理员：删除学生账号
 *   PATCH  /api/users?action=profile             本人：修改资料
 *   PATCH  /api/users?action=password            本人：修改密码
 */
import { getQuery, readJson, withHandler, bad, notFound, conflict } from '../lib/http.js';
import { requireAdmin, requireUser, hashPassword, verifyPassword } from '../lib/auth.js';
import { UserModel, LogModel } from '../lib/models.js';
import * as V from '../lib/validate.js';

/** 邮箱校验：允许为空，填写则必须是合法邮箱 */
function emailOrEmpty(v) {
  const s = String(v ?? '').trim();
  if (!s) return '';
  if (!/^[\w.+-]+@[\w-]+(\.[\w-]+)+$/.test(s)) throw bad('邮箱格式不正确');
  if (s.length > 120) throw bad('邮箱过长');
  return s;
}

async function list(req) {
  await requireAdmin(req);
  const q = getQuery(req);
  return await UserModel.list({
    keyword: (q.keyword || '').trim(),
    role: V.oneOf(q.role, '角色', ['student', 'admin'], 'student'),
    page: Math.max(1, Number(q.page || 1)),
    pageSize: Math.min(100, Math.max(1, Number(q.pageSize || 10))),
  });
}

async function setStatus(req) {
  const admin = await requireAdmin(req);
  const id = Number(getQuery(req).id);
  const nextStatus = Number((await readJson(req)).status);
  if (![0, 1].includes(nextStatus)) throw bad('状态取值非法');
  if (id === admin.id) throw bad('不能禁用自己');
  const row = await UserModel.setStatus(id, nextStatus);
  if (!row) throw notFound('用户不存在或不可操作');
  await LogModel.add({
    userId: admin.id, username: admin.username, action: nextStatus ? 'USER_ENABLE' : 'USER_DISABLE',
    target: `user#${id}`,
  });
  return { id, status: nextStatus, message: nextStatus ? '账号已启用' : '账号已禁用' };
}

async function resetPassword(req) {
  const admin = await requireAdmin(req);
  const id = Number(getQuery(req).id);
  const hash = await hashPassword('123456');
  const row = await UserModel.updatePassword(id, hash);
  if (!row) throw notFound('用户不存在');
  await LogModel.add({ userId: admin.id, username: admin.username, action: 'USER_RESET_PWD', target: `user#${id}` });
  return { message: '密码已重置为 123456' };
}

async function remove(req) {
  const admin = await requireAdmin(req);
  const id = Number(getQuery(req).id);
  const row = await UserModel.remove(id);
  if (!row) throw notFound('用户不存在或不可删除');
  await LogModel.add({ userId: admin.id, username: admin.username, action: 'USER_DELETE', target: `user#${id}` });
  return { id, message: '账号已删除' };
}

async function updateProfile(req) {
  const me = await requireUser(req);
  const body = await readJson(req);
  const d = {
    realName: V.str(body.realName, '姓名', { min: 2, max: 20, required: true }),
    className: V.str(body.className, '班级', { max: 30 }),
    phone: V.phone(body.phone, '手机号'),
    email: emailOrEmpty(body.email),
    gender: V.oneOf(body.gender, '性别', ['男', '女'], ''),
  };
  await UserModel.updateProfile(me.id, d);
  await LogModel.add({ userId: me.id, username: me.username, action: 'PROFILE_UPDATE' });
  return { message: '资料已保存' };
}

async function changePassword(req) {
  const me = await requireUser(req);
  const body = await readJson(req);
  const oldPwd = String(body.oldPassword ?? '');
  const newPwd = V.password(body.newPassword, '新密码');
  if (newPwd !== String(body.confirmPassword ?? newPwd)) throw conflict('两次输入的新密码不一致');
  const row = await UserModel.findById(me.id);
  const full = await UserModel.findByUsername(row.username);
  if (!(await verifyPassword(oldPwd, full.password_hash))) throw bad('原密码不正确');
  if (oldPwd === newPwd) throw bad('新密码不能与原密码相同');
  await UserModel.updatePassword(me.id, await hashPassword(newPwd));
  await LogModel.add({ userId: me.id, username: me.username, action: 'PASSWORD_CHANGE' });
  return { message: '密码修改成功，请重新登录' };
}

export default withHandler(async (req, res) => {
  const q = getQuery(req);
  if (req.method === 'GET') return await list(req);
  if (req.method === 'PATCH') {
    switch (q.action) {
      case 'status': return await setStatus(req);
      case 'reset': return await resetPassword(req);
      case 'profile': return await updateProfile(req);
      case 'password': return await changePassword(req);
      default: throw bad('未知的操作');
    }
  }
  if (req.method === 'DELETE') return await remove(req);
  throw bad('不支持的操作');
}, ['GET', 'PATCH', 'DELETE']);
