# -*- coding: utf-8 -*-
"""
render_ui_v2.py —— 新增功能页面效果图（成绩公示 / 我的成绩 / 通知中心 / 成绩管理后台）
依赖 render_ui.py 的 Canvas、图标与设计令牌。
"""
from render_ui import (Canvas, LIGHT, DARK, save, icon, arrow, admin_sidebar, admin_header,
                       F, R, RM, RB, RBIG, RTITLE, RSM, RXS, EMOJI, EMOJI_L, EMOJI_XL, OUT, S)


# ============================================================
# 成绩公示页（公开）
# ============================================================
def render_results(name='19-results'):
    W, H = 1440, 1120
    cv = Canvas(W, H)
    t = cv.t
    cv.topbar(1)

    # Hero
    hx, hy, hw, hh = 130, 88, 1180, 214
    for i in range(hw * S):
        r = int(124 - 100 * i / (hw * S))
        g = int(58 + 40 * i / (hw * S))
        b = int(237 - 26 * i / (hw * S))
        cv.d.line([(hx * S + i, hy * S), (hx * S + i, (hy + hh) * S)], fill=(r, g, b))
    cv.text(hx + 34, hy + 36, '成绩公示与奖牌榜', RTITLE, '#ffffff')
    cv.text(hx + 34, hy + 84, '所有已公布赛事的成绩单与名次，公开透明可追溯。', RM, '#e5dcff')
    stats = [('6', '获奖运动员'), ('21', '成绩记录'), ('3', '金牌')]
    sx = hx + 34
    for val, lab in stats:
        cv.text(sx, hy + 136, val, F('msyhbd.ttc', 24 * S), '#ffffff')
        cv.text(sx + 2, hy + 186, lab, RSM, '#d9cfff')
        sx += 150

    # 左卡：赛事成绩单
    cv.card(130, 322, 780, 760)
    cv.text(156, 350, '赛事成绩单', RB, t['text'])
    cv.rect(620, 340, 264, 36, fill=t['surface'], radius=9, outline=t['border'])
    cv.text(634, 358, '2026 秋季校园马拉松（5 人）', RSM, t['text2'], anchor='lm')
    arrow(cv, 868, 358)

    cv.text(156, 400, '2026 秋季校园马拉松', RB, t['text'])
    cv.text(156, 426, '东校区体育场 · 2026-12-16 09:00 · 用时越短名次越靠前', RXS, t['text3'])
    # 奖牌徽标
    cv.badge(720, 398, '冠军 1 人', 'approved')
    cv.badge(818, 398, '亚军 1 人', 'info')

    # 领奖台：左=亚军(2)，中=冠军(1)，右=季军(3)，与真实成绩一致
    podium = [
        (236, 150, '#f2f5fa', '#b8c4d6', '张诗雨', '2:01:12', '亚军'),
        (520, 196, '#fff8e1', '#f5c542', '付博宣', '1:58:30', '冠军'),
        (786, 132, '#fdf1e6', '#d99a5b', '王浩然', '2:04:48', '季军'),
    ]
    base_y = 620
    for (x, h, fill, border, nm, sc, rk) in podium:
        top = base_y - h
        cv.rect(x, top, 150, h, fill=fill, radius=14, outline=border, width=1.4)
        cv.rect(x, base_y - 14, 150, 14, fill=fill)
        cv.rect(x + 53, top + 16, 44, 44, fill=t['brand'], radius=22)
        cv.text(x + 75, top + 38, nm[0], F('msyhbd.ttc', 17 * S), '#ffffff', anchor='mm')
        cv.text(x + 75, top + 78, nm, RSM, t['text'], anchor='mm')
        cv.text(x + 75, top + 100, sc, F('msyhbd.ttc', 15 * S), t['brand'], anchor='mm')
        cv.text(x + 75, top + 122, rk, RXS, t['text3'], anchor='mm')

    # 成绩表格
    ty = 646
    cv.rect(156, ty, 728, 36, fill=t['surface2'])
    for h_, x in [('名次', 170), ('姓名', 260), ('班级', 360), ('学号', 460), ('成绩', 580), ('奖项', 700)]:
        cv.text(x, ty + 18, h_, RXS, t['text2'], anchor='lm')
    rows = [(1, '付博宣', '2401', '20240001', '1:58:30', '冠军'),
            (2, '张诗雨', '2402', '20240003', '2:01:12', '亚军'),
            (3, '王浩然', '2402', '20240004', '2:04:48', '季军'),
            (4, '陈思远', '2403', '20240005', '2:08:24', '—'),
            (5, '刘一诺', '2403', '20240006', '2:13:36', '—')]
    y = ty + 44
    for (rk, nm, cls, no, sc, aw) in rows:
        cv.rect(170, y, 26, 26, fill=t['brand_soft'] if rk <= 3 else t['surface2'], radius=8)
        cv.text(183, y + 13, str(rk), RXS, t['brand'] if rk <= 3 else t['text3'], anchor='mm')
        cv.text(260, y + 13, nm, RSM, t['text'], anchor='lm')
        cv.text(360, y + 13, cls, RSM, t['text2'], anchor='lm')
        cv.text(460, y + 13, no, RXS, t['text3'], anchor='lm')
        cv.text(580, y + 13, sc, RSM, t['text'], anchor='lm')
        if aw != '—':
            cv.badge(700, y + 2, aw, 'approved' if aw == '冠军' else 'info')
        else:
            cv.text(700, y + 13, '—', RSM, t['text3'], anchor='lm')
        cv.rect(170, y + 38, 700, 1, fill=t['border'])
        y += 48

    # 右卡：奖牌榜
    cv.card(944, 322, 366, 760)
    cv.text(968, 350, '奖牌榜 TOP10', RB, t['text'])
    players = [('付博宣', '2401', 2, 0, 0), ('张诗雨', '2402', 1, 1, 1),
               ('李明轩', '2401', 0, 1, 0), ('演示选手1', '2404', 0, 1, 0),
               ('王浩然', '2402', 0, 0, 1), ('演示选手2', '2404', 0, 0, 1)]
    y = 390
    for i, (nm, cls, g, s_, b) in enumerate(players):
        cv.rect(968, y, 24, 24, fill=t['brand_soft'] if i < 3 else t['surface2'], radius=7)
        cv.text(980, y + 12, str(i + 1), RXS, t['brand'] if i < 3 else t['text3'], anchor='mm')
        cv.text(1004, y + 6, nm, RSM, t['text'], anchor='lm')
        cv.text(1004, y + 22, cls, RXS, t['text3'], anchor='lm')
        cv.text(1160, y + 12, f'金 {g}', RXS, '#b8860b', anchor='lm')
        cv.text(1214, y + 12, f'银 {s_}', RXS, '#64748b', anchor='lm')
        cv.text(1268, y + 12, f'铜 {b}', RXS, '#b45309', anchor='lm')
        cv.rect(968, y + 34, 318, 1, fill=t['border'])
        y += 48
    save(cv, name)


