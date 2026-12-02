/* =====================================================================
   app.js —— 前端公共工具库（View 层）
   职责：统一封装 fetch、消息提示、弹窗、主题切换、登录态渲染、时间格式化。
   ===================================================================== */

/* ------------------------------ HTTP ------------------------------ */
const Api = {
  async request(url, options = {}) {
    const opt = {
      credentials: 'same-origin',          // 携带 HttpOnly Cookie 中的登录凭证
      headers: { 'Content-Type': 'application/json; charset=utf-8' },
      ...options,
    };
    if (opt.body && typeof opt.body !== 'string') opt.body = JSON.stringify(opt.body);
    let res;
    try {
      res = await fetch(url, opt);
    } catch {
      throw Object.assign(new Error('网络异常，请检查网络连接'), { status: 0 });
    }
    let json = null;
    try { json = await res.json(); } catch { /* 非 JSON 响应 */ }
    if (!res.ok || !json?.success) {
      const err = new Error(json?.message || `请求失败（${res.status}）`);
      err.status = res.status;
      err.code = json?.code;
      throw err;
    }
    return json.data;
  },
  get(url, params) {
    const qs = params ? '?' + new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== '')
    ).toString() : '';
    return this.request(url + qs, { method: 'GET' });
  },
  post(url, body) { return this.request(url, { method: 'POST', body }); },
  put(url, body) { return this.request(url, { method: 'PUT', body }); },
  patch(url, body) { return this.request(url, { method: 'PATCH', body }); },
  del(url) { return this.request(url, { method: 'DELETE' }); },
};

/* ------------------------------ 格式化 ------------------------------ */
const Fmt = {
  /** 2026-12-16 09:00 */
  date(v) {
    if (!v) return '—';
    const d = new Date(v);
    if (Number.isNaN(d.getTime())) return '—';
    const p = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
  },
  day(v) {
    if (!v) return '—';
    const d = new Date(v);
    const p = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
  },
  /** 相对时间：刚刚 / 3 分钟前 / 2 天前 */
  fromNow(v) {
    if (!v) return '—';
    const diff = (Date.now() - new Date(v).getTime()) / 1000;
    if (diff < 60) return '刚刚';
    if (diff < 3600) return `${Math.floor(diff / 60)} 分钟前`;
    if (diff < 86400) return `${Math.floor(diff / 3600)} 小时前`;
    if (diff < 86400 * 30) return `${Math.floor(diff / 86400)} 天前`;
    return Fmt.day(v);
  },
  /** datetime-local 输入框需要的格式 yyyy-MM-ddTHH:mm */
  toInput(v) {
    if (!v) return '';
    const d = new Date(v);
    const p = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
  },
  money(v) {
    const n = Number(v || 0);
    return n > 0 ? `¥${n.toFixed(2)}` : '免费';
  },
  /** 名次展示：1/2/3 名带奖牌图标 */
  rank(n) {
    if (!n) return '—';
    const medal = { 1: '🥇', 2: '🥈', 3: '🥉' }[n];
    return medal ? `${medal} 第 ${n} 名` : `第 ${n} 名`;
  },

  /** 剩余时间描述 */
  remain(deadline) {
    const ms = new Date(deadline).getTime() - Date.now();
    if (ms <= 0) return { text: '已截止', expired: true };
    const d = Math.floor(ms / 86400000);
    const h = Math.floor((ms % 86400000) / 3600000);
    const m = Math.floor((ms % 3600000) / 60000);
    return { text: d > 0 ? `还剩 ${d} 天 ${h} 小时` : h > 0 ? `还剩 ${h} 小时 ${m} 分` : `还剩 ${m} 分钟`, expired: false };
  },
};

