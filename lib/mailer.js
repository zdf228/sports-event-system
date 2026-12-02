/**
 * lib/mailer.js —— 邮件通知模块
 *
 * 设计目标：在不引入重量级依赖的前提下，支持三种运行形态：
 *   1) Resend    —— 只发一个 HTTPS 请求，最适合 Vercel Serverless（推荐线上使用）
 *   2) SMTP      —— 原生 TLS 套接字实现，支持 QQ / 163 / Gmail 等任意 SMTP 服务
 *   3) 演示模式  —— 未配置任何邮件服务时，只记录日志并返回 skipped，
 *                   站内通知照常生成，课堂演示不会因缺少邮箱而报错
 *
 * 通过环境变量选择：
 *   RESEND_API_KEY + MAIL_FROM           → 走 Resend
 *   SMTP_HOST / SMTP_PORT / SMTP_USER / SMTP_PASS + MAIL_FROM  → 走 SMTP
 *   两者都没有                            → 演示模式
 */
import tls from 'node:tls';
import net from 'node:net';
import crypto from 'node:crypto';
import os from 'node:os';

const FROM = process.env.MAIL_FROM || '赛事报名系统 <noreply@example.com>';
const APP_NAME = '校园赛事报名管理系统';

/** 当前邮件通道：resend / smtp / demo */
export function mailChannel() {
  if (process.env.RESEND_API_KEY) return 'resend';
  if (process.env.SMTP_HOST) return 'smtp';
  return 'demo';
}

export function isMailConfigured() {
  return mailChannel() !== 'demo';
}

/* ------------------------------------------------------------------ *
 * HTML 邮件模板
 * ------------------------------------------------------------------ */
export function renderTemplate({ title, greeting, lines, badge, footer, link }) {
  const badgeHtml = badge
    ? `<div style="display:inline-block;padding:4px 14px;border-radius:999px;background:${badge.color}22;color:${badge.color};font-size:13px;font-weight:600;margin-bottom:16px">${badge.text}</div>`
    : '';
  const linesHtml = lines.map((l) => `<p style="margin:0 0 10px;color:#5a6479;font-size:14px;line-height:1.7">${l}</p>`).join('');
  const linkHtml = link
    ? `<a href="${link}" style="display:inline-block;margin-top:18px;padding:11px 26px;background:#1f6feb;color:#fff;border-radius:9px;text-decoration:none;font-size:14px;font-weight:600">查看详情</a>`
    : '';
  return `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"></head>
<body style="margin:0;padding:0;background:#f5f7fb;font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif">
  <div style="max-width:600px;margin:0 auto;padding:32px 16px">
    <div style="background:#fff;border-radius:16px;overflow:hidden;box-shadow:0 6px 18px rgba(16,24,40,.08)">
      <div style="background:linear-gradient(120deg,#1f4fd8,#6d3ce0);padding:26px 30px;color:#fff">
        <div style="font-size:20px;font-weight:700">${APP_NAME}</div>
        <div style="font-size:13px;opacity:.85;margin-top:4px">赛事通知 · 请勿直接回复本邮件</div>
      </div>
      <div style="padding:28px 30px">
        ${badgeHtml}
        <h2 style="margin:0 0 14px;font-size:18px;color:#1b2333">${title}</h2>
        <p style="margin:0 0 14px;color:#1b2333;font-size:14px">${greeting}</p>
        ${linesHtml}
        ${linkHtml}
      </div>
      <div style="padding:16px 30px;background:#f8fafc;color:#8b95a8;font-size:12px;line-height:1.6">
        ${footer || '此邮件由系统自动发送，如非本人操作请忽略。'}
      </div>
    </div>
    <div style="text-align:center;color:#a8b3c5;font-size:11px;margin-top:16px">
      校园赛事报名管理系统 · 互联网应用开发技术课程项目
    </div>
  </div>
</body></html>`;
}

/* ------------------------------------------------------------------ *
 * Resend 通道
 * ------------------------------------------------------------------ */
async function sendViaResend({ to, subject, html }) {
  const res = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${process.env.RESEND_API_KEY}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ from: FROM, to: [to], subject, html }),
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`Resend ${res.status}: ${text.slice(0, 200)}`);
  return { provider: 'resend', id: JSON.parse(text || '{}').id };
}

/* ------------------------------------------------------------------ *
 * SMTP 通道（原生实现，支持 STARTTLS / 465 直连 SSL）
 * ------------------------------------------------------------------ */
function encodeHeader(str) {
  // 非 ASCII 头字段按 RFC 2047 编码，避免中文主题乱码
  if (/^[\x20-\x7E]*$/.test(str)) return str;
  return `=?UTF-8?B?${Buffer.from(str, 'utf8').toString('base64')}?=`;
}

function buildMime({ to, from, subject, html }) {
  const boundary = `----=_Part_${crypto.randomBytes(8).toString('hex')}`;
  const body = Buffer.from(html, 'utf8').toString('base64').replace(/(.{76})/g, '$1\r\n');
  return [
    `From: ${encodeHeader(from.replace(/<.*>/, '').trim())} <${(from.match(/<(.+)>/) || [, from])[1]}>`,
    `To: <${to}>`,
    `Subject: ${encodeHeader(subject)}`,
    `Date: ${new Date().toUTCString()}`,
    `Message-ID: <${crypto.randomUUID()}@${(os.hostname() || 'localhost')}>`,
    'MIME-Version: 1.0',
    `Content-Type: multipart/alternative; boundary="${boundary}"`,
    '',
    `--${boundary}`,
    'Content-Type: text/html; charset=UTF-8',
    'Content-Transfer-Encoding: base64',
    '',
    body,
    `--${boundary}--`,
    '',
  ].join('\r\n');
}