# ============================================================
# 我的成绩（学生）
# ============================================================
def render_my_results(name='20-my-results'):
    W, H = 1440, 820
    cv = Canvas(W, H)
    t = cv.t
    cv.topbar(3)
    cv.text(130, 96, '我的成绩', F('msyhbd.ttc', 22 * S), t['text'])
    cv.text(130, 130, '查看你在各场赛事中的成绩、名次与奖项', RSM, t['text3'])
    cv.button(1160, 96, 150, 38, '查看成绩公示 →', 'ghost')

    stats = [('参赛场次', '2', '已有成绩的赛事', t['text']),
             ('获得金牌', '1', '冠军次数', '#b8860b'),
             ('进入前三', '2', '冠亚季军合计', t['success']),
             ('最好名次', '第 1 名', '历史最佳', t['text'])]
    cw = (1180 - 3 * 16) / 4
    for i, (lab, val, sub, color) in enumerate(stats):
        x = 130 + i * (cw + 16)
        cv.card(x, 166, cw, 100)
        cv.text(x + 18, 188, lab, RSM, t['text2'])
        cv.text(x + 18, 214, val, F('msyhbd.ttc', 24 * S), color)
        cv.text(x + 18, 250, sub, RXS, t['text3'])

    cards = [
        ('🏃', '2026 秋季校园马拉松', '冠军', '田径 · 2026-12-16 09:00 · 东校区体育场',
         '1:58:30', 1, 5, 100, '2 小时前'),
        ('🏀', '学院篮球联赛', '亚军', '球类 · 2026-12-11 09:00 · 西区风雨篮球馆',
         '92 分', 2, 22, 95, '1 天前'),
    ]
    for i, (emoji, title, award, meta, score, rank, total, pct, upd) in enumerate(cards):
        x = 130 + i * (594 + 16)
        cv.card(x, 290, 594, 200)
        cv.rect(x + 16, 312, 52, 52, fill=t['brand_soft'], radius=14)
        cv.text(x + 42, 338, emoji, EMOJI_L, t['text'], anchor='mm')
        cv.text(x + 82, 320, title, RB, t['text'])
        aw_color = {'冠军': '#b8860b', '亚军': '#64748b', '季军': '#b45309'}[award]
        aw_bg = {'冠军': '#fff6d8', '亚军': '#eff3f9', '季军': '#fbeee2'}[award]
        w_ = cv.tw(f'🥇 {award}', RSM) + 22
        cv.rect(x + 82 + cv.tw(title, RB) + 10, 312, w_, 22, fill=aw_bg, radius=11)
        cv.text(x + 82 + cv.tw(title, RB) + 10 + w_ / 2, 323, f'🥇 {award}', RSM, aw_color, anchor='mm')
        cv.text(x + 82, 344, meta, RXS, t['text3'])
        cv.text(x + 18, 392, score, F('msyhbd.ttc', 20 * S), t['brand'])
        cv.text(x + 18 + cv.tw(score, F('msyhbd.ttc', 20 * S)) + 14, 398, f'第 {rank} 名', RB, t['text'], anchor='lm')
        cv.text(x + 18 + cv.tw(score, F('msyhbd.ttc', 20 * S)) + 14 + cv.tw(f'第 {rank} 名', RB) + 8,
                400, f'/ 共 {total} 人', RXS, t['text3'], anchor='lm')
        cv.progress(x + 18, 430, 558, pct)
        cv.text(x + 18, 444, f'击败了 {pct}% 的参赛者', RXS, t['text3'])
        cv.text(x + 576, 444, f'{upd}更新', RXS, t['text3'], anchor='ra')
    save(cv, name)


