# -*- coding: utf-8 -*-
"""
render_figures.py —— 项目报告插图（全部用代码绘制，不使用 Word 图形）
图 1  系统总体架构图
图 2  系统用例图
图 3  实体关系图（ER）
图 4  报名业务时序图
图 5  报名状态机图
图 6  项目进度甘特图
"""
import os
import math
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'figures')
os.makedirs(OUT, exist_ok=True)
S = 2

def F(size, bold=False):
    return ImageFont.truetype(r'C:\Windows\Fonts\msyhbd.ttc' if bold else r'C:\Windows\Fonts\msyh.ttc', size * S)

def FM(size):  # 等宽（Times New Roman）用于 SQL/代码
    return ImageFont.truetype(r'C:\Windows\Fonts\times.ttf', size * S)

INK = '#1b2333'
INK2 = '#5a6479'
LINE = '#3d4759'
BRAND = '#1f6feb'
BRAND_L = '#e8f1ff'
ACCENT = '#7c5cf6'
OK = '#16a34a'
WARN = '#d97706'
GRAY = '#eef1f7'


class C:
    def __init__(self, w, h, bg='#ffffff'):
        self.w, self.h = w, h
        self.img = Image.new('RGB', (w * S, h * S), bg)
        self.d = ImageDraw.Draw(self.img)

    def box(self, x, y, w, h, fill=None, outline=None, r=8, width=1.6):
        self.d.rounded_rectangle([x * S, y * S, (x + w) * S, (y + h) * S], radius=int(r * S),
                                 fill=fill, outline=outline, width=int(width * S))

    def rect(self, x, y, w, h, fill=None, outline=None, width=1.6):
        self.d.rectangle([x * S, y * S, (x + w) * S, (y + h) * S], fill=fill, outline=outline,
                         width=int(width * S))

    def text(self, x, y, s, font=None, fill=INK, anchor='la'):
        self.d.text((x * S, y * S), s, font=font or F(13), fill=fill, anchor=anchor)

    def tw(self, s, font=None):
        return self.d.textlength(s, font=font or F(13)) / S

    def line(self, pts, fill=LINE, width=1.6, arrow=False, dash=False):
        p = [(a * S, b * S) for a, b in pts]
        if dash:
            for i in range(len(p) - 1):
                x1, y1 = p[i]; x2, y2 = p[i + 1]
                dist = math.hypot(x2 - x1, y2 - y1)
                n = max(1, int(dist / (7 * S)))
                for k in range(n):
                    if k % 2 == 0:
                        t1, t2 = k / n, (k + 0.6) / n
                        self.d.line([x1 + (x2 - x1) * t1, y1 + (y2 - y1) * t1,
                                     x1 + (x2 - x1) * t2, y1 + (y2 - y1) * t2], fill=fill, width=int(width * S))
        else:
            self.d.line(p, fill=fill, width=int(width * S), joint='curve')
        if arrow:
            (x1, y1), (x2, y2) = pts[-2], pts[-1]
            ang = math.atan2(y2 - y1, x2 - x1)
            L = 9
            a1 = ang + math.radians(152)
            a2 = ang - math.radians(152)
            self.d.polygon([(x2 * S, y2 * S),
                            ((x2 + L * math.cos(a1)) * S, (y2 + L * math.sin(a1)) * S),
                            ((x2 + L * math.cos(a2)) * S, (y2 + L * math.sin(a2)) * S)], fill=fill)

    def save(self, name):
        self.img.save(os.path.join(OUT, name + '.png'), 'PNG')
        print('✓', name)