/** 一个极简 SMTP 客户端：CONNECT → EHLO → (STARTTLS) → AUTH → MAIL/RCPT/DATA → QUIT */
async function sendViaSmtp({ to, subject, html }) {
  const host = process.env.SMTP_HOST;
  const port = Number(process.env.SMTP_PORT || 465);
  const user = process.env.SMTP_USER || '';
  const pass = process.env.SMTP_PASS || '';
  const useSSL = port === 465;

  const socket = useSSL
    ? tls.connect({ host, port, servername: host })
    : net.connect({ host, port });

  await new Promise((resolve, reject) => {
    const ok = () => { socket.removeListener('error', reject); resolve(); };
    socket.once(useSSL ? 'secureConnect' : 'connect', ok);
    socket.once('error', reject);
    setTimeout(() => reject(new Error('SMTP 连接超时')), 15000);
  });

  let buffer = '';
  let secure = useSSL;
  const waiters = [];

  socket.on('data', (chunk) => {
    buffer += chunk.toString('utf8');
    // 多行响应以 "250-" 续行，以 "250 " 结束
    const m = buffer.match(/(?:^|\r\n)(\d{3})[ -]([^\r\n]*)\r\n$/);
    if (m) {
      const full = buffer;
      buffer = '';
      const w = waiters.shift();
      if (w) w({ code: Number(m[1]), text: full });
    }
  });

  const reply = () => new Promise((res, rej) => {
    waiters.push((r) => (r.code >= 400 ? rej(new Error(`SMTP ${r.code}: ${r.text.slice(0, 160)}`)) : res(r)));
    setTimeout(() => rej(new Error('SMTP 响应超时')), 15000);
  });

  const cmd = async (line, hide = false) => {
    socket.write(line + '\r\n');
    return await reply();
  };

  await reply();                                   // 220 欢迎语
  let ehlo = await cmd(`EHLO ${os.hostname() || 'localhost'}`).catch(async () => {
    return await cmd(`HELO ${os.hostname() || 'localhost'}`);
  });

  // 587 端口需要 STARTTLS 升级
  if (!secure && /STARTTLS/i.test(ehlo.text)) {
    await cmd('STARTTLS');
    const upgraded = tls.connect({ socket, servername: host });
    await new Promise((res, rej) => {
      upgraded.once('secureConnect', res);
      upgraded.once('error', rej);
    });
    secure = true;
    socket.removeAllListeners('data');
    upgraded.on('data', (chunk) => {
      buffer += chunk.toString('utf8');
      const m = buffer.match(/(?:^|\r\n)(\d{3})[ -]([^\r\n]*)\r\n$/);
      if (m) {
        const full = buffer; buffer = '';
        const w = waiters.shift();
        if (w) w({ code: Number(m[1]), text: full });
      }
    });
    const cmd2 = async (line) => {
      upgraded.write(line + '\r\n');
      return await reply();
    };
    await cmd2(`EHLO ${os.hostname() || 'localhost'}`);
    if (user) {
      const b64 = Buffer.from(`\u0000${user}\u0000${pass}`).toString('base64');
      await cmd2(`AUTH PLAIN ${b64}`);
    }
    await cmd2(`MAIL FROM:<${(FROM.match(/<(.+)>/) || [, FROM])[1]}>`);
    await cmd2(`RCPT TO:<${to}>`);
    await cmd2('DATA');
    const mime = buildMime({ to, from: FROM, subject, html });
    upgraded.write(mime + '\r\n.\r\n');
    await reply();
    try { await cmd2('QUIT'); } catch { /* 忽略 */ }
    upgraded.destroy();
    return { provider: 'smtp' };
  }

  if (user) {
    const b64 = Buffer.from(`\u0000${user}\u0000${pass}`).toString('base64');
    await cmd(`AUTH PLAIN ${b64}`, true);
  }
  await cmd(`MAIL FROM:<${(FROM.match(/<(.+)>/) || [, FROM])[1]}>`);
  await cmd(`RCPT TO:<${to}>`);
  await cmd('DATA');
  socket.write(buildMime({ to, from: FROM, subject, html }) + '\r\n.\r\n');
  await reply();
  try { await cmd('QUIT'); } catch { /* 忽略 */ }
  socket.destroy();
  return { provider: 'smtp' };
}

/* ------------------------------------------------------------------ *
 * 统一发送入口
 * ------------------------------------------------------------------ */
/**
 * 发送一封邮件。
 * 注意：调用方不要直接抛出异常，而应记录 mail_status，保证业务主流程不受邮件影响。
 * @returns {Promise<{ok:boolean, status:'sent'|'failed'|'skipped', error?:string}>}
 */
export async function sendMail({ to, subject, html }) {
  const channel = mailChannel();
  if (channel === 'demo') {
    console.log(`[mail][demo] 跳过发送 → ${to} | ${subject}`);
    return { ok: false, status: 'skipped', error: '未配置邮件服务（MAIL_FROM / SMTP_HOST / RESEND_API_KEY）' };
  }
  if (!to) return { ok: false, status: 'skipped', error: '收件人为空' };
  try {
    if (channel === 'resend') await sendViaResend({ to, subject, html });
    else await sendViaSmtp({ to, subject, html });
    return { ok: true, status: 'sent' };
  } catch (e) {
    console.error('[mail] 发送失败:', e.message);
    return { ok: false, status: 'failed', error: String(e.message).slice(0, 280) };
  }
}

export const MAIL_APP_NAME = APP_NAME;
