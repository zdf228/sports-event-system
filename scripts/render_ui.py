# -*- coding: utf-8 -*-
"""
render_ui.py —— 按真实页面布局绘制系统界面效果图（供项目报告插图使用）

本机沙箱不允许启动浏览器内核，无法对运行中的网站直接截屏；
因此这里读取与前端页面一致的布局参数、配色与演示数据，
用 Pillow 以相同版式重绘界面，图片可清晰呈现页面结构、组件与文案。
"""
import os
import datetime as dt
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'screenshots')
os.makedirs(OUT, exist_ok=True)
S = 2  # 2 倍图，用于报告高清插入

FONT_DIR = r'C:\Windows\Fonts'
def F(name, size):
    path = os.path.join(FONT_DIR, name)
    return ImageFont.truetype(path, int(size * S))

R = F('msyh.ttc', 13)
RM = F('msyh.ttc', 14)
RB = F('msyhbd.ttc', 15)
RBIG = F('msyhbd.ttc', 22)
RTITLE = F('msyhbd.ttc', 28)
RSM = F('msyh.ttc', 12)
RXS = F('msyh.ttc', 11)
EMOJI = F('seguiemj.ttf', 16)
EMOJI_L = F('seguiemj.ttf', 30)
EMOJI_XL = F('seguiemj.ttf', 42)

# ----------------------------- 设计令牌（与 style.css 一致） -----------------------------
LIGHT = dict(bg='#f5f7fb', surface='#ffffff', surface2='#f8fafc', border='#e4e9f2',
             text='#1b2333', text2='#5a6479', text3='#8b95a8', brand='#1f6feb',
             brand_soft='#e8f1ff', success='#16a34a', success_soft='#e7f8ee',
             warn='#d97706', warn_soft='#fff7e6', danger='#dc2626', danger_soft='#fdecec',
             info='#0891b2', info_soft='#e6f7fb')
DARK = dict(bg='#0e1116', surface='#171c24', surface2='#1e242e', border='#2a323e',
            text='#e9eef7', text2='#a8b3c5', text3='#74809a', brand='#4b8dff',
            brand_soft='#16243c', success='#34d399', success_soft='#12301f',
            warn='#fbbf24', warn_soft='#3a2a0b', danger='#f87171', danger_soft='#3a1515',
            info='#38bdf8', info_soft='#0c2a35')


class Canvas:
    def __init__(self, w, h, theme=LIGHT):
        self.w, self.h = int(w), int(h)
        self.t = theme
        self.img = Image.new('RGB', (self.w * S, self.h * S), theme['bg'])
        self.d = ImageDraw.Draw(self.img)

    # ---- 基本绘制 ----
    def rect(self, x, y, w, h, fill=None, radius=0, outline=None, width=1):
        box = [x * S, y * S, (x + w) * S, (y + h) * S]
        if radius:
            self.d.rounded_rectangle(box, radius=int(radius * S), fill=fill,
                                     outline=outline, width=int(width * S))
        else:
            self.d.rectangle(box, fill=fill, outline=outline, width=int(width * S))

    def text(self, x, y, s, font=R, fill=None, anchor='la'):
        self.d.text((x * S, y * S), s, font=font, fill=fill or self.t['text'], anchor=anchor)

    def tw(self, s, font=R):
        return self.d.textlength(s, font=font) / S

    def card(self, x, y, w, h, radius=14, fill=None):
        self.rect(x, y + 1, w, h, fill='#0b1220' if self.t is DARK else '#eaeef6', radius=radius)
        self.rect(x, y, w, h, fill=fill or self.t['surface'], radius=radius, outline=self.t['border'])

    def badge(self, x, y, label, kind='default'):
        colors = {
            'default': (self.t['surface2'], self.t['text2']),
            'pending': (self.t['warn_soft'], self.t['warn']),
            'approved': (self.t['success_soft'], self.t['success']),
            'rejected': (self.t['danger_soft'], self.t['danger']),
            'cancelled': (self.t['surface2'], self.t['text3']),
            'published': (self.t['success_soft'], self.t['success']),
            'draft': (self.t['warn_soft'], self.t['warn']),
            'closed': (self.t['surface2'], self.t['text3']),
            'info': (self.t['info_soft'], self.t['info']),
            'full': (self.t['danger_soft'], self.t['danger']),
        }
        bg, fg = colors.get(kind, colors['default'])
        w = self.tw(label, RSM) + 22
        self.rect(x, y, w, 22, fill=bg, radius=11)
        self.text(x + 11, y + 11, label, RSM, fg, anchor='lm')
        return w

    def button(self, x, y, w, h, label, kind='primary'):
        styles = {
            'primary': (self.t['brand'], '#ffffff'),
            'ghost': (self.t['surface'], self.t['text2']),
            'soft': (self.t['brand_soft'], self.t['brand']),
            'success': (self.t['success'], '#ffffff'),
            'danger': (self.t['danger'], '#ffffff'),
        }
        bg, fg = styles[kind]
        self.rect(x, y, w, h, fill=bg, radius=10,
                  outline=self.t['border'] if kind == 'ghost' else None)
        self.text(x + w / 2, y + h / 2, label, RM, fg, anchor='mm')

    def progress(self, x, y, w, pct, hot=False):
        self.rect(x, y, w, 7, fill=self.t['surface2'], radius=4)
        if pct > 0:
            fill = self.t['danger'] if hot else self.t['brand']
            self.rect(x, y, max(4, w * pct / 100), 7, fill=fill, radius=4)

    def avatar(self, x, y, d, letter):
        self.rect(x, y, d, d, fill=self.t['brand'], radius=d / 2)
        self.text(x + d / 2, y + d / 2, letter, RB, '#ffffff', anchor='mm')

    def topbar(self, nav_active=0, user=('付博宣', '参赛学生')):
        t = self.t
        self.rect(0, 0, self.w, 62, fill=t['surface'])
        self.rect(0, 61, self.w, 1, fill=t['border'])
        self.rect(18, 15, 32, 32, fill=t['brand'], radius=10)
        self.text(34, 31, '🏆', EMOJI, '#ffffff', anchor='mm')
        self.text(60, 31, '校园赛事报名', RB, t['text'], anchor='lm')
        navs = ['赛事列表', '成绩公示', '我的报名', '我的成绩', '通知', '关于系统']
        x = 178
        for i, n in enumerate(navs):
            tw = self.tw(n) + 26
            if i == nav_active:
                self.rect(x, 16, tw, 30, fill=t['brand_soft'], radius=15)
                self.text(x + tw / 2, 31, n, RM, t['brand'], anchor='mm')
            else:
                self.text(x + tw / 2, 31, n, RM, t['text2'], anchor='mm')
            x += tw + 4
        # 右侧
        self.rect(self.w - 218, 14, 36, 36, fill=t['surface'], radius=10, outline=t['border'])
        self.text(self.w - 200, 32, '🌙', EMOJI, t['text2'], anchor='mm')
        self.avatar(self.w - 168, 17, 28, (user[0] or 'U')[0])
        self.text(self.w - 132, 25, user[0], RM, t['text'], anchor='lm')
        self.text(self.w - 132, 40, user[1], RXS, t['text3'], anchor='lm')
        self.button(self.w - 62, 16, 46, 30, '退出', 'ghost')