/* ------------------------------ 转义 ------------------------------ */
/** 防 XSS：所有插入 innerHTML 的动态文本都必须经过 esc() */
function esc(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

/* ------------------------------ 提示 ------------------------------ */
function toast(message, type = 'success', duration = 2600) {
  let wrap = document.querySelector('.toast-wrap');
  if (!wrap) {
    wrap = document.createElement('div');
    wrap.className = 'toast-wrap';
    document.body.appendChild(wrap);
  }
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  const ico = { success: '✓', error: '✕', warn: '!', info: 'i' }[type] || '✓';
  el.innerHTML = `<strong style="margin-right:6px">${ico}</strong>${esc(message)}`;
  wrap.appendChild(el);
  setTimeout(() => { el.style.opacity = '0'; el.style.transform = 'translateX(20px)'; el.style.transition = '.3s'; }, duration);
  setTimeout(() => el.remove(), duration + 320);
}

/* ------------------------------ 弹窗 ------------------------------ */
function modal({ title, body, onOk, okText = '确定', cancelText = '取消', danger = false, width }) {
  const mask = document.createElement('div');
  mask.className = 'modal-mask';
  mask.innerHTML = `
    <div class="modal" style="${width ? `max-width:${width}px` : ''}">
      <div class="modal-head">
        <h3>${esc(title)}</h3>
        <button class="icon-btn" data-close>✕</button>
      </div>
      <div class="modal-body">${body}</div>
      <div class="modal-foot">
        <button class="btn ghost" data-close>${esc(cancelText)}</button>
        <button class="btn ${danger ? 'danger' : ''}" data-ok>${esc(okText)}</button>
      </div>
    </div>`;
  document.body.appendChild(mask);
  const close = () => mask.remove();
  mask.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', close));
  mask.addEventListener('click', (e) => { if (e.target === mask) close(); });
  const okBtn = mask.querySelector('[data-ok]');
  okBtn.addEventListener('click', async () => {
    if (!onOk) return close();
    okBtn.disabled = true;
    try {
      const r = await onOk(mask, okBtn);
      if (r !== false) close();
    } catch (e) {
      toast(e.message, 'error');
    } finally {
      okBtn.disabled = false;
    }
  });
  return { close, el: mask };
}

/** 危险操作确认框 */
function confirmBox(message, { danger = true, okText = '确认', title = '操作确认' } = {}) {
  return new Promise((resolve) => {
    const m = modal({
      title,
      body: `<p class="muted" style="margin:0">${esc(message)}</p>`,
      okText,
      danger,
      onOk: () => { resolve(true); },
    });
    m.el.querySelectorAll('[data-close]').forEach((b) =>
      b.addEventListener('click', () => resolve(false)));
  });
}

/* ------------------------------ 主题 ------------------------------ */
const Theme = {
  init() {
    const saved = localStorage.getItem('ses-theme');
    const dark = saved === 'dark';
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    this.renderButton();
  },
  toggle() {
    const isDark = document.documentElement.dataset.theme === 'dark';
    document.documentElement.dataset.theme = isDark ? 'light' : 'dark';
    localStorage.setItem('ses-theme', isDark ? 'light' : 'dark');
    this.renderButton();
  },
  renderButton() {
    const btn = document.querySelector('[data-theme-btn]');
    if (btn) btn.textContent = document.documentElement.dataset.theme === 'dark' ? '☀️' : '🌙';
  },
};

/* ------------------------------ 状态 ------------------------------ */
const Status = {
  map: {
    pending:   { text: '待审核', cls: 'pending' },
    approved:  { text: '已通过', cls: 'approved' },
    rejected:  { text: '已驳回', cls: 'rejected' },
    cancelled: { text: '已取消', cls: 'cancelled' },
    draft:     { text: '草稿',   cls: 'draft' },
    published: { text: '报名中', cls: 'published' },
    closed:    { text: '已结束', cls: 'closed' },
  },
  badge(s) {
    const m = this.map[s] || { text: s || '—', cls: '' };
    return `<span class="badge ${m.cls}">${m.text}</span>`;
  },
  text(s) { return (this.map[s] || {}).text || s; },
};

/* ------------------------------ 登录态 ------------------------------ */
const Session = {
  cache: null,
  async get(force = false) {
    if (this.cache && !force) return this.cache;
    try {
      const d = await Api.get('/api/auth', { action: 'me' });
      this.cache = d.user;
    } catch {
      this.cache = null;
    }
    return this.cache;
  },
  async require(role = null) {
    const u = await this.get(true);
    if (!u) {
      location.href = `/login?redirect=${encodeURIComponent(location.pathname + location.search)}`;
      return null;
    }
    if (role && u.role !== role) {
      toast('没有访问权限，正在返回首页', 'error');
      setTimeout(() => (location.href = '/'), 900);
      return null;
    }
    return u;
  },
  async logout() {
    try { await Api.post('/api/auth?action=logout'); } catch { /* ignore */ }
    this.cache = null;
    location.href = '/login';
  },
  /** 渲染右上角的用户信息区 */
  renderTop(el, user) {
    if (!el) return;
    if (user) {
      el.innerHTML = `
        <a class="user-chip" href="${user.role === 'admin' ? '/admin' : '/profile'}" title="个人中心">
          <span class="avatar">${esc(user.realName?.slice(0, 1) || user.username.slice(0, 1))}</span>
          <span style="line-height:1.25">
            <span style="font-size:13px;font-weight:600">${esc(user.realName || user.username)}</span>
            <small>${user.role === 'admin' ? '赛事管理员' : '参赛学生'}</small>
          </span>
        </a>
        <button class="btn ghost sm" data-logout>退出</button>`;
      el.querySelector('[data-logout]')?.addEventListener('click', () => Session.logout());
    } else {
      el.innerHTML = `
        <a class="btn ghost sm" href="/login">登录</a>
        <a class="btn sm" href="/register">注册</a>`;
    }
  },
};

/* ------------------------------ 通知 ------------------------------ */
const Notify = {
  /** 拉取未读数量并渲染到导航角标 */
  async badge() {
    try {
      const d = await Api.get('/api/notifications');
      const n = d.unread || 0;
      document.querySelectorAll('[data-noti-badge]').forEach((el) => {
        el.textContent = n > 0 ? (n > 99 ? '99+' : n) : '';
        el.style.display = n > 0 ? 'inline-flex' : 'none';
      });
      return n;
    } catch { return 0; }
  },
  typeText(t) {
    return ({ review: '报名审核', result: '成绩公布', system: '系统消息' })[t] || '通知';
  },
  typeClass(t) {
    return ({ review: 'info', result: 'approved', system: '' })[t] || '';
  },
};

/* ------------------------------ 其他 ------------------------------ */
/** 防抖 */
function debounce(fn, wait = 320) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), wait); };
}