# ============================================================
# 通知中心（学生）
# ============================================================
def render_notifications(name='21-notifications'):
    W, H = 1440, 880
    cv = Canvas(W, H)
    t = cv.t
    cv.topbar(4)
    cv.text(270, 96, '通知中心', F('msyhbd.ttc', 22 * S), t['text'])
    cv.text(270, 130, '报名审核结果、成绩公布等消息会同时以站内通知与邮件方式送达', RSM, t['text3'])
    cv.button(1090, 96, 130, 36, '全部标为已读', 'ghost')
    cv.button(1230, 96, 110, 36, '设置收件邮箱', 'ghost')

    cv.card(270, 166, 900, 96)
    cv.rect(288, 184, 396, 60, fill=t['info_soft'], radius=10)
    icon(cv, 'info', 302, 206, 14, t['info'])
    cv.text(326, 214, '未配置邮件服务：通知仍会生成，但不会真实投递。', RXS, t['info'], anchor='lm')
    cv.text(326, 232, '当前为演示模式：消息会进入通知中心，但不会真实发送邮件。', RXS, t['info'], anchor='lm')

    cv.card(270, 280, 900, 560)
    items = [
        ('result', '🏅', '成绩公布：2026 秋季校园马拉松 第 1 名',
         '你在「2026 秋季校园马拉松」中的成绩为 1:58:30，排名第 1 名，获得冠军。',
         '2 小时前', '📭 仅站内通知', True),
        ('review', '✅', '报名审核通过：2026 秋季校园马拉松',
         '你报名的「2026 秋季校园马拉松」已通过审核，请按时到 东校区体育场 参赛。',
         '3 天前', '📭 仅站内通知', True),
        ('system', '📢', '欢迎使用校园赛事报名管理系统',
         '你可以在「赛事列表」中选择感兴趣的赛事报名，审核结果与成绩会在这里通知你。',
         '5 天前', '📭 仅站内通知', False),
    ]
    y = 300
    for (kind, ico, title, content, tm, mail, unread) in items:
        if unread:
            cv.rect(271, y, 898, 118, fill='#f2f7ff')
        bg = {'review': t['success_soft'], 'result': t['brand_soft'], 'system': t['surface2']}[kind]
        cv.rect(292, y + 18, 38, 38, fill=bg, radius=11)
        cv.text(311, y + 37, ico, EMOJI, t['text'], anchor='mm')
        # 类型徽章
        btxt = {'review': '报名审核', 'result': '成绩公布', 'system': '系统消息'}[kind]
        bcls = {'review': 'info', 'result': 'approved', 'system': ''}[kind]
        bw = cv.badge(346, y + 16, btxt, bcls)
        cv.text(346 + bw + 10, y + 27, title, RM, t['text'], anchor='lm')
        if unread:
            cv.d.ellipse([(1310) * S, (y + 24) * S, (1318) * S, (y + 32) * S], fill=t['danger'])
        cv.text(346, y + 52, content[:52], RSM, t['text2'])
        cv.text(346, y + 76, tm, RXS, t['text3'], anchor='lm')
        mw = cv.tw(mail, RXS) + 16
        cv.rect(346 + 76, y + 68, mw, 17, fill=t['surface2'], radius=8)
        cv.text(346 + 76 + mw / 2, y + 76, mail, RXS, t['text3'], anchor='mm')
        cv.text(1130, y + 76, '查看详情 →', RXS, t['brand'], anchor='lm')
        cv.rect(292, y + 106, 858, 1, fill=t['border'])
        y += 112
    save(cv, name)