# ============================================================
# 图 1 系统总体架构图
# ============================================================
def fig1():
    cv = C(1000, 720)
    cv.text(500, 24, '图 1  校园赛事报名管理系统总体架构（三层 MVC + 全栈 Serverless）', F(17, True), INK, 'ma')

    layers = [
        # (y, 高, 标题, 底色, 描边色, 内容)
        (70, 130, '视图层 View\n表现层', '#f4f8ff', BRAND,
         [('赛事列表', '首页 / index.html'), ('赛事详情', 'event.html'), ('我的报名', 'my.html'),
          ('个人中心', 'profile.html'), ('登录注册', 'login / register'), ('管理后台', 'admin × 4')]),
        (232, 140, '控制层 Controller\n接口层', '#f6f3ff', ACCENT,
         [('/api/auth', '登录注册鉴权'), ('/api/events', '赛事增删改查'), ('/api/registrations', '报名与审核'),
          ('/api/users', '用户管理'), ('/api/stats', '统计看板'), ('/api/setup', '初始化')]),
        (404, 132, '模型层 Model\n业务与数据', '#f1fbf5', OK,
         [('models.js', '6 个 DAO 对象'), ('auth.js', 'bcrypt + JWT'), ('validate.js', '参数校验'),
          ('http.js', '统一响应'), ('schema.sql', '建表脚本'), ('seed.js', '初始数据')]),
        (568, 108, '数据层 / 运行环境', '#fff8ee', WARN,
         [('Neon PostgreSQL', '6 张业务表'), ('Serverless Functions', 'Vercel 运行时'),
          ('环境变量', 'DATABASE_URL 隔离连接串'), ('安全传输', 'HTTPS / Cookie')]),
    ]
    for (y, h, title, bg, bd, items) in layers:
        cv.box(30, y, 940, h, fill=bg, outline=bd, r=10)
        cv.text(52, y + h / 2, title, F(14, True), bd, 'lm')
        x = 200
        per = (940 - 190) / 6
        for name, sub in items:
            cv.box(x + 6, y + 20, per - 18, h - 40, fill='#ffffff', outline=bd, r=8, width=1)
            sz = 12 if cv.tw(name, F(12, True)) < per - 30 else 10.5
            cv.text(x + per / 2 - 3, y + h / 2 - 12, name, F(sz, True), INK, 'mm')
            cv.text(x + per / 2 - 3, y + h / 2 + 12, sub, F(10.5), INK2, 'mm')
            x += per
        # 层间箭头
        if y < 560:
            for ax in (330, 500, 670):
                cv.line([(ax, y + h + 2), (ax, y + h + 28)], fill=bd, width=1.6, arrow=True)

    # 右侧说明
    notes = [
        ('请求流向', '浏览器 → Vercel CDN / Functions → Neon', BRAND),
        ('鉴权位置', '每个接口入口调用 requireUser() 二次校验', ACCENT),
        ('数据访问', '统一 query(text, params) 参数化查询', OK),
    ]
    y = 690
    # 底部图例
    cv.box(30, 684, 940, 30, fill=GRAY, r=6)
    cv.text(48, 699, '说明：控制层不直接拼接 SQL，模型层不感知 HTTP；视图层通过 fetch 调用控制层接口，前后端完全解耦。',
            F(11), INK2, 'lm')
    cv.save('fig1-architecture')


# ============================================================
# 图 2 用例图
# ============================================================
def usecase(cv, cx, cy, label, sub=None):
    r = 46
    cv.d.ellipse([(cx - r) * S, (cy - 26) * S, (cx + r) * S, (cy + 26) * S], fill='#f7faff',
                 outline=BRAND, width=int(1.5 * S))
    cv.text(cx, cy - (6 if sub else 0), label, F(12, True), INK, 'mm')
    if sub:
        cv.text(cx, cy + 12, sub, F(9.5), INK2, 'mm')


def actor(cv, x, y, name):
    cv.d.ellipse([(x - 10) * S, y * S, (x + 10) * S, (y + 20) * S], outline=INK, width=int(1.6 * S))
    cv.line([(x, y + 20), (x, y + 46)], fill=INK, width=1.6)
    cv.line([(x - 16, y + 28), (x + 16, y + 28)], fill=INK, width=1.6)
    cv.line([(x, y + 46), (x - 14, y + 68)], fill=INK, width=1.6)
    cv.line([(x, y + 46), (x + 14, y + 68)], fill=INK, width=1.6)
    cv.text(x, y + 84, name, F(12.5, True), INK, 'ma')