/** 渲染分页控件 */
function renderPager(container, { page, pages, total }, onChange) {
  if (!container) return;
  if (total <= 0) { container.innerHTML = ''; return; }
  const btn = (label, p, opts = {}) =>
    `<button ${opts.disabled ? 'disabled' : ''} class="${opts.on ? 'on' : ''}" data-p="${p}">${label}</button>`;
  let html = `<span class="dim" style="margin-right:8px">共 ${total} 条</span>`;
  html += btn('‹', page - 1, { disabled: page <= 1 });
  const start = Math.max(1, Math.min(page - 2, pages - 4));
  const end = Math.min(pages, start + 4);
  for (let i = start; i <= end; i++) html += btn(i, i, { on: i === page });
  html += btn('›', page + 1, { disabled: page >= pages });
  container.innerHTML = html;
  container.querySelectorAll('[data-p]').forEach((b) =>
    b.addEventListener('click', () => onChange(Number(b.dataset.p))));
}

/** 骨架卡片 HTML */
function skeletonCards(n = 6) {
  return Array.from({ length: n }).map(() => `
    <div class="event-card" style="padding:16px;gap:10px">
      <div class="skeleton" style="height:80px"></div>
      <div class="skeleton" style="height:18px;width:70%"></div>
      <div class="skeleton" style="height:14px;width:48%"></div>
      <div class="skeleton" style="height:14px;width:62%"></div>
    </div>`).join('');
}

/** 空状态 */
function emptyState(icon, text, sub = '') {
  return `<div class="empty"><div class="ico">${icon}</div><div>${esc(text)}</div>
    ${sub ? `<div class="dim" style="margin-top:6px">${esc(sub)}</div>` : ''}</div>`;
}

/* 全局初始化 */
document.addEventListener('DOMContentLoaded', () => {
  Theme.init();
  document.querySelector('[data-theme-btn]')?.addEventListener('click', () => Theme.toggle());
  // 已登录时刷新一次未读通知角标
  if (document.querySelector('[data-noti-badge]')) Notify.badge();
});

/* 导出到全局（本项目不使用打包工具，故挂到 window） */
Object.assign(window, {
  Api, Fmt, esc, toast, modal, confirmBox, Theme, Status, Session, Notify,
  debounce, renderPager, skeletonCards, emptyState,
});