# ============================================================
# 成绩管理（后台）
# ============================================================
def render_admin_results(name='22-admin-results'):
    W, H = 1440, 900
    cv = Canvas(W, H)
    t = cv.t
    admin_sidebar(cv, 3)
    admin_header(cv, '成绩管理')

    cv.card(268, 86, 1116, 62)
    cv.rect(286, 100, 1096, 34, fill=t['info_soft'], radius=8)
    icon(cv, 'info', 296, 110, 13, t['info'])
    cv.text(320, 117, '为「已通过审核」的参赛者录入成绩后，系统会自动按成绩排序计算名次与奖项；点击「公布成绩」可一次性向全部参赛者发送站内通知与邮件。',
            RXS, t['info'], anchor='lm')

    stats = [('赛事总数', '10', '含草稿与已结束', t['text'], 'calendar'),
             ('已录入成绩', '21', '条成绩记录', t['text'], 'medal'),
             ('参赛人数', '33', '审核通过人数', t['text'], 'user'),
             ('已出成绩赛事', '3', '成绩已公示', t['success'], 'doc')]
    cw = (1116 - 3 * 16) / 4
    for i, (lab, val, sub, color, kinds) in enumerate(stats):
        x = 268 + i * (cw + 16)
        cv.card(x, 166, cw, 108)
        icon(cv, kinds, x + 18, 180, 14, t['text3'])
        cv.text(x + 38, 186, lab, RSM, t['text2'])
        cv.text(x + 18, 212, val, F('msyhbd.ttc', 22 * S), color)
        cv.text(x + 18, 256, sub, RXS, t['text3'])

    # 搜索栏卡片
    cv.card(268, 292, 1116, 60)
    cv.rect(284, 304, 340, 36, fill=t['surface'], radius=9, outline=t['border'])
    icon(cv, 'search', 296, 315, 14, t['text3'])
    cv.text(320, 322, '搜索赛事名称…', RSM, t['text3'], anchor='lm')
    cv.text(1368, 322, '共 10 场赛事', RSM, t['text3'], anchor='rm')

    # 赛事表格
    cv.card(268, 372, 1116, 470)
    cv.rect(268, 372, 1116, 42, fill=t['surface2'])
    for h_, x in [('赛事', 292), ('参赛人数', 700), ('已录入成绩', 830), ('状态', 1010), ('操作', 1110)]:
        cv.text(x, 393, h_, RXS, t['text2'], anchor='lm')

    rows = [
        ('🏓', '乒乓球单打公开赛', '2026-12-12 09:00', 1, 0, 'published', False),
        ('🎤', '校园好声音决赛', '2026-12-25 09:00', 1, 0, 'published', False),
        ('🎮', '王者荣耀校赛', '2026-12-30 09:00', 2, 0, 'published', False),
        ('🏸', '羽毛球混合团体赛', '2026-12-22 09:00', 1, 0, 'published', False),
        ('⛰️', '冬季越野挑战赛', '2027-01-09 09:00', 1, 0, 'published', False),
        ('💃', '校园健身操大赛', '2027-01-04 09:00', 0, 0, 'published', False),
        ('🏀', '学院篮球联赛', '2026-11-20 09:00', 9, 8, 'closed', True),
    ]
    y = 424
    for (emoji, title, tm, approved, recorded, st, done) in rows:
        cv.rect(290, y + 6, 26, 26, fill=t['brand_soft'], radius=8)
        cv.text(303, y + 19, emoji[:1], RSM, t['brand'], anchor='mm')
        cv.text(326, y + 8, title, RSM, t['text'], anchor='lm')
        cv.text(326, y + 26, tm, RXS, t['text3'], anchor='lm')
        cv.text(700, y + 19, f'{approved} 人', RSM, t['text2'], anchor='lm')
        cv.text(830, y + 19, str(recorded), RSM, t['text'], anchor='lm')
        cv.progress(858, y + 15, 90, approved and (recorded / approved * 100) or 0)
        cv.badge(1010, y + 8, '报名中' if st == 'published' else '已结束', 'published' if st == 'published' else 'closed')
        cv.button(1110, y + 6, 74, 26, '编辑成绩' if done else '录入成绩', 'soft' if done else 'primary')
        cv.button(1190, y + 6, 74, 26, '查看公示', 'ghost')
        cv.button(1270, y + 6, 74, 26, '公布成绩', 'ghost')
        cv.rect(290, y + 44, 1072, 1, fill=t['border'])
        y += 56
    save(cv, name)


