# -*- coding: utf-8 -*-
"""
render_ui_extra.py —— 其余页面效果图（注册 / 我的报名 / 个人中心 / 关于 / 用户管理 / 移动端详情）
依赖 render_ui.py 中的 Canvas、图标与配色定义。
"""
import os
from render_ui import (Canvas, LIGHT, DARK, save, icon, arrow, admin_sidebar, admin_header, F,
                       R, RM, RB, RBIG, RTITLE, RSM, RXS, EMOJI, EMOJI_L, EMOJI_XL, OUT, S)


# ============================================================
# 注册页
# ============================================================
def render_register(name='02-register'):
    W, H = 1440, 900
    cv = Canvas(W, H)
    t = cv.t
    for i in range(W // 2):
        r = int(23 + (155 - 23) * i / (W // 2))
        g = int(48 + (63 - 48) * i / (W // 2))
        b = int(155 + (224 - 155) * i / (W // 2))
        cv.d.line([(i * S, 0), (i * S, H * S)], fill=(r, g, b))
    cv.text(72, 150, '🎯', EMOJI_XL, '#ffffff')
    cv.text(72, 216, '加入校园赛事', RTITLE if False else __import__('PIL.ImageFont', fromlist=['ImageFont']).truetype(
        r'C:\Windows\Fonts\msyhbd.ttc', 34 * S), '#ffffff')
    cv.text(72, 266, '从注册开始', __import__('PIL.ImageFont', fromlist=['ImageFont']).truetype(
        r'C:\Windows\Fonts\msyhbd.ttc', 34 * S), '#ffffff')
    cv.text(72, 326, '注册后即可在线报名所有开放中的校园赛事，并随时查看审核进度。', RM, '#dbe4ff')
    feats = ['学号唯一，实名参赛，信息一次填写长期复用',
             '报名状态实时更新，审核意见可随时查阅',
             '密码加密存储，绝不以明文留存在数据库中']
    y = 400
    for txt in feats:
        icon(cv, 'check', 70, y - 8, 16, '#ffffff')
        cv.text(98, y, txt, RM, '#e7ecff', anchor='lm')
        y += 46

    cx, cy, cw, ch = 810, 70, 500, 760
    cv.card(cx, cy, cw, ch, radius=20)
    cv.text(cx + 30, cy + 30, '创建学生账号', __import__('PIL.ImageFont', fromlist=['ImageFont']).truetype(
        r'C:\Windows\Fonts\msyhbd.ttc', 23 * S), t['text'])
    cv.text(cx + 30, cy + 68, '带 * 为必填项', R, t['text2'])
    fields = [
        ('用户名 *', '20240001', '3~20 位字母/数字', 0, 112),
        ('学号 *', '20240001', '用于核验在校身份', 1, 112),
        ('姓名 *', '付博宣', '', 0, 196),
        ('班级', '网工2401', '', 1, 196),
        ('手机号', '13800138001', '', 0, 280),
        ('性别', '男', '', 1, 280),
        ('密码 *', '••••••', '强度：强', 0, 364),
        ('确认密码 *', '••••••', '', 1, 364),
    ]
    for label, val, hint, col, yy in fields:
        x = cx + 30 + col * 230
        cv.text(x, cy + yy, label, RM, t['text'])
        cv.rect(x, cy + yy + 24, 210, 42, fill=t['surface'], radius=10, outline=t['border'])
        cv.text(x + 12, cy + yy + 45, val, RM, t['text'], anchor='lm')
        if hint:
            color = t['success'] if '强度' in hint else t['text3']
            cv.text(x, cy + yy + 74, hint, RXS, color)
    cv.button(cx + 30, cy + 470, cw - 60, 44, '注 册')
    cv.text(cx + cw / 2, cy + 546, '已有账号？返回登录 · 返回首页', RSM, t['text3'], anchor='mm')
    save(cv, name)


# ============================================================
# 我的报名
# ============================================================
def render_my(name='06-my-registrations'):
    W, H = 1440, 880
    cv = Canvas(W, H)
    t = cv.t
    cv.topbar(1)
    cv.text(130, 96, '我的报名', __import__('PIL.ImageFont', fromlist=['ImageFont']).truetype(
        r'C:\Windows\Fonts\msyhbd.ttc', 22 * S), t['text'])
    cv.text(130, 132, '查看报名进度、审核意见，并管理已提交的报名', RSM, t['text3'])
    cv.button(1180, 96, 130, 38, '+ 报名新赛事')

    stats = [('报名总数', '7', '所有赛事', t['text']), ('待审核', '2', '等待管理员处理', t['warn']),
             ('已通过', '3', '报名成功', t['success']), ('已驳回', '1', '可修改后重新报名', t['danger'])]
    cw = (1180 - 3 * 16) / 4
    for i, (lab, val, sub, color) in enumerate(stats):
        x = 130 + i * (cw + 16)
        cv.card(x, 168, cw, 100)
        cv.text(x + 18, 190, lab, RSM, t['text2'])
        cv.text(x + 18, 216, val, __import__('PIL.ImageFont', fromlist=['ImageFont']).truetype(
            r'C:\Windows\Fonts\msyhbd.ttc', 25 * S), color)
        cv.text(x + 18, 250, sub, RXS, t['text3'])

    # 筛选
    cv.card(130, 288, 1180, 62)
    for i, (label, on) in enumerate([('全部', True), ('待审核', False), ('已通过', False), ('已驳回', False), ('已取消', False)]):
        pass
    cx = 146
    for label, on in [('全部', True), ('待审核', False), ('已通过', False), ('已驳回', False), ('已取消', False)]:
        w = cv.tw(label, RSM) + 26
        if on:
            cv.rect(cx, 303, w, 30, fill=t['brand'], radius=15)
            cv.text(cx + w / 2, 318, label, RSM, '#ffffff', anchor='mm')
        else:
            cv.rect(cx, 303, w, 30, fill=t['surface'], radius=15, outline=t['border'])
            cv.text(cx + w / 2, 318, label, RSM, t['text2'], anchor='mm')
        cx += w + 8
    cv.rect(1010, 302, 284, 36, fill=t['surface'], radius=9, outline=t['border'])
    icon(cv, 'search', 1022, 312, 14, t['text3'])
    cv.text(1046, 320, '搜索赛事名称…', RSM, t['text3'], anchor='lm')

    # 表格
    cv.card(130, 368, 1180, 470)
    cv.rect(130, 368, 1180, 42, fill=t['surface2'])
    for h, x in [('赛事', 152), ('地点', 560), ('报名时间', 700), ('状态 / 审核意见', 850), ('操作', 1130)]:
        cv.text(x, 389, h, RXS, t['text2'], anchor='lm')
    rows = [
        ('2026 秋季校园马拉松', '田径 · 2026-12-16 09:00', '东校区体育场', '2026-11-23 20:11', 'approved', '已核验学籍，允许参赛'),
        ('王者荣耀校赛', '电竞赛 · 2026-12-26 09:00', '活动中心 301', '2026-11-25 11:05', 'pending', ''),
        ('学院篮球联赛', '球类 · 2026-12-11 09:00', '西区篮球馆', '2026-11-22 09:30', 'approved', '队伍资格审核通过'),
        ('羽毛球混合团体赛', '球类 · 2026-12-04 09:00', '南区体育馆', '2026-11-21 16:44', 'cancelled', '本人因课程冲突主动撤销报名'),
        ('乒乓球单打公开赛', '球类 · 2026-12-08 09:00', '南区体育馆', '2026-11-25 09:32', 'rejected', '信息与学籍不符，请修正后重新报名'),
    ]
    y = 424
    for (title, sub, loc, tm, st, note) in rows:
        cv.text(152, y + 8, title, RSM, t['text'], anchor='lm')
        cv.text(152, y + 26, sub, RXS, t['text3'], anchor='lm')
        cv.text(560, y + 16, loc, RSM, t['text2'], anchor='lm')
        cv.text(700, y + 16, tm, RXS, t['text3'], anchor='lm')
        cv.badge(850, y + 6, {'approved': '已通过', 'pending': '待审核', 'rejected': '已驳回', 'cancelled': '已取消'}[st], st)
        if note:
            cv.text(850, y + 32, note[:26], RXS, t['text3'], anchor='lm')
        cv.button(1130, y + 6, 66, 26, '详情', 'ghost')
        if st in ('pending', 'approved'):
            cv.button(1200, y + 6, 86, 26, '撤销报名', 'ghost')
        else:
            cv.button(1200, y + 6, 86, 26, '重新报名', 'soft')
        cv.rect(152, y + 50, 1136, 1, fill=t['border'])
        y += 62
    # 分页
    cv.text(W / 2 - 60, 862, '共 7 条', RSM, t['text3'], anchor='lm')
    px = W / 2 - 6
    for label in ['‹', '1', '›']:
        cv.rect(px, 845, 34, 34, fill=t['brand'] if label == '1' else t['surface'], radius=9,
                outline=None if label == '1' else t['border'])
        cv.text(px + 17, 862, label, RM, '#ffffff' if label == '1' else t['text2'], anchor='mm')
        px += 40
    save(cv, name)


# ============================================================
# 个人中心
# ============================================================
def render_profile(name='07-profile'):
    W, H = 1440, 900
    cv = Canvas(W, H)
    t = cv.t
    cv.topbar(1)
    cv.text(300, 96, '个人中心', __import__('PIL.ImageFont', fromlist=['ImageFont']).truetype(
        r'C:\Windows\Fonts\msyhbd.ttc', 22 * S), t['text'])
    cv.text(300, 132, '维护你的个人资料，报名时会自动带入这些信息', RSM, t['text3'])

    cv.card(300, 168, 840, 570)
    cv.rect(330, 198, 56, 56, fill=t['brand'], radius=28)
    cv.text(358, 226, '付', __import__('PIL.ImageFont', fromlist=['ImageFont']).truetype(
        r'C:\Windows\Fonts\msyhbd.ttc', 22 * S), '#ffffff', anchor='mm')
    cv.text(400, 210, '付博宣', __import__('PIL.ImageFont', fromlist=['ImageFont']).truetype(
        r'C:\Windows\Fonts\msyhbd.ttc', 18 * S), t['text'])
    cv.text(400, 238, '参赛学生 · 网工2401', RSM, t['text3'])
    cv.text(330, 278, '基本资料', RB, t['text'])
    cv.rect(330, 306, 780, 1, fill=t['border'])
    fields = [
        ('用户名', '20240001', '', True), ('学号', '20240001', '', True),
        ('姓名 *', '付博宣', '', False), ('班级', '网工2401', '', False),
        ('手机号', '13800138001', '', False), ('性别', '男', '', False),
    ]
    for i, (label, val, hint, disabled) in enumerate(fields):
        col, row = i % 2, i // 2
        x = 330 + col * 400
        y = 330 + row * 84
        cv.text(x, y, label, RM, t['text'])
        cv.rect(x, y + 24, 370, 42, fill=t['surface2'] if disabled else t['surface'],
                radius=10, outline=t['border'])
        cv.text(x + 12, y + 45, val, RM, t['text3'] if disabled else t['text'], anchor='lm')
    cv.button(330, 596, 110, 40, '保存资料')

    cv.card(300, 754, 840, 120)
    cv.text(330, 778, '修改密码', RB, t['text'])
    cv.rect(330, 806, 240, 40, fill=t['surface'], radius=10, outline=t['border'])
    cv.text(342, 826, '原密码', RSM, t['text3'], anchor='lm')
    cv.rect(590, 806, 240, 40, fill=t['surface'], radius=10, outline=t['border'])
    cv.text(602, 826, '新密码（至少 6 位）', RSM, t['text3'], anchor='lm')
    cv.button(860, 806, 110, 40, '修改密码', 'soft')
    save(cv, name)


# ============================================================
# 关于系统
# ============================================================
def render_about(name='08-about'):
    W, H = 1440, 900
    cv = Canvas(W, H)
    t = cv.t
    cv.topbar(2)
    for i in range(1180 * S):
        r = int(13 + (91 - 13) * i / (1180 * S))
        g = int(71 + (33 - 71) * i / (1180 * S))
        b = int(161 + (182 - 161) * i / (1180 * S))
        cv.d.line([(130 * S + i, 88 * S), (130 * S + i, 278 * S)], fill=(r, g, b))
    cv.text(164, 124, '关于校园赛事报名管理系统', __import__('PIL.ImageFont', fromlist=['ImageFont']).truetype(
        r'C:\Windows\Fonts\msyhbd.ttc', 26 * S), '#ffffff')
    cv.text(164, 176, '互联网应用开发技术课程项目 · 基于 HTML/CSS/JS + Serverless Functions + Neon PostgreSQL 实现',
            RM, '#dde6ff')
    cv.text(164, 210, '系统支持报名、审核、数据看板三大业务闭环，全部接口均做服务端鉴权与参数校验。',
            RSM, '#cfd9ff')

    cv.card(130, 306, 700, 330)
    cv.text(156, 334, '系统公告', RB, t['text'])
    news = [('2026 年校运会报名正式开启', '本年度校园体育赛事报名通道已开放，请各位同学在赛事详情页查看具体竞赛规程，并在截止时间前完成报名。'),
            ('报名信息务必真实完整', '系统会依据学号与姓名核验在校身份，若发现信息造假，将取消全部参赛资格。'),
            ('关于修改报名资料的说明', '在报名截止前，参赛者可撤销报名后重新提交；截止后如需变更请联系赛事管理员。')]
    y = 372
    for title, content in news:
        cv.rect(156, y + 4, 8, 8, fill=t['brand'], radius=4)
        cv.text(178, y, title, RM, t['text'], anchor='lm')
        cv.badge(178 + cv.tw(title, RM) + 8, y - 10, '置顶', 'info')
        cv.text(178, y + 22, content[:34], RXS, t['text2'], anchor='lm')
        cv.text(178, y + 40, content[34:], RXS, t['text2'], anchor='lm')
        y += 84
    cv.card(854, 306, 456, 330)
    cv.text(880, 334, '运行状态', RB, t['text'])
    kvs = [('应用版本', 'v1.0.0'), ('数据库驱动', 'neon-http'), ('数据库连通', '正常'),
           ('部署平台', 'Vercel Serverless'), ('接口数量', '6 个 Serverless Functions'),
           ('数据表', '6 张（users / events / registrations …）')]
    y = 374
    for k, v in kvs:
        cv.text(880, y, k, RM, t['text2'], anchor='lm')
        if k == '数据库连通':
            cv.badge(1200, y - 11, '正常', 'approved')
        else:
            cv.text(1286, y, v, RM, t['text'], anchor='rm')
        cv.rect(880, y + 18, 406, 1, fill=t['border'])
        y += 42
    cv.card(130, 660, 1180, 200)
    cv.text(156, 688, '技术架构', RB, t['text'])
    items = [('视图层 View', '纯 HTML + CSS + 原生 JavaScript，移动优先响应式布局，支持亮/暗主题。'),
             ('控制层 Controller', '/api 下的 Serverless Functions，负责参数校验、身份鉴权与统一 JSON 响应。'),
             ('模型层 Model', '/lib/models.js 封装 DAO，/lib/db.js 管理连接，全部使用参数化 SQL。'),
             ('安全措施', 'bcrypt 密码哈希、HttpOnly JWT Cookie、服务端二次鉴权、XSS 转义、登录限流。')]
    for i, (k, v) in enumerate(items):
        col, row = i % 2, i // 2
        x = 156 + col * 580
        y = 730 + row * 62
        cv.text(x, y, k, RB, t['brand'])
        cv.text(x, y + 24, v, RXS, t['text2'])
    save(cv, name)


# ============================================================
# 用户管理
# ============================================================
def render_admin_users(name='12-admin-users'):
    W, H = 1440, 780
    cv = Canvas(W, H)
    t = cv.t
    admin_sidebar(cv, 3)
    admin_header(cv, '用户管理')
    cv.card(268, 86, 1116, 62)
    cv.rect(284, 100, 340, 36, fill=t['surface'], radius=9, outline=t['border'])
    icon(cv, 'search', 296, 111, 14, t['text3'])
    cv.text(320, 118, '搜索用户名 / 姓名 / 班级…', RSM, t['text3'], anchor='lm')
    cv.text(1260, 118, '共 26 名学生注册', RSM, t['text3'], anchor='rm')
    cv.card(268, 166, 1116, 540)
    cv.rect(268, 166, 1116, 42, fill=t['surface2'])
    for h, x in [('用户', 292), ('学号', 500), ('班级', 640), ('手机号', 750), ('报名数', 880),
                 ('状态', 960), ('最近登录', 1040), ('操作', 1150)]:
        cv.text(x, 187, h, RXS, t['text2'], anchor='lm')
    users = [('付博宣', '20240001', '网工2401', '13800138001', 7, 1, '刚刚'),
             ('李明轩', '20240002', '网工2401', '13800138002', 2, 1, '2 小时前'),
             ('张诗雨', '20240003', '网工2402', '13800138003', 3, 1, '5 小时前'),
             ('王浩然', '20240004', '网工2402', '13800138004', 4, 1, '昨天'),
             ('陈思远', '20240005', '网工2403', '13800138005', 5, 1, '昨天'),
             ('刘一诺', '20240006', '网工2403', '13800138006', 1, 0, '3 天前'),
             ('演示选手1', 'D20001', '2404', '—', 1, 1, '从未登录')]
    y = 214
    for (nm, no, cls, phone, cnt, st, login) in users:
        cv.rect(292, y + 4, 26, 26, fill=t['brand'], radius=13)
        cv.text(305, y + 17, nm[0], RSM, '#ffffff', anchor='mm')
        cv.text(330, y + 6, nm, RSM, t['text'], anchor='lm')
        cv.text(330, y + 24, '@' + ('2024' + no[-4:] if no.startswith('2024') else no), RXS, t['text3'], anchor='lm')
        cv.text(500, y + 15, no, RSM, t['text2'], anchor='lm')
        cv.text(640, y + 15, cls, RSM, t['text2'], anchor='lm')
        cv.text(750, y + 15, phone, RSM, t['text2'], anchor='lm')
        cv.text(880, y + 15, f'{cnt} 条', RSM, t['text2'], anchor='lm')
        cv.badge(960, y + 5, '正常' if st else '已禁用', 'approved' if st else 'rejected')
        cv.text(1040, y + 15, login, RXS, t['text3'], anchor='lm')
        cv.button(1150, y + 4, 44, 24, '禁用' if st else '启用', 'ghost')
        cv.button(1198, y + 4, 66, 24, '重置密码', 'ghost')
        cv.button(1268, y + 4, 44, 24, '删除', 'ghost')
        cv.rect(292, y + 44, 1068, 1, fill=t['border'])
        y += 60
    save(cv, name)


# ============================================================
# 移动端赛事详情
# ============================================================
def render_mobile_event(name='16-mobile-event'):
    W, H = 390, 1180
    cv = Canvas(W, H)
    t = cv.t
    cv.rect(0, 0, W, 56, fill=t['surface'])
    cv.rect(0, 55, W, 1, fill=t['border'])
    cv.rect(12, 12, 32, 32, fill=t['brand'], radius=10)
    cv.text(28, 28, '🏆', EMOJI, '#ffffff', anchor='mm')
    cv.text(52, 28, '校园赛事报名', RB, t['text'], anchor='lm')
    icon(cv, 'moon', W - 77, 20, 15, t['text2'])
    cv.button(W - 46, 14, 36, 28, '登录', 'ghost')
    cv.text(16, 78, '← 返回赛事列表', RSM, t['text3'])
    cv.card(14, 104, W - 28, 150)
    cv.rect(30, 122, 56, 56, fill=t['brand_soft'], radius=14)
    cv.text(58, 150, '🏃', EMOJI_L, t['text'], anchor='mm')
    cv.badge(98, 124, '报名中', 'published')
    cv.badge(98, 154, '田径', 'info')
    cv.text(30, 196, '2026 秋季校园马拉松', F('msyhbd.ttc', 17 * S), t['text'])
    icon(cv, 'pin', 30, 222, 12, t['text3'])
    cv.text(46, 228, '东校区体育场 · 2026-12-16 09:00', RXS, t['text3'], anchor='lm')

    cv.card(14, 266, W - 28, 240)
    cv.text(30, 288, '名额使用情况', RSM, t['text2'])
    cv.text(W - 30, 290, '128', F('msyhbd.ttc', 18 * S), t['text'], anchor='ra')
    cv.text(W - 30, 300, '/200', RXS, t['text3'], anchor='ra')
    cv.progress(30, 316, W - 60, 64)
    cv.text(30, 340, '距离报名截止', RSM, t['text2'])
    for i, (v, u) in enumerate([('3', '天'), ('06', '时'), ('22', '分'), ('41', '秒')]):
        x = 30 + i * 84
        cv.rect(x, 360, 72, 50, fill=t['surface2'], radius=10, outline=t['border'])
        cv.text(x + 36, 378, v, F('msyhbd.ttc', 17 * S), t['text'], anchor='mm')
        cv.text(x + 36, 398, u, RXS, t['text3'], anchor='mm')
    cv.button(30, 428, W - 60, 44, '立即报名')
    cv.text(W / 2, 486, '当前还有 3 人等待审核', RXS, t['text3'], anchor='mm')

    cv.card(14, 522, W - 28, 250)
    cv.text(30, 546, '赛事介绍', RB, t['text'])
    lines = ['半程 21.0975 公里，起终点均为东校区体育场，',
             '赛道沿校园环道途经图书馆、荷花池与南门广场。',
             '参赛者需在赛前领取号码布并完成检录。']
    for i, ln in enumerate(lines):
        cv.text(30, 578 + i * 24, ln, RSM, t['text2'])
    cv.rect(30, 660, W - 60, 1, fill=t['border'])
    cv.text(30, 684, '报名截止  2026-11-29 23:00', RSM, t['text2'])
    cv.text(30, 712, '名额上限  200 人', RSM, t['text2'])
    cv.text(30, 740, '报名费用  免费', RSM, t['text2'])
    save(cv, name)


if __name__ == '__main__':
    render_register()
    render_my()
    render_profile()
    render_about()
    render_admin_users()
    render_mobile_event()
    print('\n输出目录:', OUT)