def fig2():
    cv = C(1000, 640)
    cv.text(500, 20, '图 2  系统用例图', F(17, True), INK, 'ma')
    cv.box(330, 58, 380, 540, fill='#fcfdff', outline=INK2, r=10, width=1.2)
    cv.text(520, 78, '校园赛事报名管理系统', F(12.5, True), INK2, 'ma')

    left = [('注册账号', '学号唯一校验'), ('登录 / 登出', '会话与鉴权'),
            ('浏览赛事', '搜索 / 分类 / 分页'), ('提交报名', '名额与截止校验'),
            ('撤销报名', '仅限本人'), ('维护个人资料', '改资料 / 改密码')]
    right = [('管理赛事', '增删改查'), ('发布 / 下架', '状态流转'),
             ('审核报名', '通过 / 驳回'), ('批量审核', '多选处理'),
             ('管理用户', '禁用 / 重置密码'), ('查看数据看板', '统计与日志')]
    y = 130
    for label, sub in left:
        usecase(cv, 420, y, label, sub)
        cv.line([(96, 168), (374, y)], fill=INK2, width=1.1)
        y += 76
    y = 130
    for label, sub in right:
        usecase(cv, 620, y, label, sub)
        cv.line([(904, 168), (666, y)], fill=INK2, width=1.1)
        y += 76

    actor(cv, 62, 90, '参赛学生')
    actor(cv, 940, 90, '赛事管理员')
    cv.text(500, 616, '说明：游客可浏览赛事；学生仅能管理本人的报名；管理员负责赛事与报名的全流程管理。',
            F(11), INK2, 'ma')
    cv.save('fig2-usecase')


# ============================================================
# 图 3 ER 图
# ============================================================
def entity(cv, x, y, w, title, fields, color=BRAND, pk=('id',)):
    h = 30 + len(fields) * 22
    cv.box(x, y, w, h, fill='#ffffff', outline=color, r=8, width=1.8)
    cv.rect(x, y, w, 30, fill=color)
    cv.box(x, y, w, 30, fill=color, r=8)
    cv.rect(x, y + 22, w, 8, fill=color)
    cv.text(x + w / 2, y + 15, title, F(12.5, True), '#ffffff', 'mm')
    for i, f in enumerate(fields):
        fy = y + 36 + i * 22
        is_pk = f.split(' ')[0] in pk
        cv.text(x + 10, fy, f, F(11, is_pk), INK if not is_pk else BRAND, 'la')
        if is_pk:
            cv.line([(x + 10, y + 48 + i * 22), (x + 10 + cv.tw(f, F(11)), y + 48 + i * 22)],
                    fill=BRAND, width=0.9)
    return (x, y, w, h)