if __name__ == '__main__':
    render_results()
    render_my_results()
    render_notifications()
    render_admin_results()
    print('\n输出目录:', OUT)


# ============================================================
# 附加图：分类按钮数字随「只看报名中」联动变化
# ============================================================
def render_chip_compare(name='23-chip-filter-compare'):
    """并排展示勾选 / 取消「只看报名中」时，分类数字的变化。"""
    W, H = 1440, 340
    cv = Canvas(W, H)
    t = cv.t

    def draw_bar(y, checked, caption):
        cv.text(130, y - 40, caption, F('msyhbd.ttc', 14 * S), t['text'])
        cv.rect(130, y, 1180, 66, fill=t['surface'], radius=14, outline=t['border'])
        # 搜索框
        cv.rect(146, y + 15, 330, 36, fill=t['surface'], radius=9, outline=t['border'])
        icon(cv, 'search', 162, y + 26, 14, t['text3'])
        cv.text(186, y + 33, '搜索赛事名称、地点或介绍…', RSM, t['text3'], anchor='lm')
        # 分类按钮：勾选时 6 场，取消时 9 场
        data = ([('', '全部', 6, True), ('🏃', '田径', 1, False), ('🏀', '球类', 2, False),
                 ('🎮', '电竞赛', 1, False), ('🎤', '文艺赛', 2, False)] if checked else
                [('', '全部', 9, True), ('🏃', '田径', 2, False), ('🏀', '球类', 4, False),
                 ('🎮', '电竞赛', 1, False), ('🎤', '文艺赛', 2, False)])
        cx = 496
        for ico, label, cnt, on in data:
            lw = cv.tw(label, RSM)
            w = lw + 44 + (18 if ico else 0)
            if on:
                cv.rect(cx, y + 18, w, 30, fill=t['brand'], radius=15)
                cv.text(cx + 13, y + 33, label, RSM, '#ffffff', anchor='lm')
                bx = cx + 13 + lw + 6
                cv.rect(bx, y + 25, 24, 18, fill='#ffffff', radius=9)
                cv.text(bx + 12, y + 34, str(cnt), RXS, t['brand'], anchor='mm')
            else:
                cv.rect(cx, y + 18, w, 30, fill=t['surface'], radius=15, outline=t['border'])
                x0 = cx + 12
                if ico:
                    cv.text(x0, y + 33, ico, EMOJI, t['text2'], anchor='lm')
                    x0 += 18
                cv.text(x0, y + 33, label, RSM, t['text2'], anchor='lm')
                bx = x0 + lw + 6
                cv.rect(bx, y + 25, 24, 18, fill=t['surface2'], radius=9)
                cv.text(bx + 12, y + 34, str(cnt), RXS, t['text3'], anchor='mm')
            cx += w + 8
        # 复选框
        cv.rect(1290, y + 26, 16, 16, fill=t['brand'] if checked else t['surface'], radius=4,
                outline=None if checked else t['border'])
        if checked:
            cv.text(1298, y + 33, '✓', RXS, '#ffffff', anchor='mm')
        cv.text(1312, y + 34, '只看报名中', RSM, t['text2'], anchor='lm')

    draw_bar(90, True, '① 勾选「只看报名中」→ 全部 6 场，各分类数字随筛选变化')
    draw_bar(240, False, '② 取消勾选 → 全部 9 场（含 3 场已结束），各分类数字同步增加')
    save(cv, name)


if __name__ == '__main__':
    render_results()
    render_my_results()
    render_notifications()
    render_admin_results()
    render_chip_compare()
    print('\n输出目录:', OUT)
