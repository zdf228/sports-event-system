/**
 * lib/validate.js —— 服务端参数校验
 * 前端校验只为体验，服务端校验才是安全的最后一道闸门。
 */
import { bad } from './http.js';

export const str = (v, name, { min = 0, max = 200, required = false } = {}) => {
  const s = v == null ? '' : String(v).trim();
  if (required && !s) throw bad(`${name}不能为空`);
  if (s.length < min) throw bad(`${name}至少 ${min} 个字符`);
  if (s.length > max) throw bad(`${name}不能超过 ${max} 个字符`);
  return s;
};

export const int = (v, name, { min = -Infinity, max = Infinity, required = false } = {}) => {
  if (v === '' || v == null) {
    if (required) throw bad(`${name}不能为空`);
    return null;
  }
  const n = Number(v);
  if (!Number.isInteger(n)) throw bad(`${name}必须是整数`);
  if (n < min) throw bad(`${name}不能小于 ${min}`);
  if (n > max) throw bad(`${name}不能大于 ${max}`);
  return n;
};

export const num = (v, name, { min = 0, max = 1e9 } = {}) => {
  if (v === '' || v == null) return 0;
  const n = Number(v);
  if (!Number.isFinite(n)) throw bad(`${name}必须是数字`);
  if (n < min || n > max) throw bad(`${name}超出允许范围`);
  return Math.round(n * 100) / 100;
};

export const datetime = (v, name, { required = true } = {}) => {
  if (!v) {
    if (required) throw bad(`${name}不能为空`);
    return null;
  }
  const d = new Date(v);
  if (Number.isNaN(d.getTime())) throw bad(`${name}的日期格式不正确`);
  return d.toISOString();
};

export const phone = (v, name = '手机号', { required = false } = {}) => {
  const s = String(v ?? '').trim();
  if (!s) {
    if (required) throw bad(`${name}不能为空`);
    return '';
  }
  if (!/^1[3-9]\d{9}$/.test(s)) throw bad(`${name}格式不正确（应为 11 位手机号）`);
  return s;
};

export const oneOf = (v, name, options, fallback = null) => {
  if (v == null || v === '') return fallback;
  if (!options.includes(v)) throw bad(`${name}取值非法`);
  return v;
};

export const username = (v) => {
  const s = str(v, '用户名', { min: 3, max: 20, required: true });
  if (!/^[A-Za-z0-9_]+$/.test(s)) throw bad('用户名只能包含字母、数字和下划线');
  return s;
};

export const password = (v, name = '密码') => {
  const s = String(v ?? '');
  if (s.length < 6) throw bad(`${name}至少 6 位`);
  if (s.length > 64) throw bad(`${name}不能超过 64 位`);
  return s;
};

export const studentNo = (v) => {
  const s = str(v, '学号', { min: 4, max: 20, required: true });
  if (!/^\d{6,20}$/.test(s)) throw bad('学号应为 6~20 位数字');
  return s;
};

/** 防 XSS：转义 HTML 特殊字符（数据库存原文，输出到 HTML 时使用） */
export const escapeHtml = (s) =>
  String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