def fig3():
    W, H = 1180, 1000
    cv = C(W, H)
    cv.text(W / 2, 18, '图 3  系统实体关系图（ER 图）', F(17, True), INK, 'ma')
    E = entity

    # ---- 位置常量 ----
    LX, MW, RX = 30, 210, 940
    MX_CH = 380        # users → audit_logs 通道
    XL, XM, XR = LX + MW + 22, MX_CH, RX - 60   # 关系线通道 X 坐标

    users = E(cv, LX, 70, MW, 'users  用户表', [
        'id  SERIAL  PK', 'username  varchar(50)', 'password_hash  varchar',
        'role  admin/student', 'real_name  varchar(50)', 'student_no  varchar(20)',
        'class_name  varchar(50)', 'phone  varchar(20)', 'status  smallint',
        'created_at  timestamptz'])
    cats = E(cv, 470, 70, MW, 'categories  分类表', [
        'id  SERIAL  PK', 'name  varchar(30)', 'icon  varchar(10)',
        'sort  int', 'enabled  smallint'])
    logs = E(cv, RX, 70, MW, 'audit_logs  审计日志表', [
        'id  SERIAL  PK', 'user_id  FK', 'username  varchar(50)',
        'action  varchar(40)', 'target  varchar(80)', 'detail  text',
        'ip  varchar(60)', 'created_at  timestamptz'])
    news = E(cv, LX, 470, MW, 'announcements  公告表', [
        'id  SERIAL  PK', 'title  varchar(120)', 'content  text',
        'pinned  smallint', 'created_at  timestamptz'])

    # 中列：events 与 registrations 上下排列，靠右一点避开通道
    MX = 470
    events = E(cv, MX, 232, MW, 'events  赛事表', [
        'id  SERIAL  PK', 'title  varchar(100)', 'category_id  FK',
        'location  varchar(100)', 'event_time  timestamptz', 'sign_start  timestamptz',
        'sign_end  timestamptz', 'quota  int', 'per_user_limit  int',
        'fee  numeric(8,2)', 'level  varchar(20)', 'status  draft/published',
        'created_by  FK'], ACCENT)
    regs = E(cv, MX, 620, MW, 'registrations  报名表', [
        'id  SERIAL  PK', 'event_id  FK', 'user_id  FK', 'real_name  varchar(50)',
        'student_no  varchar(20)', 'phone  varchar(20)', 'status  pending…',
        'review_note  text', 'reviewed_by  FK', 'created_at  timestamptz'], OK)

    def lab(x, y, txt, color=BRAND, bold=True, f=10.5):
        cv.text(x, y, txt, F(f, bold), color, 'mm')

    # ① categories(1) —— events(n)
    cx = MX + MW / 2
    cv.line([(cx, cats[1] + cats[3]), (cx, events[1])], fill=INK2, width=1.5)
    lab(cx + 11, cats[1] + cats[3] + 7, '1')
    lab(cx + 11, events[1] - 7, 'n')
    cv.text(cx + 20, cats[1] + cats[3] + 7, '归类', F(9.8, True), INK2, 'lm')

    # ② events(1) —— registrations(n)
    cv.line([(cx, events[1] + events[3]), (cx, regs[1])], fill=INK2, width=1.5)
    lab(cx + 11, events[1] + events[3] + 7, '1')
    lab(cx + 11, regs[1] - 7, 'n')
    cv.text(cx + 20, events[1] + events[3] + 7, '包含', F(9.8, True), INK2, 'lm')

    # ③ users(1) —— registrations(n)：走 XL 通道直达报名表左侧
    ux = LX + MW
    y1 = users[1] + users[3] - 26
    cv.line([(ux, y1), (XL, y1), (XL, regs[1] + 60), (regs[0], regs[1] + 60)], fill=INK2, width=1.5)
    lab(ux + 9, y1 - 9, '1')
    lab(XL + 9, regs[1] + 50, 'n')
    cv.text(ux + 9, y1 + 12, '提交报名', F(9.8, True), INK2, 'lm')

    # ④ users(1) —— audit_logs(n)：走 XM 通道上行到日志表左侧
    cv.line([(ux, users[1] + users[3] / 2), (XM, users[1] + users[3] / 2), (XM, logs[1] + 40),
             (logs[0], logs[1] + 40)], fill=INK2, width=1.5)
    lab(ux + 9, users[1] + users[3] / 2 - 10, '1')
    lab(XM + 9, logs[1] + 30, 'n')
    cv.text(XM + 9, users[1] + users[3] / 2 + 12, '产生日志', F(9.8, True), INK2, 'lm')

    # ⑤ users.created_by → events（虚线）
    y2 = users[1] + users[3] - 60
    cv.line([(ux, y2), (XM, y2), (XM, events[1] + 90), (events[0], events[1] + 90)],
            fill=INK2, width=1.3, dash=True)
    cv.text(XM + 9, events[1] + 78, '创建', F(9.8, True), INK2, 'lm')

    # 约束说明
    by = 900
    cv.box(30, by, 1120, 82, fill='#fffaf2', outline=WARN, r=8, width=1.2)
    cv.text(48, by + 10, '关键约束与设计说明', F(11.5, True), WARN)
    notes = ['① registrations 对 (event_id, user_id) 建立唯一约束，从数据库层面杜绝同一用户重复报名；',
             '② status 字段均使用 CHECK 约束（pending/approved/rejected/cancelled 与 draft/published/closed）；',
             '③ registrations 随 events、users 级联删除（ON DELETE CASCADE），所有表含 created_at / updated_at。']
    for i, n in enumerate(notes):
        cv.text(48, by + 34 + i * 15, n, F(9.8), INK2)
    cv.save('fig3-er')