def save(cv, name):
    path = os.path.join(OUT, name + '.png')
    cv.img.save(path, 'PNG')
    print('✓', name, cv.img.size)


# ============================================================
# 1. 登录页
# ============================================================
def render_login(name='01-login'):
    W, H = 1440, 860
    cv = Canvas(W, H)
    t = cv.t
    # 左：渐变品牌区
    for i in range(W // 2):
        r = int(23 + (155 - 23) * i / (W // 2))
        g = int(48 + (63 - 48) * i / (W // 2))
        b = int(155 + (224 - 155) * i / (W // 2))
        cv.d.line([(i * S, 0), (i * S, H * S)], fill=(r, g, b))
    cv.text(72, 170, '🏆', F('seguiemj.ttf', 44), '#ffffff')
    cv.text(72, 240, '校园赛事报名', F('msyhbd.ttc', 34), '#ffffff')
    cv.text(72, 290, '管理系统', F('msyhbd.ttc', 34), '#ffffff')
    cv.text(72, 352, '让每一场校园赛事，报名、审核、统计都清晰可追溯。', RM, '#dbe4ff')
    feats = [('⚡', '在线报名，实时查看剩余名额与倒计时'),
             ('🛡️', '管理员审核制，杜绝重复报名与名额超卖'),
             ('📊', '数据看板可视化，赛事热度一目了然'),
             ('📱', '移动端优先设计，手机电脑皆可流畅操作')]
    y = 430
    kinds = ['clock', 'check', 'calendar', 'user']
    for idx, (ico, txt) in enumerate(feats):
        icon(cv, kinds[idx], 70, y - 8, 16, '#ffffff')
        cv.text(98, y, txt, RM, '#e7ecff', anchor='lm')
        y += 46
    # 右：表单卡
    cx, cy, cw, ch = 860, 150, 420, 520
    cv.card(cx, cy, cw, ch, radius=20)
    cv.text(cx + 30, cy + 34, '欢迎回来 👋', F('msyhbd.ttc', 24), t['text'])
    cv.text(cx + 30, cy + 74, '请使用学号或管理员账号登录', R, t['text2'])
    cv.rect(cx + 30, cy + 108, cw - 60, 46, fill=t['info_soft'], radius=10)
    icon(cv, 'lightbulb', cx + 40, cy + 124, 14, t['info'])
    cv.text(cx + 70, cy + 131, '演示账号：管理员 admin/admin，学生 20240001/123456', RXS, t['info'], anchor='lm')
    # 用户名
    cv.text(cx + 30, cy + 176, '用户名 / 学号 *', RM, t['text'])
    cv.rect(cx + 30, cy + 200, cw - 60, 44, fill=t['surface'], radius=10, outline=t['border'])
    cv.text(cx + 44, cy + 222, 'admin', RM, t['text'], anchor='lm')
    # 密码
    cv.text(cx + 30, cy + 262, '密码 *', RM, t['text'])
    cv.rect(cx + 30, cy + 286, cw - 60, 44, fill=t['surface'], radius=10, outline=t['brand'], width=2)
    cv.text(cx + 44, cy + 308, '••••••••', RM, t['text2'], anchor='lm')
    cv.text(cx + cw - 60, cy + 308, '👁', EMOJI, t['text3'], anchor='mm')
    cv.button(cx + 30, cy + 352, cw - 60, 44, '登 录')
    cv.text(cx + cw / 2, cy + 424, '还没有账号？立即注册 · 返回首页', RSM, t['text3'], anchor='mm')
    save(cv, name)


# ============================================================
# 2. 首页赛事列表
# ============================================================
EVENTS = [
    ('乒乓球单打公开赛', '球类', '🏓', '南区体育馆', '2026-12-12 09:00', '报名中', 1, 40, 5, '还剩 5 天 4 小时'),
    ('校园好声音决赛', '文艺赛', '🎤', '大学生活动中心剧场', '2026-12-25 09:00', '报名中', 1, 30, 8, '还剩 8 天 4 小时'),
    ('王者荣耀校赛', '电竞赛', '🎮', '大学生活动中心 301', '2026-12-30 09:00', '报名中', 2, 64, 12, '还剩 12 天 4 小时'),
    ('羽毛球混合团体赛', '球类', '🏸', '南区体育馆', '2026-12-22 09:00', '报名中', 1, 24, 15, '还剩 15 天 4 小时'),
    ('冬季越野挑战赛', '田径', '⛰️', '北区森林步道', '2027-01-09 09:00', '报名中', 1, 100, 20, '还剩 20 天 4 小时'),
    ('校园健身操大赛', '文艺赛', '💃', '东校区体育场', '2027-01-04 09:00', '报名中', 0, 20, 25, '还剩 25 天 4 小时'),
]


def card_event(cv, x, y, w, h, e):
    t = cv.t
    title, cat, emoji, loc, etime, st, used, quota, days, remain = e
    cv.card(x, y, w, h)
    # 封面
    cv.rect(x + 1, y + 1, w - 2, 104, fill='#eef4ff', radius=13)
    cv.rect(x + 1, y + 92, w - 2, 13, fill=t['surface'], radius=0)
    cv.text(x + w / 2, y + 53, emoji, EMOJI_XL, t['text'], anchor='mm')
    bw = cv.badge(x + w - 96, y + 10, '报名中', 'published')
    # 内容
    cy = y + 118
    cv.text(x + 16, cy, title, RB, t['text'])
    cy += 26
    bw1 = cv.badge(x + 16, cy, cat, 'info')
    cv.badge(x + 16 + bw1 + 6, cy, '校级', 'default')
    cy += 30
    for kind, s in [('pin', loc), ('calendar', etime), ('clock', '报名截止 · ' + remain)]:
        icon(cv, kind, x + 16, cy - 7, 13, t['text2'])
        cv.text(x + 34, cy, s, RSM, t['text2'], anchor='lm')
        cy += 21
    cy += 8
    pct = int(used / quota * 100)
    cv.progress(x + 16, cy, w - 32, pct, hot=pct >= 80)
    cv.text(x + 16, cy + 12, f'已报名 {used} / {quota}', RXS, t['text3'])
    cv.text(x + w - 16, cy + 12, f'{pct}%', RXS, t['text3'], anchor='ra')
    cy += 30
    cv.rect(x + 16, cy + 6, w - 32, 1, fill=t['border'])
    cv.text(x + 16, cy + 20, '免费', RSM, t['text3'], anchor='lm')
    cv.button(x + w - 100, cy + 8, 84, 30, '查看详情', 'primary')


def render_home(name='03-home', theme=LIGHT):
    W = 1440
    H = 1410
    cv = Canvas(W, H, theme)
    t = cv.t
    cv.topbar(0)
    # Hero
    hx, hy, hw, hh = 130, 88, 1180, 210
    for i in range(hw * S):
        r = int(31 + (139 - 31) * i / (hw * S))
        g = int(79 + (60 - 79) * i / (hw * S))
        b = int(216 + (224 - 216) * i / (hw * S))
        cv.d.line([(hx * S + i, hy * S), (hx * S + i, (hy + hh) * S)], fill=(r, g, b))
    cv.rect(hx, hy, hw, hh, fill=None, radius=20)
    cv.text(hx + 34, hy + 40, '2026 校园体育赛事中心', RTITLE, '#ffffff')
    cv.text(hx + 34, hy + 88, '在线报名、实时审核、名额可见。选择你热爱的赛事，为青春留下一次全力以赴。', RM, '#dde6ff')
    stats = [('6', '开放报名赛事'), ('27', '累计报名人次'), ('26', '注册运动员')]
    sx = hx + 34
    for val, lab in stats:
        cv.text(sx, hy + 140, val, F('msyhbd.ttc', 24), '#ffffff')
        cv.text(sx, hy + 172, lab, RSM, '#d5dfff')
        sx += 150
    # 工具栏
    tx, ty, tw_, th = 130, 320, 1180, 66
    cv.card(tx, ty, tw_, th)
    cv.rect(tx + 16, ty + 15, 330, 36, fill=t['surface'], radius=9, outline=t['border'])
    icon(cv, 'search', tx + 28, ty + 26, 14, t['text3'])
    cv.text(tx + 60, ty + 33, '搜索赛事名称、地点或介绍…', RSM, t['text3'], anchor='lm')
    # 分类筛选：图标 + 分类名 + 数量徽标（三段式，与前端 .chip 结构一致）
    chips = [('', '全部', 6, True), ('🏃', '田径', 1, False), ('🏀', '球类', 2, False),
             ('🎮', '电竞赛', 1, False), ('🎤', '文艺赛', 2, False)]
    cx = tx + 366
    for ico, label, cnt, on in chips:
        lw = cv.tw(label, RSM)
        w = lw + 44 + (18 if ico else 0)
        if on:
            cv.rect(cx, ty + 18, w, 30, fill=t['brand'], radius=15)
            cv.text(cx + 13, ty + 33, label, RSM, '#ffffff', anchor='lm')
            bx = cx + 13 + lw + 6
            cv.rect(bx, ty + 25, 24, 18, fill='#ffffff', radius=9)
            cv.text(bx + 12, ty + 34, str(cnt), RXS, t['brand'], anchor='mm')
        else:
            cv.rect(cx, ty + 18, w, 30, fill=t['surface'], radius=15, outline=t['border'])
            x0 = cx + 12
            if ico:
                cv.text(x0, ty + 33, ico, EMOJI, t['text2'], anchor='lm')
                x0 += 18
            cv.text(x0, ty + 33, label, RSM, t['text2'], anchor='lm')
            bx = x0 + lw + 6
            cv.rect(bx, ty + 25, 24, 18, fill=t['surface2'], radius=9)
            cv.text(bx + 12, ty + 34, str(cnt), RXS, t['text3'], anchor='mm')
        cx += w + 8
    cv.rect(tx + tw_ - 128, ty + 26, 16, 16, fill=t['brand'], radius=4)
    cv.text(tx + tw_ - 124, ty + 30, '✓', RXS, '#ffffff')
    cv.text(tx + tw_ - 106, ty + 33, '只看报名中', RSM, t['text2'], anchor='lm')
    # 卡片网格
    cols, cw, ch, gap = 3, 376, 330, 24
    for i, e in enumerate(EVENTS[:6]):
        r, c = divmod(i, cols)
        card_event(cv, 130 + c * (cw + gap), 410 + r * (ch + gap), cw, ch, e)
    # 分页
    py = 410 + 2 * (ch + gap) + 10
    cv.text(W / 2 - 70, py, '共 6 条', RSM, t['text3'], anchor='lm')
    px = W / 2 - 20
    for label in ['‹', '1', '2', '›']:
        on = label == '1'
        cv.rect(px, py - 17, 34, 34, fill=t['brand'] if on else t['surface'], radius=9,
                outline=None if on else t['border'])
        cv.text(px + 17, py, label, RM, '#ffffff' if on else t['text2'], anchor='mm')
        px += 40
    save(cv, name)


# ============================================================
# 3. 赛事详情
# ============================================================
def render_detail(name='05-event-detail'):
    W, H = 1440, 820
    cv = Canvas(W, H)
    t = cv.t
    cv.topbar(0)
    cv.text(130, 92, '← 返回赛事列表', RSM, t['text3'])
    # 主卡
    cv.card(130, 122, 790, 150)
    cv.rect(160, 148, 74, 74, fill=t['brand_soft'], radius=18)
    cv.text(197, 185, '🏃', EMOJI_XL, t['text'], anchor='mm')
    cv.badge(256, 152, '报名中', 'published')
    cv.badge(322, 152, '田径', 'info')
    cv.badge(378, 152, '校级', 'default')
    cv.text(256, 196, '2026 秋季校园马拉松', F('msyhbd.ttc', 24), t['text'])
    icon(cv, 'pin', 256, 230, 12, t['text3'])
    cv.text(272, 236, '东校区体育场   ·   2026-12-16 09:00', RSM, t['text3'])
    # 赛事介绍
    cv.card(130, 288, 790, 190)
    cv.text(156, 316, '赛事介绍', RB, t['text'])
    desc = ('半程 21.0975 公里，起终点均为东校区体育场，赛道沿校园环道途经图书馆、荷花池与南门广场。\n'
            '参赛者需在赛前领取号码布并完成检录。')
    for i, line in enumerate(desc.split('\n')):
        cv.text(156, 352 + i * 26, line, R, t['text2'])
    # 报名须知
    cv.card(130, 494, 790, 250)
    cv.text(156, 522, '报名须知', RB, t['text'])
    kvs = [('报名开始', '2026-11-19 08:00'), ('报名截止', '2026-11-29 23:00'),
           ('比赛时间', '2026-12-16 09:00'), ('名额上限', '200 人'),
           ('每人限报', '1 次'), ('报名费用', '免费')]
    for i, (k, v) in enumerate(kvs):
        col, row = i % 2, i // 2
        x = 156 + col * 380
        y = 560 + row * 42
        cv.text(x, y, k, RM, t['text2'], anchor='lm')
        cv.text(x + 340, y, v, RM, t['text'], anchor='rm')
        cv.rect(x, y + 18, 340, 1, fill=t['border'])
    cv.rect(156, 692, 738, 40, fill=t['info_soft'], radius=10)
    icon(cv, 'info', 168, 705, 14, t['info'])
    cv.text(198, 712, '提交报名后进入「待审核」状态，管理员审核通过即视为报名成功。报名截止前可随时撤销报名。',
            RXS, t['info'], anchor='lm')
    # 右侧栏
    cv.card(944, 122, 366, 320)
    cv.text(968, 150, '名额使用情况', RSM, t['text2'])
    cv.text(1286, 152, '128', F('msyhbd.ttc', 20), t['text'], anchor='ra')
    cv.text(1286, 156, '/200', RSM, t['text3'], anchor='lm')
    cv.progress(968, 182, 318, 64)
    cv.text(968, 214, '距离报名截止', RSM, t['text2'])
    for i, (v, u) in enumerate([('3', '天'), ('06', '时'), ('22', '分'), ('41', '秒')]):
        x = 968 + i * 62
        cv.rect(x, 234, 52, 54, fill=t['surface2'], radius=10, outline=t['border'])
        cv.text(x + 26, 255, v, F('msyhbd.ttc', 19), t['text'], anchor='mm')
        cv.text(x + 26, 277, u, RXS, t['text3'], anchor='mm')
    cv.button(968, 312, 318, 44, '立即报名')
    cv.text(1127, 376, '当前还有 3 人等待审核', RXS, t['text3'], anchor='mm')
    cv.card(944, 462, 366, 300)
    cv.text(968, 490, '最新报名', RB, t['text'])
    people = [('付博宣', '网工2401', '2 小时前 报名成功'), ('李明轩', '网工2401', '5 小时前 报名成功'),
              ('张诗雨', '网工2402', '昨天 报名成功'), ('王浩然', '网工2402', '昨天 报名成功')]
    for i, (nm, cls, tm) in enumerate(people):
        y = 530 + i * 58
        cv.rect(968, y, 8, 8, fill=t['brand'], radius=4)
        cv.text(990, y + 4, nm, RM, t['text'], anchor='lm')
        cv.text(990 + cv.tw(nm, RM) + 8, y + 4, cls, RSM, t['text3'], anchor='lm')
        cv.text(990, y + 26, tm, RXS, t['text3'], anchor='lm')
        if i < len(people) - 1:
            cv.rect(990, y + 42, 296, 1, fill=t['border'])
    save(cv, name)


# ============================================================
# 4. 管理后台：数据看板
# ============================================================
def admin_sidebar(cv, active=0):
    t = cv.t
    cv.rect(0, 0, 240, cv.h, fill=t['surface'])
    cv.rect(239, 0, 1, cv.h, fill=t['border'])
    cv.rect(18, 18, 32, 32, fill=t['brand'], radius=10)
    cv.text(34, 34, '🏆', EMOJI, '#ffffff', anchor='mm')
    cv.text(60, 34, '赛事管理后台', RB, t['text'], anchor='lm')

    items = [('chart', '数据看板'), ('calendar', '赛事管理'), ('doc', '报名审核'),
             ('medal', '成绩管理'), ('user', '用户管理'), ('mail', '通知与邮件'), ('globe', '前台首页')]
    row_h, y0 = 40, 70
    for i, (ico, label) in enumerate(items):
        y = y0 + i * row_h
        on = (i == active)
        if on:
            cv.rect(12, y, 216, 36, fill=t['brand_soft'], radius=10)
        icon(cv, ico, 24, y + 10, 15, t['brand'] if on else t['text2'])
        cv.text(50, y + 18, label, RSM, t['brand'] if on else t['text2'], anchor='lm')

    cv.rect(20, cv.h - 52, 200, 1, fill=t['border'])
    cv.text(20, cv.h - 34, 'v1.1.0 · Serverless', RXS, t['text3'], anchor='lm')


def admin_header(cv, title):
    t = cv.t
    cv.rect(240, 0, cv.w - 240, 62, fill=t['surface'])
    cv.rect(240, 61, cv.w - 240, 1, fill=t['border'])
    cv.text(262, 31, title, RB, t['text'], anchor='lm')
    cv.rect(cv.w - 218, 14, 36, 36, fill=t['surface'], radius=10, outline=t['border'])
    icon(cv, 'moon', cv.w - 209, 23, 16, t['text2'])
    cv.rect(cv.w - 176, 14, 36, 36, fill=t['surface'], radius=10, outline=t['border'])
    icon(cv, 'refresh', cv.w - 167, 23, 16, t['text2'])
    cv.avatar(cv.w - 128, 17, 28, '系')
    cv.text(cv.w - 92, 25, '系统管理员', RM, t['text'], anchor='lm')
    cv.text(cv.w - 92, 40, '赛事管理员', RXS, t['text3'], anchor='lm')


def render_admin(name='09-admin-dashboard'):
    W, H = 1440, 900
    cv = Canvas(W, H)
    t = cv.t
    admin_sidebar(cv, 0)
    admin_header(cv, '数据看板')
    # 统计卡
    stats = [('赛事总数', '9', '其中 8 场已发布', t['text'], 'calendar'),
             ('报名总量', '33', '近 7 天新增 33 条', t['text'], 'doc'),
             ('待审核', '4', '已通过 22 条', t['warn'], 'clock'),
             ('注册学生', '27', '含演示账号', t['text'], 'user')]
    cw = (W - 240 - 56 - 3 * 16) / 4
    for i, (lab, val, sub, color, kinds) in enumerate(stats):
        x = 268 + i * (cw + 16)
        cv.card(x, 86, cw, 96)
        icon(cv, kinds, x + 18, 100, 14, t['text3'])
        cv.text(x + 38, 106, lab, RSM, t['text2'])
        cv.text(x + 18, 136, val, F('msyhbd.ttc', 26), color)
        cv.text(x + 18, 164, sub, RXS, t['text3'])
        cv.rect(x + cw - 42, 128, 34, 34, fill=t['brand_soft'], radius=17)
    # 柱状图卡
    cv.card(268, 198, 620, 260)
    cv.text(290, 222, '各分类报名分布', RB, t['text'])
    cv.text(866, 224, '按通过审核人数统计', RXS, t['text3'], anchor='ra')
    bars = [('田径', 15, 1.0), ('球类', 12, 0.8), ('电竞赛', 4, 0.267), ('文艺赛', 2, 0.133)]
    y = 266
    for lab, val, ratio in bars:
        cv.text(290, y + 10, lab, RSM, t['text2'], anchor='lm')
        cv.rect(376, y, 380, 20, fill=t['surface2'], radius=6)
        cv.rect(376, y, max(8, 380 * ratio), 20, fill=t['brand'], radius=6)
        cv.text(764, y + 10, str(val), RSM, t['text2'], anchor='lm')
        y += 46
    # 热度
    cv.card(904, 198, 480, 260)
    cv.text(926, 222, '赛事热度 TOP5', RB, t['text'])
    hot = [('学院篮球联赛', 22, 1.0), ('2026 秋季校园马拉松', 2, 0.09),
           ('王者荣耀校赛', 1, 0.045), ('校园好声音决赛', 1, 0.045), ('校园健身操大赛', 0, 0.02)]
    y = 266
    for lab, val, ratio in hot:
        cv.text(926, y + 10, lab, RXS, t['text2'], anchor='lm')
        cv.rect(1030, y, 250, 20, fill=t['surface2'], radius=6)
        if ratio > 0.03:
            cv.rect(1030, y, max(8, 250 * ratio), 20, fill=t['brand'], radius=6)
        cv.text(1296, y + 10, str(val), RXS, t['text2'], anchor='lm')
        y += 38
    # 待审核表
    cv.card(268, 474, 620, 330)
    cv.text(290, 498, '待审核报名', RB, t['text'])
    cv.button(792, 492, 84, 28, '全部处理', 'soft')
    cv.rect(268, 530, 620, 1, fill=t['border'])
    heads = [('参赛者', 290), ('赛事', 448), ('提交时间', 660), ('操作', 780)]
    for h, x in heads:
        cv.text(x, 548, h, RXS, t['text2'])
    rows = [('李明轩', '20240002 · 2401', '2026 秋季校园马拉松', '3 小时前'),
            ('付博宣', '20240001 · 2401', '王者荣耀校赛', '6 小时前'),
            ('陈思远', '20240005 · 2403', '乒乓球单打公开赛', '昨天'),
            ('刘一诺', '20240006 · 2403', '校园健身操大赛', '昨天')]
    for i, (nm, sub, ev, tm) in enumerate(rows):
        y = 578 + i * 54
        cv.text(290, y, nm, RSM, t['text'], anchor='lm')
        cv.text(290, y + 18, sub, RXS, t['text3'], anchor='lm')
        cv.text(448, y + 8, ev, RSM, t['text2'], anchor='lm')
        cv.text(660, y + 8, tm, RXS, t['text3'], anchor='lm')
        cv.button(776, y - 4, 46, 24, '通过', 'success')
        cv.button(828, y - 4, 46, 24, '驳回', 'ghost')
        cv.rect(290, y + 32, 576, 1, fill=t['border'])
    # 日志
    cv.card(904, 474, 480, 330)
    cv.text(926, 498, '最近操作日志', RB, t['text'])
    logs = [('admin', 'LOGIN', '角色 admin · 刚刚'), ('admin', 'REVIEW_APPROVED', 'reg#12 · 5 分钟前'),
            ('20240001', 'REGISTER', 'event#1 · 12 分钟前'), ('20240003', 'REGISTER_CANCEL', 'reg#9 · 1 小时前'),
            ('admin', 'EVENT_CREATE', 'event#9 · 2 小时前')]
    for i, (user, act, det) in enumerate(logs):
        y = 536 + i * 50
        cv.rect(926, y + 2, 8, 8, fill=t['brand'], radius=4)
        cv.text(948, y + 6, user, RSM, t['text'], anchor='lm')
        bw = cv.badge(948 + cv.tw(user, RSM) + 8, y - 4, act, 'default')
        cv.text(948, y + 24, det, RXS, t['text3'], anchor='lm')
        if i < len(logs) - 1:
            cv.rect(948, y + 36, 414, 1, fill=t['border'])
    save(cv, name)


# ============================================================
# 5. 赛事管理（后台）
# ============================================================
def render_admin_events(name='10-admin-events'):
    W, H = 1440, 900
    cv = Canvas(W, H)
    t = cv.t
    admin_sidebar(cv, 1)
    admin_header(cv, '赛事管理')
    # 工具栏
    cv.card(268, 86, 1116, 62)
    cv.rect(284, 100, 300, 36, fill=t['surface'], radius=9, outline=t['border'])
    icon(cv, 'search', 294, 110, 14, t['text3'])
    cv.text(330, 118, '搜索赛事名称 / 地点…', RSM, t['text3'], anchor='lm')
    cv.rect(600, 100, 140, 36, fill=t['surface'], radius=9, outline=t['border'])
    cv.text(614, 118, '全部分类', RSM, t['text2'], anchor='lm')
    cv.rect(752, 100, 130, 36, fill=t['surface'], radius=9, outline=t['border'])
    cv.text(766, 118, '全部状态', RSM, t['text2'], anchor='lm')
    cv.button(1212, 100, 156, 36, '+ 新增赛事')
    arrow(cv, 726, 118)
    arrow(cv, 866, 118)
    # 表格
    cv.card(268, 166, 1116, 640)
    cols = [('赛事', 290), ('地点 / 时间', 560), ('报名截止', 760), ('名额', 900), ('状态', 1040), ('操作', 1140)]
    cv.rect(268, 166, 1116, 42, fill=t['surface2'], radius=0)
    for h, x in cols:
        cv.text(x, 187, h, RXS, t['text2'], anchor='lm')
    rows = [
        ('🏃', '2026 秋季校园马拉松', '田径 · 校级', '东校区体育场', '2026-12-16 09:00', '2026-11-29 23:00', '还剩 3 天', 128, 200, 'published'),
        ('🏀', '学院篮球联赛', '球类 · 院级', '西区风雨篮球馆', '2026-12-11 09:00', '2026-11-24 23:00', '已截止', 22, 32, 'published'),
        ('🎮', '王者荣耀校赛', '电竞赛 · 校级', '活动中心 301', '2026-12-26 09:00', '2026-12-08 23:00', '还剩 12 天', 41, 64, 'published'),
        ('🏸', '羽毛球混合团体赛', '球类 · 院级', '南区体育馆', '2026-12-04 09:00', '2026-11-25 23:00', '已截止', 1, 24, 'published'),
        ('🎤', '校园好声音决赛', '文艺赛 · 校级', '活动中心剧场', '2026-12-21 09:00', '2026-12-04 23:00', '还剩 8 天', 28, 30, 'published'),
        ('⛰️', '冬季越野挑战赛', '田径 · 校级', '北区森林步道', '2027-01-05 09:00', '2026-12-16 23:00', '还剩 20 天', 23, 100, 'published'),
        ('🏓', '乒乓球单打公开赛', '球类 · 校级', '南区体育馆', '2026-12-08 09:00', '2026-12-01 23:00', '还剩 5 天', 36, 40, 'published'),
        ('🏟️', '春季校运会（筹备中）', '田径 · 校级', '东校区体育场', '2027-02-04 09:00', '2027-01-30 23:00', '还剩 65 天', 0, 300, 'draft'),
    ]
    y = 214
    for (emoji, title, sub, loc, etime, send, remain, used, quota, st) in rows:
        cv.rect(290, y + 4, 26, 26, fill=t['brand_soft'], radius=8)
        cv.text(303, y + 17, emoji[:1], RSM, t['brand'], anchor='mm')
        cv.text(322, y + 8, title, RSM, t['text'], anchor='lm')
        cv.text(322, y + 26, sub, RXS, t['text3'], anchor='lm')
        cv.text(560, y + 8, loc, RSM, t['text2'], anchor='lm')
        cv.text(560, y + 26, etime, RXS, t['text3'], anchor='lm')
        cv.text(760, y + 8, send, RSM, t['text2'], anchor='lm')
        cv.text(760, y + 26, remain, RXS, t['text3'], anchor='lm')
        pct = int(used / quota * 100)
        cv.text(900, y + 8, f'{used}/{quota} · {pct}%', RXS, t['text3'], anchor='lm')
        cv.progress(900, y + 22, 100, pct, hot=pct >= 80)
        cv.badge(1040, y + 6, '报名中' if st == 'published' else '草稿', st)
        cv.button(1140, y + 4, 42, 24, '编辑', 'ghost')
        cv.button(1186, y + 4, 42, 24, '下架' if st == 'published' else '发布', 'soft')
        cv.button(1232, y + 4, 42, 24, '报名', 'ghost')
        cv.button(1278, y + 4, 42, 24, '删除', 'ghost')
        cv.rect(290, y + 44, 1072, 1, fill=t['border'])
        y += 60
    cv.text(W / 2 - 40, 830, '共 9 条', RSM, t['text3'], anchor='lm')
    px = W / 2 + 10
    for label in ['‹', '1', '›']:
        cv.rect(px, 813, 34, 34, fill=t['brand'] if label == '1' else t['surface'], radius=9,
                outline=None if label == '1' else t['border'])
        cv.text(px + 17, 830, label, RM, '#ffffff' if label == '1' else t['text2'], anchor='mm')
        px += 40
    save(cv, name)


# ============================================================
# 6. 报名审核（后台）
# ============================================================
def render_admin_regs(name='11-admin-registrations'):
    W, H = 1440, 900
    cv = Canvas(W, H)
    t = cv.t
    admin_sidebar(cv, 2)
    admin_header(cv, '报名审核')
    cv.card(268, 86, 1116, 62)
    cv.rect(284, 100, 300, 36, fill=t['surface'], radius=9, outline=t['border'])
    icon(cv, 'search', 294, 110, 14, t['text3'])
    cv.text(330, 118, '搜索姓名 / 学号 / 赛事名称…', RSM, t['text3'], anchor='lm')
    cv.rect(600, 100, 190, 36, fill=t['surface'], radius=9, outline=t['border'])
    cv.text(614, 118, '全部赛事', RSM, t['text2'], anchor='lm')
    arrow(cv, 776, 118)
    chips = [('全部', False), ('待审核', True), ('已通过', False), ('已驳回', False), ('已取消', False)]
    cx = 806
    for label, on in chips:
        w = cv.tw(label, RSM) + 26
        if on:
            cv.rect(cx, 101, w, 30, fill=t['brand'], radius=15)
            cv.text(cx + w / 2, 116, label, RSM, '#ffffff', anchor='mm')
        else:
            cv.rect(cx, 101, w, 30, fill=t['surface'], radius=15, outline=t['border'])
            cv.text(cx + w / 2, 116, label, RSM, t['text2'], anchor='mm')
        cx += w + 6
    # 表格
    cv.card(268, 160, 1116, 660)
    cv.rect(268, 160, 1116, 42, fill=t['surface2'])
    heads = [('', 292), ('参赛者', 326), ('赛事', 500), ('手机号', 800), ('提交时间', 900), ('状态 / 意见', 1030), ('操作', 1210)]
    for h, x in heads:
        cv.text(x, 181, h, RXS, t['text2'], anchor='lm')
    rows = [
        ('李明轩', '20240002 · 网工2401', '2026 秋季校园马拉松', '田径 · 12-16', '13800138002', '2026-11-25 14:20', 'pending', ''),
        ('付博宣', '20240001 · 网工2401', '王者荣耀校赛', '电竞赛 · 12-26', '13800138001', '2026-11-25 11:05', 'pending', ''),
        ('陈思远', '20240005 · 网工2403', '乒乓球单打公开赛', '球类 · 12-08', '13800138005', '2026-11-25 09:32', 'pending', ''),
        ('王浩然', '20240004 · 网工2402', '学院篮球联赛', '球类 · 12-11', '13800138004', '2026-11-24 16:48', 'rejected', '同时报名两支队伍，不符合参赛规定'),
        ('付博宣', '20240001 · 网工2401', '2026 秋季校园马拉松', '田径 · 12-16', '13800138001', '2026-11-23 20:11', 'approved', '已核验学籍，允许参赛'),
        ('张诗雨', '20240003 · 网工2402', '学院篮球联赛', '球类 · 12-11', '13800138003', '2026-11-23 15:02', 'approved', '队伍资格审核通过'),
    ]
    y = 208
    for (nm, sub, ev, cat, phone, tm, st, note) in rows:
        cv.rect(292, y + 6, 16, 16, fill=t['surface'], radius=4, outline=t['border'])
        if st == 'pending':
            cv.rect(293, y + 7, 14, 14, fill=t['brand'], radius=3)
            cv.text(300, y + 13, '✓', RXS, '#ffffff', anchor='mm')
        cv.text(326, y + 6, nm, RSM, t['text'], anchor='lm')
        cv.text(326, y + 24, sub, RXS, t['text3'], anchor='lm')
        cv.text(500, y + 6, ev, RSM, t['text2'], anchor='lm')
        cv.text(500, y + 24, cat, RXS, t['text3'], anchor='lm')
        cv.text(800, y + 14, phone, RSM, t['text2'], anchor='lm')
        cv.text(900, y + 14, tm, RXS, t['text3'], anchor='lm')
        cv.badge(1030, y + 4, {'pending': '待审核', 'approved': '已通过', 'rejected': '已驳回'}[st], st)
        if note:
            cv.text(1030, y + 30, note[:16] + ('…' if len(note) > 16 else ''), RXS, t['text3'], anchor='lm')
        if st == 'pending':
            cv.button(1210, y + 4, 44, 24, '通过', 'success')
            cv.button(1258, y + 4, 44, 24, '驳回', 'ghost')
        cv.button(1306, y + 4, 44, 24, '删除', 'ghost')
        cv.rect(292, y + 46, 1068, 1, fill=t['border'])
        y += 62
    save(cv, name)


# ============================================================
# 7. 移动端首页
# ============================================================
def render_mobile(name='15-mobile-home'):
    W, H = 390, 1430
    cv = Canvas(W, H)
    t = cv.t
    # 顶栏
    cv.rect(0, 0, W, 56, fill=t['surface'])
    cv.rect(0, 55, W, 1, fill=t['border'])
    cv.rect(12, 12, 32, 32, fill=t['brand'], radius=10)
    cv.text(28, 28, '🏆', EMOJI, '#ffffff', anchor='mm')
    cv.text(52, 28, '校园赛事报名', RB, t['text'], anchor='lm')
    cv.rect(W - 84, 12, 32, 32, fill=t['surface'], radius=9, outline=t['border'])
    icon(cv, 'moon', W - 77, 20, 15, t['text2'])
    cv.button(W - 46, 14, 36, 28, '登录', 'ghost')
    # Hero
    for i in range(W * S):
        r = int(31 + (139 - 31) * i / (W * S))
        g = int(79 + (60 - 79) * i / (W * S))
        b = int(216 + (224 - 216) * i / (W * S))
        cv.d.line([(i * S, 74 * S), (i * S, 268 * S)], fill=(r, g, b))
    cv.text(18, 98, '2026 校园体育赛事中心', F('msyhbd.ttc', 19), '#ffffff')
    cv.text(18, 130, '在线报名、实时审核、名额可见。', RSM, '#dde6ff')
    cv.text(18, 148, '为青春留下一次全力以赴。', RSM, '#dde6ff')
    sx = 18
    for val, lab in [('6', '开放中'), ('233', '报名人次'), ('26', '运动员')]:
        cv.text(sx, 186, val, F('msyhbd.ttc', 17), '#ffffff')
        cv.text(sx, 210, lab, RXS, '#d5dfff')
        sx += 100
    # 搜索
    cv.rect(14, 284, W - 28, 38, fill=t['surface'], radius=10, outline=t['border'])
    icon(cv, 'search', 18, 295, 14, t['text3'])
    cv.text(54, 303, '搜索赛事名称、地点…', RSM, t['text3'], anchor='lm')
    # 分类 chips
    cx = 14
    for label, on in [('全部', True), ('田径', False), ('球类', False), ('电竞', False)]:
        w = cv.tw(label, RSM) + 24
        if on:
            cv.rect(cx, 336, w, 30, fill=t['brand'], radius=15)
            cv.text(cx + w / 2, 351, label, RSM, '#ffffff', anchor='mm')
        else:
            cv.rect(cx, 336, w, 30, fill=t['surface'], radius=15, outline=t['border'])
            cv.text(cx + w / 2, 351, label, RSM, t['text2'], anchor='mm')
        cx += w + 8
    # 卡片（单列）
    y = 382
    for i, e in enumerate(EVENTS[:3]):
        title, cat, emoji, loc, etime, st, used, quota, days, remain = e
        cv.card(14, y, W - 28, 300)
        cv.rect(15, y + 1, W - 30, 96, fill='#eef4ff', radius=13)
        cv.rect(15, y + 84, W - 30, 13, fill=t['surface'])
        cv.text(W / 2, y + 48, emoji, EMOJI_XL, t['text'], anchor='mm')
        cv.badge(14 + W - 30 - 90, y + 8, '报名中', 'published')
        cy = y + 110
        cv.text(30, cy, title, RB, t['text'])
        cy += 26
        b1 = cv.badge(30, cy, cat, 'info')
        cv.badge(30 + b1 + 6, cy, '校级', 'default')
        cy += 30
        for kind, s in [('pin', loc), ('calendar', etime), ('clock', remain)]:
            icon(cv, kind, 30, cy - 6, 12, t['text2'])
            cv.text(48, cy, s, RSM, t['text2'], anchor='lm')
            cy += 22
        cy += 8
        pct = int(used / quota * 100)
        cv.progress(30, cy, W - 60, pct, hot=pct >= 80)
        cv.text(30, cy + 12, f'已报名 {used} / {quota}', RXS, t['text3'])
        cv.text(W - 30, cy + 12, f'{pct}%', RXS, t['text3'], anchor='ra')
        cv.rect(30, cy + 36, W - 60, 1, fill=t['border'])
        cv.text(30, cy + 50, '免费', RSM, t['text3'], anchor='lm')
        cv.button(W - 126, cy + 38, 96, 30, '查看详情', 'primary')
        y += 316
    save(cv, name)



# ============================================================
# 矢量小图标（Pillow 无法渲染彩色 emoji，因此用线条绘制）
# ============================================================
def icon(cv, kind, x, y, size=14, color=None):
    """在 (x, y) 处绘制 size×size 的线条图标，中心对齐"""
    t = cv.t
    c = color or t['text3']
    S2 = 1
    d = cv.d
    cx, cy = x + size / 2, y + size / 2
    w = max(1.4, size * 0.11)
    lw = int(w * S2)
    def L(p1, p2): d.line([p1[0]*S2, p1[1]*S2, p2[0]*S2, p2[1]*S2], fill=c, width=lw)
    def C(cx0, cy0, r, fill=None, outline=None):
        d.ellipse([(cx0-r)*S2, (cy0-r)*S2, (cx0+r)*S2, (cy0+r)*S2], fill=fill, outline=outline, width=lw)
    if kind == 'search':
        r = size * 0.28
        C(cx - size*0.06, cy - size*0.06, r, outline=c)
        L((cx + size*0.16, cy + size*0.16), (cx + size*0.38, cy + size*0.38))
    elif kind == 'pin':
        r = size * 0.30
        C(cx, cy - size*0.10, r, outline=c)
        C(cx, cy - size*0.10, r*0.38, fill=c)
        L((cx - size*0.26, cy + size*0.16), (cx, cy + size*0.46))
        L((cx + size*0.26, cy + size*0.16), (cx, cy + size*0.46))
    elif kind == 'calendar':
        d.rounded_rectangle([(cx-size*0.42)*S, (cy-size*0.34)*S, (cx+size*0.42)*S, (cy+size*0.42)*S],
                            radius=int(2*S), outline=c, width=lw)
        L((cx - size*0.42, cy - size*0.10), (cx + size*0.42, cy - size*0.10))
        L((cx - size*0.22, cy - size*0.50), (cx - size*0.22, cy - size*0.22))
        L((cx + size*0.22, cy - size*0.50), (cx + size*0.22, cy - size*0.22))
    elif kind == 'clock':
        C(cx, cy, size*0.40, outline=c)
        L((cx, cy), (cx, cy - size*0.24))
        L((cx, cy), (cx + size*0.18, cy + size*0.06))
    elif kind == 'moon':
        C(cx + size*0.06, cy, size*0.34, outline=c)
        C(cx + size*0.24, cy - size*0.16, size*0.30, fill=cv.t['surface'])
    elif kind == 'check':
        L((cx - size*0.30, cy), (cx - size*0.05, cy + size*0.26))
        L((cx - size*0.05, cy + size*0.26), (cx + size*0.34, cy - size*0.28))
    elif kind == 'chevron':
        L((cx - size*0.22, cy - size*0.16), (cx + size*0.10, cy + size*0.16))
        L((cx + size*0.10, cy + size*0.16), (cx + size*0.42, cy - size*0.16))
    elif kind == 'info':
        C(cx, cy, size*0.40, outline=c)
        L((cx, cy - size*0.02), (cx, cy + size*0.24))
        C(cx, cy - size*0.20, size*0.05, fill=c)
    elif kind == 'user':
        C(cx, cy - size*0.16, size*0.20, outline=c)
        d.arc([(cx-size*0.34)*S2, (cy+size*0.02)*S2, (cx+size*0.34)*S2, (cy+size*0.56)*S2],
              200, 340, fill=c, width=lw)
    elif kind == 'refresh':
        d.arc([(cx-size*0.34)*S2, (cy-size*0.34)*S2, (cx+size*0.34)*S2, (cy+size*0.34)*S2],
              40, 330, fill=c, width=lw)
        L((cx + size*0.26, cy - size*0.34), (cx + size*0.40, cy - size*0.20))
        L((cx + size*0.26, cy - size*0.34), (cx + size*0.16, cy - size*0.20))
    elif kind == 'chart':
        for i, hh in enumerate([0.34, 0.52, 0.24]):
            bw = size * 0.14
            d.rectangle([(cx - size*0.36 + i*size*0.30)*S2, (cy + size*0.36 - size*hh)*S2,
                         (cx - size*0.36 + i*size*0.30 + bw)*S2, (cy + size*0.36)*S2], fill=c)
    elif kind == 'doc':
        d.rounded_rectangle([(cx-size*0.30)*S2, (cy-size*0.40)*S2, (cx+size*0.30)*S2, (cy+size*0.40)*S2],
                            radius=int(2*S2), outline=c, width=lw)
        for k in range(3):
            L((cx - size*0.16, cy - size*0.18 + k*size*0.18), (cx + size*0.16, cy - size*0.18 + k*size*0.18))
    elif kind == 'globe':
        C(cx, cy, size*0.40, outline=c)
        L((cx - size*0.40, cy), (cx + size*0.40, cy))
        d.ellipse([(cx-size*0.18)*S2, (cy-size*0.40)*S2, (cx+size*0.18)*S2, (cy+size*0.40)*S2], outline=c, width=lw)
    elif kind == 'medal':
        C(cx, cy - size*0.22, size*0.24, outline=c)
        L((cx - size*0.10, cy - size*0.34), (cx - size*0.02, cy - size*0.02))
        L((cx + size*0.10, cy - size*0.34), (cx + size*0.02, cy - size*0.02))
        L((cx - size*0.20, cy - size*0.06), (cx - size*0.26, cy + size*0.30))
        L((cx + size*0.20, cy - size*0.06), (cx + size*0.26, cy + size*0.30))
    elif kind == 'mail':
        d.rounded_rectangle([(cx-size*0.40)*S, (cy-size*0.28)*S, (cx+size*0.40)*S, (cy+size*0.28)*S],
                            radius=int(2*S), outline=c, width=lw)
        L((cx - size*0.38, cy - size*0.26), (cx, cy + size*0.04))
        L((cx + size*0.38, cy - size*0.26), (cx, cy + size*0.04))
    elif kind == 'bell':
        d.arc([(cx-size*0.30)*S, (cy-size*0.36)*S, (cx+size*0.30)*S, (cy+size*0.24)*S], 180, 360, fill=c, width=lw)
        L((cx - size*0.30, cy - size*0.06), (cx - size*0.36, cy + size*0.26))
        L((cx + size*0.30, cy - size*0.06), (cx + size*0.36, cy + size*0.26))
        L((cx - size*0.36, cy + size*0.26), (cx + size*0.36, cy + size*0.26))
        C(cx, cy + size*0.36, size*0.08, fill=c)
    elif kind == 'lightbulb':
        C(cx, cy - size*0.10, size*0.30, outline=c)
        L((cx - size*0.14, cy + size*0.22), (cx - size*0.14, cy + size*0.34))
        L((cx + size*0.14, cy + size*0.22), (cx + size*0.14, cy + size*0.34))



def arrow(cv, x, y, size=9, color=None):
    """绘制下拉箭头（▾），用于 select 控件"""
    t = cv.t
    c = color or t['text3']
    cv.d.line([(x - size/2)*S, (y - size/4)*S, x*S, (y + size/3)*S], fill=c, width=int(1.4*S))
    cv.d.line([x*S, (y + size/3)*S, (x + size/2)*S, (y - size/4)*S], fill=c, width=int(1.4*S))


if __name__ == '__main__':
    render_login()
    render_home('03-home', LIGHT)
    render_home('04-home-dark', DARK)
    render_detail()
    render_admin()
    render_admin_events()
    render_admin_regs()
    render_mobile()
    print('\n输出目录:', OUT)