# ============================================================
# 图 4 报名业务时序图
# ============================================================
def fig4():
    cv = C(1000, 700)
    cv.text(500, 18, '图 4  参赛者提交报名业务时序图', F(17, True), INK, 'ma')
    lanes = [('参赛者\n(浏览器)', 90, '#e8f1ff'), ('控制层\napi/registrations', 300, '#f1ecff'),
             ('模型层\nRegistrationModel', 520, '#e9f8ef'), ('数据库\nNeon PostgreSQL', 730, '#fff4e6'),
             ('审计日志\naudit_logs', 900, '#f5f5f7')]
    for name, x, color in lanes:
        cv.box(x - 76, 56, 152, 50, fill=color, outline=INK2, r=7, width=1.1)
        cv.text(x, 81, name, F(11.5, True), INK, 'mm')
        cv.line([(x, 106), (x, 660)], fill=INK2, width=1.2, dash=True)

    steps = [
        (90, 300, 132, 'POST /api/registrations', 'body: { eventId, realName… }', '→'),
        (300, 520, 166, 'findById(eventId)', '', '→'),
        (520, 730, 200, 'SELECT * FROM events WHERE id=$1', '', '→'),
        (730, 520, 234, '返回赛事（含 quota / sign_end）', '', '←'),
        (520, 300, 268, '← 校验：状态 / 截止时间 / 名额', '', '←'),
        (300, 520, 302, '查询该用户是否已报名', '', '→'),
        (520, 730, 336, 'SELECT … WHERE event_id=$1 AND user_id=$2', '', '→'),
        (730, 520, 370, '无记录 → 可报名', '', '←'),
        (520, 730, 404, 'INSERT … ON CONFLICT DO NOTHING', '', '→'),
        (730, 520, 438, 'RETURNING id = 28', '', '←'),
        (520, 300, 472, '返回新报名 id', '', '←'),
        (300, 900, 506, 'LogModel.add(REGISTER)', '', '→'),
        (300, 90, 540, '200 { success, data: { id } }', '', '←'),
    ]
    for x1, x2, y, label, sub, arrow in steps:
        cv.line([(x1, y), (x2, y)], fill=BRAND if arrow == '→' else OK, width=1.6, arrow=True)
        mid = (x1 + x2) / 2
        # 标签加白底，避免压住箭头线条
        wl = cv.tw(label, F(10.2, True)) + 14
        cv.rect(mid - wl / 2, y - 17, wl, 17, fill='#ffffff')
        cv.text(mid, y - 8, label, F(10.2, True), INK2, 'ma')
        if sub:
            ws = cv.tw(sub, F(9.3)) + 12
            cv.rect(mid - ws / 2, y + 3, ws, 14, fill='#ffffff')
            cv.text(mid, y + 4, sub, F(9.3), '#8b95a8', 'ma')

    # 异常分支
    cv.box(300, 578, 420, 60, fill='#fff1f0', outline='#dc2626', r=7, width=1.2)
    cv.text(320, 590, '异常分支：名额已满 / 报名已截止 / 重复报名', F(11, True), '#dc2626')
    cv.text(320, 610, '→ 抛出 ApiError(400)，统一由 withHandler 转成 JSON 错误响应给前端', F(10.2), INK2)
    cv.text(500, 660, '说明：报名是否成功最终由数据库唯一约束与本事务内检查共同保证，避免高并发下名额超卖。',
            F(10.5), INK2, 'ma')
    cv.save('fig4-sequence')


# ============================================================
# 图 5 报名状态机
# ============================================================
def state(cv, cx, cy, label, color, r=54):
    cv.d.ellipse([(cx - r) * S, (cy - 30) * S, (cx + r) * S, (cy + 30) * S], fill='#ffffff',
                 outline=color, width=int(1.8 * S))
    cv.text(cx, cy, label, F(12, True), color, 'mm')


def fig5():
    cv = C(1000, 560)
    cv.text(500, 18, '图 5  报名记录状态机', F(17, True), INK, 'ma')

    cv.d.ellipse([(50) * S, (146) * S, (62) * S, (158) * S], fill=INK)
    cv.line([(62, 152), (150, 152)], fill=INK, width=1.6, arrow=True)
    cv.text(106, 132, '提交报名', F(10, True), INK2, 'ma')

    PX, PY = 220, 152      # pending
    AX, AY = 500, 96       # approved
    RX_, RY = 500, 226     # rejected
    CX_, CY = 780, 152     # cancelled
    state(cv, PX, PY, '待审核\npending', WARN)
    state(cv, AX, AY, '已通过\napproved', OK)
    state(cv, RX_, RY, '已驳回\nrejected', '#dc2626')
    state(cv, CX_, CY, '已取消\ncancelled', INK2)

    # pending -> approved
    cv.line([(PX + 42, PY - 20), (AX - 42, AY + 20)], fill=OK, width=1.6, arrow=True)
    cv.text(360, 92, '管理员审核通过', F(10, True), OK, 'ma')
    # pending -> rejected
    cv.line([(PX + 42, PY + 20), (RX_ - 42, RY - 20)], fill='#dc2626', width=1.6, arrow=True)
    cv.text(360, 210, '管理员驳回（必填意见）', F(10, True), '#dc2626', 'ma')
    # approved -> cancelled
    cv.line([(AX + 44, AY + 6), (CX_ - 44, CY - 20)], fill=INK2, width=1.6, arrow=True)
    cv.text(640, 74, '学生撤销', F(10, True), INK2, 'ma')
    # pending -> cancelled：走顶部通道，避开 approved
    cv.line([(PX, PY - 30), (PX, 62), (CX_, 62), (CX_, CY - 30)], fill=INK2, width=1.6, arrow=True)
    cv.text(500, 50, '学生撤销 / 管理员作废', F(10, True), INK2, 'ma')
    # rejected -> pending：走底部左侧通道
    cv.line([(RX_ - 20, RY + 28), (RX_ - 20, 330), (PX, 330), (PX, PY + 30)],
            fill=BRAND, width=1.6, arrow=True)
    cv.text(360, 344, '重新提交（复用原记录，回到 pending 并清空意见）', F(10, True), BRAND, 'ma')

    # 终态说明
    cv.text(880, 140, '终态', F(10.5, True), INK2, 'lm')
    cv.text(880, 158, '不可再流转', F(9.8), '#8b95a8', 'lm')

    cv.box(50, 380, 900, 160, fill='#f8fafc', outline='#c7d0e0', r=8, width=1.1)
    cv.text(68, 394, '状态流转规则', F(12, True), INK)
    rules = [
        'pending → approved：审核时再次统计该赛事已通过人数，若已达 quota 则拒绝通过，防止名额超发；',
        'pending → rejected：必须填写审核意见（review_note），该意见会展示给报名学生；',
        'pending / approved → cancelled：报名截止前由学生主动撤销，截止后不可撤销；',
        'rejected / cancelled → pending：仅当赛事报名尚未截止时允许重新提交，且复用原记录避免产生重复行；',
        'approved 为报名成功的终态，管理员删除该记录会同时释放名额。',
    ]
    for i, r in enumerate(rules):
        cv.text(68, 420 + i * 22, '· ' + r, F(10.2), INK2)
    cv.save('fig5-state')


# ============================================================
# 图 6 甘特图
# ============================================================
def fig6():
    cv = C(1000, 520)
    cv.text(500, 20, '图 6  项目进度甘特图', F(17, True), INK, 'ma')
    tasks = [
        ('需求分析与主题确定', 0, 2, BRAND),
        ('数据库与接口设计', 1, 3, BRAND),
        ('前端页面开发', 3, 4, ACCENT),
        ('后端接口与联调', 4, 3, ACCENT),
        ('系统测试与缺陷修复', 6, 2, OK),
        ('Vercel 部署与验收', 7, 1, WARN),
        ('撰写项目报告', 7, 2, WARN),
    ]
    left, top, rowh = 240, 100, 52
    days = 9
    cv.text(90, 74, '任务 / 阶段', F(11.5, True), INK2, 'ma')
    for d in range(days):
        x = left + d * 78
        cv.text(x + 39, 74, f'D{d + 1}', F(11, True), INK2, 'ma')
        cv.line([(x, top - 6), (x, top + rowh * len(tasks) - 6)], fill='#e2e8f2', width=1)
    cv.line([(left + days * 78, top - 6), (left + days * 78, top + rowh * len(tasks) - 6)],
            fill='#e2e8f2', width=1)

    for i, (name, start, dur, color) in enumerate(tasks):
        y = top + i * rowh
        cv.text(40, y + 10, name, F(11.5), INK, 'lm')
        cv.rect(left, y, days * 78, rowh - 8, fill='#fbfcfe')
        x = left + start * 78
        cv.box(x + 4, y + 10, dur * 78 - 8, rowh - 28, fill=color, r=6)
        cv.text(x + 4 + (dur * 78 - 8) / 2, y + 10 + (rowh - 28) / 2, f'{dur} 天', F(10, True), '#ffffff', 'mm')
    # 里程碑
    cv.line([(left + 8 * 78, top - 10), (left + 8 * 78, top + rowh * len(tasks) - 4)], fill='#dc2626',
            width=1.4, dash=True)
    cv.text(left + 8 * 78, top - 20, '里程碑：上线', F(10, True), '#dc2626', 'ma')

    cv.box(40, 448, 920, 56, fill='#f8fafc', outline='#c7d0e0', r=8, width=1.1)
    cv.text(58, 460, '关键路径：需求分析 → 数据库设计 → 接口开发 → 联调测试 → 部署验收，共 9 个工作日；',
            F(10.5), INK2)
    cv.text(58, 480, '采用 AI 辅助编程后，页面与接口可并行产出，整体工期较传统方式压缩约 40%。',
            F(10.5), INK2)
    cv.save('fig6-gantt')


if __name__ == '__main__':
    fig1(); fig2(); fig3(); fig4(); fig5(); fig6()
    print('\n输出目录:', OUT)
