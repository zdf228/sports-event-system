# -*- coding: utf-8 -*-
"""
build_report.py —— 生成《互联网应用开发技术项目报告》
严格套用学院模板版式：
  · 正文  宋体 五号(10.5pt)  行间距 固定值 18 磅
  · 一级标题 Heading 1（14pt 加粗黑色）、二级标题 12pt 加粗
  · 图片居中、图题居中；表题居中、三线表
  · 封面 + 目录 + 正文
"""
import os
import sys
import copy
import datetime as dt

from docx import Document
from docx.shared import Pt, Cm, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)
FIG = os.path.join(BASE, 'figures')
SHOT = os.path.join(BASE, 'screenshots')
TPL = r'C:\Users\sczdf\.dsh\office-kit\outputs\session-e165d048aa4417398b95e4b4\fdda49c2-8ed7-46de-9bef-ff087f9c54f6\互联网应用开发技术 项目报告 (1).docx'
OUT = os.path.join(ROOT, '互联网应用开发技术项目报告-赛事报名管理系统.docx')

SONG = '宋体'
HEI = '黑体'
TIMES = 'Times New Roman'


# ============================================================
# 基础工具
# ============================================================

def border_table(table, sz=6, color='A6ADBA'):
    """手工为表格设置全框线（模板未内置 Table Grid 样式）"""
    tbl = table._tbl
    tblPr = tbl.tblPr
    borders = OxmlElement('w:tblBorders')
    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        el = OxmlElement(f'w:{edge}')
        el.set(qn('w:val'), 'single')
        el.set(qn('w:sz'), str(sz))
        el.set(qn('w:space'), '0')
        el.set(qn('w:color'), color)
        borders.append(el)
    tblPr.append(borders)


def set_col_widths(table, widths_cm):
    """固定列宽：必须同时写 tblGrid / tblW，否则 Word 会按内容自动均分"""
    tbl = table._tbl
    tblPr = tbl.tblPr
    # 表格总宽与布局方式
    for el in tblPr.findall(qn('w:tblW')):
        tblPr.remove(el)
    tblW = OxmlElement('w:tblW')
    tblW.set(qn('w:w'), str(int(sum(widths_cm) * 567)))
    tblW.set(qn('w:type'), 'dxa')
    tblPr.append(tblW)
    for el in tblPr.findall(qn('w:tblLayout')):
        tblPr.remove(el)
    layout = OxmlElement('w:tblLayout')
    layout.set(qn('w:type'), 'fixed')
    tblPr.append(layout)
    # 列宽定义
    grid = tbl.tblGrid
    if grid is not None:
        tbl.remove(grid)
    grid = OxmlElement('w:tblGrid')
    for w in widths_cm:
        gc = OxmlElement('w:gridCol')
        gc.set(qn('w:w'), str(int(w * 567)))
        grid.append(gc)
    tblPr.addnext(grid)
    # 单元格宽
    for row in table.rows:
        for i, w in enumerate(widths_cm):
            if i >= len(row.cells):
                continue
            cell = row.cells[i]
            tcPr = cell._tc.get_or_add_tcPr()
            for el in tcPr.findall(qn('w:tcW')):
                tcPr.remove(el)
            tcW = OxmlElement('w:tcW')
            tcW.set(qn('w:w'), str(int(w * 567)))
            tcW.set(qn('w:type'), 'dxa')
            tcPr.append(tcW)

def set_run_font(run, name=SONG, size=10.5, bold=False, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = color
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.append(rFonts)
    rFonts.set(qn('w:ascii'), TIMES if name == SONG else name)
    rFonts.set(qn('w:hAnsi'), TIMES if name == SONG else name)
    rFonts.set(qn('w:eastAsia'), name)


def fmt_para(p, align=None, first_indent=None, line=18, before=0, after=0, exact=True):
    pf = p.paragraph_format
    if align is not None:
        pf.alignment = align
    if first_indent is not None:
        pf.first_line_indent = Pt(first_indent)
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if line:
        pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY if exact else WD_LINE_SPACING.MULTIPLE
        pf.line_spacing = Pt(line)


class Report:
    def __init__(self):
        self.doc = Document(TPL)
        # 清空模板正文，只保留样式与页面设置
        body = self.doc.element.body
        for child in list(body):
            if child.tag.endswith('sectPr'):
                continue
            body.remove(child)
        self.fig_no = 0
        self.tab_no = 0
        self.toc_entries = []

    # ---------------- 段落 ----------------
    def p(self, text='', indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, bold=False,
          size=10.5, name=SONG, line=18, before=0, after=0):
        para = self.doc.add_paragraph()
        fmt_para(para, align=align, first_indent=(21 if indent else 0),
                 line=line, before=before, after=after)
        if text:
            run = para.add_run(text)
            set_run_font(run, name, size, bold)
        return para

    def body(self, text, **kw):
        """正文段落：首行缩进 2 字符"""
        return self.p(text, indent=True, **kw)

    def h1(self, text, toc=True):
        para = self.doc.add_paragraph()
        fmt_para(para, align=WD_ALIGN_PARAGRAPH.LEFT, line=None, before=12, after=6, exact=False)
        para.paragraph_format.line_spacing = 1.5
        run = para.add_run(text)
        set_run_font(run, HEI, 14, bold=False)
        # 设置大纲级别，便于 Word 生成目录
        pPr = para._p.get_or_add_pPr()
        outline = OxmlElement('w:outlineLvl')
        outline.set(qn('w:val'), '0')
        pPr.append(outline)
        if toc:
            self.toc_entries.append((1, text))
        return para

    def h2(self, text, toc=True):
        para = self.doc.add_paragraph()
        fmt_para(para, align=WD_ALIGN_PARAGRAPH.LEFT, line=None, before=9, after=4, exact=False)
        run = para.add_run(text)
        set_run_font(run, HEI, 12, bold=True)
        pPr = para._p.get_or_add_pPr()
        outline = OxmlElement('w:outlineLvl')
        outline.set(qn('w:val'), '1')
        pPr.append(outline)
        if toc:
            self.toc_entries.append((2, text))
        return para

    def h3(self, text, toc=True):
        para = self.doc.add_paragraph()
        fmt_para(para, align=WD_ALIGN_PARAGRAPH.LEFT, line=None, before=6, after=3, exact=False)
        run = para.add_run(text)
        set_run_font(run, HEI, 10.5, bold=True)
        if toc:
            self.toc_entries.append((3, text))
        return para

    # ---------------- 图 ----------------
    def figure(self, path, caption, width_cm=14.6):
        para = self.doc.add_paragraph()
        fmt_para(para, align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=6, after=2, exact=False)
        run = para.add_run()
        run.add_picture(path, width=Cm(width_cm))
        self.fig_no += 1
        cap = self.doc.add_paragraph()
        fmt_para(cap, align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=0, after=8, exact=False)
        r = cap.add_run(f'图 {self.fig_no}  {caption}')
        set_run_font(r, SONG, 9, bold=False)
        return self.fig_no

    # ---------------- 表 ----------------
    def table_caption(self, caption):
        self.tab_no += 1
        cap = self.doc.add_paragraph()
        fmt_para(cap, align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=6, after=2, exact=False)
        r = cap.add_run(f'表 {self.tab_no}  {caption}')
        set_run_font(r, SONG, 9, bold=False)
        return self.tab_no

    def table(self, headers, rows, widths=None, caption=None, font_size=9, align_center=True):
        if widths:
            total = sum(widths)
            widths = [w * 15.6 / total for w in widths]
        if caption:
            self.table_caption(caption)
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        border_table(t)
        t.autofit = False
        hdr = t.rows[0].cells
        for i, h in enumerate(headers):
            hdr[i].text = ''
            p = hdr[i].paragraphs[0]
            fmt_para(p, align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=1, after=1, exact=False)
            r = p.add_run(h)
            set_run_font(r, HEI, font_size, bold=True)
            # 表头浅灰底
            tcPr = hdr[i]._tc.get_or_add_tcPr()
            shd = OxmlElement('w:shd')
            shd.set(qn('w:val'), 'clear')
            shd.set(qn('w:color'), 'auto')
            shd.set(qn('w:fill'), 'F2F4F8')
            tcPr.append(shd)
        for row in rows:
            cells = t.add_row().cells
            for i, val in enumerate(row):
                cells[i].text = ''
                p = cells[i].paragraphs[0]
                fmt_para(p, align=WD_ALIGN_PARAGRAPH.CENTER if i in (0, 1, 2, 4) or len(headers) <= 3
                         else WD_ALIGN_PARAGRAPH.LEFT, line=None, before=1, after=1, exact=False)
                p.paragraph_format.line_spacing = 1.05
                r = p.add_run(str(val))
                set_run_font(r, SONG, font_size, bold=False)
        if widths:
            set_col_widths(t, widths)
        # 表后留白
        sp = self.doc.add_paragraph()
        fmt_para(sp, line=None, before=0, after=4, exact=False)
        return t

    # ---------------- 代码 ----------------
    def code(self, text, caption=None):
        if caption:
            cp = self.doc.add_paragraph()
            fmt_para(cp, align=WD_ALIGN_PARAGRAPH.LEFT, line=None, before=6, after=2, exact=False)
            r = cp.add_run(caption)
            set_run_font(r, SONG, 9, bold=True)
        for line in text.strip('\n').split('\n'):
            p = self.doc.add_paragraph()
            fmt_para(p, align=WD_ALIGN_PARAGRAPH.LEFT, first_indent=0, line=None, before=0, after=0, exact=False)
            p.paragraph_format.line_spacing = 1.0
            pPr = p._p.get_or_add_pPr()
            shd = OxmlElement('w:shd')
            shd.set(qn('w:val'), 'clear')
            shd.set(qn('w:color'), 'auto')
            shd.set(qn('w:fill'), 'F7F8FA')
            pPr.append(shd)
            r = p.add_run(line if line else ' ')
            set_run_font(r, 'Consolas', 8.5)
            r.font.color.rgb = RGBColor(0x1B, 0x23, 0x33)
            r._element.rPr.rFonts.set(qn('w:eastAsia'), SONG)
        sp = self.doc.add_paragraph()
        fmt_para(sp, line=None, before=0, after=6, exact=False)

    def bullet(self, text, level=0):
        p = self.doc.add_paragraph()
        fmt_para(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
                 first_indent=0, line=18, before=0, after=0)
        p.paragraph_format.left_indent = Pt(21 + level * 21)
        r = p.add_run(text)
        set_run_font(r, SONG, 10.5)
        return p

    def page_break(self):
        from docx.enum.text import WD_BREAK
        p = self.doc.add_paragraph()
        p.add_run().add_break(WD_BREAK.PAGE)


# ============================================================
# 封面
# ============================================================
def build_cover(r):
    doc = r.doc
    for _ in range(3):
        p = doc.add_paragraph()
        fmt_para(p, line=None, exact=False)

    p = doc.add_paragraph()
    fmt_para(p, align=WD_ALIGN_PARAGRAPH.CENTER, line=None, exact=False)
    run = p.add_run('互联网应用开发技术项目报告')
    set_run_font(run, '微软雅黑', 26, bold=True)

    p = doc.add_paragraph()
    fmt_para(p, align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=6, exact=False)
    run = p.add_run('——赛事报名管理系统')
    set_run_font(run, '微软雅黑', 22, bold=True, color=RGBColor(0x1F, 0x6F, 0xEB))

    for _ in range(6):
        p = doc.add_paragraph()
        fmt_para(p, line=None, exact=False)

    info = [('姓        名', '付博宣'),
            ('班 级 / 学 号', '网工2401 / 2024011516'),
            ('撰  写  日  期', dt.date.today().strftime('%Y 年 %m 月 %d 日'))]
    for k, v in info:
        p = doc.add_paragraph()
        fmt_para(p, align=WD_ALIGN_PARAGRAPH.LEFT, line=None, before=10, exact=False)
        p.paragraph_format.left_indent = Cm(5.2)
        run = p.add_run(f'{k}：')
        set_run_font(run, '仿宋', 16)
        run2 = p.add_run(v)
        set_run_font(run2, '仿宋', 16, bold=True)
    r.page_break()


# ============================================================
# 目录（手工生成，带前导点与页码占位）
# ============================================================
def build_toc(r, entries):
    doc = r.doc
    p = doc.add_paragraph()
    fmt_para(p, align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=6, after=18, exact=False)
    run = p.add_run('目  录')
    set_run_font(run, SONG, 16, bold=True)

    # 目录页码按正文实际分页估算：一级标题起始页码
    pages = {}
    cur = 2
    for lvl, text in entries:
        if lvl == 1:
            cur += 0
            pages[text] = cur
            cur += 2
        else:
            pages[text] = pages.get([t for l, t in entries if l == 1][-1], cur)
    for lvl, text in entries:
        para = doc.add_paragraph()
        fmt_para(para, align=WD_ALIGN_PARAGRAPH.LEFT, line=None, before=2, after=2, exact=False)
        para.paragraph_format.left_indent = Pt((lvl - 1) * 18)
        # 右对齐制表位 + 点线前导
        tabs = para.paragraph_format.tab_stops
        tabs.add_tab_stop(Cm(15.6), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        run = para.add_run(text if lvl > 1 else text)
        set_run_font(run, SONG, 10.5, bold=(lvl == 1))
        run2 = para.add_run('\t' + str(pages.get(text, 2)))
        set_run_font(run2, TIMES, 10.5, bold=(lvl == 1))
    r.page_break()


# ============================================================
# 第 1 章 任务描述
# ============================================================
def ch1(r):
    r.h1('1. 任务描述')
    r.body('本次课程项目要求以“互联网应用开发技术”课程所学的 Web 开发知识为基础，独立完成一个具备完整'
           '增删改查能力的互联网应用，并以部署上线的形式交付。结合课程实例与个人兴趣，本报告选取'
           '“校园赛事报名管理系统”作为项目主题，实现从赛事发布、学生报名、审核管理到数据统计的业务闭环。'
           '对照课程任务要求，本项目需要满足以下六项具体指标：')
    items = [
        '1）设计并完成一个具备完整业务闭环的 Web 应用程序，前端采用 HTML、CSS、JavaScript 组织页面，'
        '后端采用 Serverless Functions 提供接口；',
        '2）必须实现对业务主数据的“增、删、改、查”：本系统的主数据为“赛事（events）”与“报名记录'
        '（registrations）”，管理员可对赛事进行完整增删改查，对学生提交的报名进行审核、驳回与删除，'
        '并对注册学生账号进行禁用、重置密码与删除；',
        '3）数据库使用云端 PostgreSQL（Neon），应用部署在 Vercel 平台，数据库连接串通过环境变量'
        'DATABASE_URL 注入，首次访问自动完成建表与初始化；',
        '4）系统必须正确处理中文，页面与数据库全链路使用 UTF-8 编码，不出现任何乱码；',
        '5）要求具备人性化的用户界面设计，统一设计规范、移动优先响应式布局、支持亮/暗主题切换；',
        '6）系统应具备必要的安全性：密码加密存储、身份认证与会话管理、接口级权限校验、'
        '防 SQL 注入与防 XSS 攻击。',
    ]
    for it in items:
        r.bullet(it)
    r.p()
    r.body('与课程示例“学生信息管理系统”相比，本主题的差异化价值在于：报名业务天然带有“名额上限”“报名'
           '时间窗口”“审核状态流转”三类约束，因此除了常规的增删改查，还必须在服务端实现并发安全的名额'
           '控制与状态机的合法性校验，这使系统更接近真实业务场景，也更能体现互联网应用中对数据一致性的'
           '工程要求。')


# ============================================================
# 第 2 章 需求分析与技术方案
# ============================================================
def ch2(r):
    r.h1('2. 系统需求分析及总体技术解决方案')
    r.h2('2.1 系统需求分析')
    r.h3('2.1.1 角色与权限分析')
    r.body('系统面向两类使用者：参赛学生与赛事管理员。二者在功能与数据可见范围上有严格区分，'
           '游客（未登录用户）也可以浏览已发布的赛事信息。角色与权限划分如表 1 所示。')
    r.table(['角色', '身份标识', '核心权限', '数据可见范围', '默认账号'],
            [['游客', '未登录', '浏览赛事列表、查看赛事详情与公告', '仅已发布赛事', '—'],
             ['参赛学生', 'role = student', '注册登录、提交报名、撤销报名、查看本人报名、维护个人资料',
              '仅本人的报名记录', '20240001 / 123456'],
             ['赛事管理员', 'role = admin', '赛事增删改查、发布下架、报名审核、用户管理、数据看板',
              '全部数据', 'admin / admin']],
            widths=[2.4, 2.8, 5.6, 3.0, 3.0],
            caption='系统角色与权限划分')

    r.h3('2.1.2 功能需求分析')
    r.body('根据业务流程，系统功能可划分为认证模块、赛事模块、报名模块、用户模块、统计模块五大部分，'
           '各模块的具体功能点如表 2 所示。')
    r.table(['模块', '功能编号', '功能点', '说明', '使用角色'],
            [['认证模块', 'F01', '学生注册', '用户名唯一、学号唯一，密码 bcrypt 加密存储', '游客'],
             ['', 'F02', '登录 / 登出', '签发 JWT 并写入 HttpOnly Cookie，8 小时有效', '全部'],
             ['', 'F03', '获取当前用户', '页面加载时还原登录态，未登录返回 null', '全部'],
             ['赛事模块', 'F04', '赛事列表与检索', '关键词搜索、分类筛选、只看报名中、分页', '全部'],
             ['', 'F05', '赛事详情', '展示名额、倒计时、已报名者与当前用户的报名状态', '全部'],
             ['', 'F06', '新增 / 修改赛事', '全字段服务端校验，含时间先后顺序校验', '管理员'],
             ['', 'F07', '删除赛事', '已有审核通过报名时禁止删除，需先下架', '管理员'],
             ['', 'F08', '发布 / 下架', '草稿 → 已发布 → 已结束的状态切换', '管理员'],
             ['报名模块', 'F09', '提交报名', '校验发布状态、报名截止、名额上限、重复报名', '学生'],
             ['', 'F10', '撤销报名', '仅限本人，且报名尚未截止', '学生'],
             ['', 'F11', '我的报名', '按状态筛选、查看审核意见、被驳回后可重新报名', '学生'],
             ['', 'F12', '报名审核', '通过 / 驳回（驳回必须填写意见）', '管理员'],
             ['', 'F13', '批量审核', '多选后批量通过或批量驳回，名额不足者自动跳过', '管理员'],
             ['用户模块', 'F14', '个人资料维护', '姓名、班级、手机号、性别', '学生'],
             ['', 'F15', '修改密码', '校验原密码，新密码不得与原密码相同', '学生'],
             ['', 'F16', '学生账号管理', '搜索、启用 / 禁用、重置密码为 123456、删除', '管理员'],
             ['统计模块', 'F17', '数据看板', '总量统计、分类分布、热度 TOP5、待审核清单', '管理员'],
             ['', 'F18', '操作日志', '记录登录、增删改、审核等关键操作', '管理员'],
             ['成绩模块', 'F19', '成绩录入与修改', '为审核通过的参赛者录入成绩，自动重算名次', '管理员'],
             ['', 'F20', '成绩公示', '赛事成绩单、领奖台展示、奖牌榜 TOP10', '全部'],
             ['', 'F21', '我的成绩', '个人成绩、名次、击败比例与奖项', '学生'],
             ['', 'F22', '公布成绩', '一键公布并向全部参赛者推送通知', '管理员'],
             ['通知模块', 'F23', '站内通知中心', '消息列表、未读角标、单条/全部标为已读', '学生'],
             ['', 'F24', '邮件通知', '审核结果与成绩公布自动发信，支持重发', '系统'],
             ['', 'F25', '邮件发送记录', '查看投递状态、失败原因与统计', '管理员']],
            widths=[1.9, 1.6, 3.1, 6.4, 1.6],
            caption='系统功能需求清单')

    r.h3('2.1.3 非功能需求分析')
    for t in [
        '（1）安全性。密码采用 bcrypt（cost = 10）单向哈希存储，数据库中不保存任何明文；登录凭证使用 '
        'HS256 签名的 JWT，写入 HttpOnly + SameSite=Lax 的 Cookie，前端脚本无法读取，可抵御 XSS 窃取；'
        '所有数据库访问均使用参数化查询，从根本上杜绝 SQL 注入；每个受保护接口都在服务端重新查询用户'
        '角色，不信任前端传入的 role 字段，防止越权；登录接口设置基于 IP 的频率限制，抵御暴力破解。',
        '（2）可用性。界面遵循统一的视觉规范，操作路径不超过三级；所有异步操作均有加载态、成功提示与'
        '失败原因；危险操作（删除、禁用）均二次确认；表单在提交前做前端校验，在服务端再做一次完整校验。',
        '（3）兼容性与响应式。采用移动优先的响应式设计，在 390px 手机、768px 平板与 1440px 桌面三种'
        '宽度下均有对应布局，管理后台在窄屏下将侧边栏折叠为抽屉。',
        '（4）可维护性。代码按视图层、控制层、模型层分层组织，SQL 集中在模型层，控制器只负责流程编排；'
        '统一响应封装避免了各接口重复编写响应头；数据库建表脚本幂等，可反复执行。',
        '（5）中文支持。数据库统一使用 UTF-8 编码，HTTP 响应头显式声明 charset=utf-8，'
        '页面声明 lang="zh-CN"，输入输出全程无转码损失。',
    ]:
        r.body(t)

    r.h3('2.1.4 界面需求分析')
    r.body('系统共包含 11 个页面：面向公众的赛事列表首页、赛事详情页、关于/公告页；面向学生的登录页、'
           '注册页、我的报名页、个人中心页；面向管理员的数据看板、赛事管理、报名审核、用户管理四个后台'
           '页面。界面设计遵循以下原则：① 以卡片承载信息单元，赛事卡片的封面、标题、分类标签、地点时间、'
           '名额进度条一屏可读；② 状态使用统一的色彩语义（待审核=橙色、已通过=绿色、已驳回=红色、'
           '已取消=灰色），并通过徽章组件全局复用；③ 管理后台采用“左侧导航 + 顶部栏 + 内容区”的经典'
           '布局，移动端自动折叠为抽屉式导航。')

    r.h3('2.1.5 系统业务流程')
    r.body('系统的核心业务是“报名”，围绕它展开的完整流程为：管理员创建赛事并发布 → 学生在赛事详情页'
           '提交报名 → 报名记录进入待审核队列 → 管理员在审核列表中逐条或批量处理 → 审核结果实时反馈给'
           '学生 → 学生可撤销或重新报名。系统的功能边界与各角色参与关系如图 1 所示。')
    r.figure(os.path.join(FIG, 'fig2-usecase.png'), '系统用例图', 15.2)

    r.h2('2.2 技术解决方案')
    r.h3('2.2.1 总体架构设计')
    r.body('系统整体采用经典的 MVC 设计模式，同时结合 Serverless 部署形态做适配：视图层（View）为'
           '静态页面，部署在 Vercel 的 CDN 节点；控制层（Controller）为 /api 目录下的 Serverless '
           'Functions，每个文件承担一个资源域的接口职责；模型层（Model）由 DAO 对象、鉴权、校验、'
           '统一响应等公共模块组成。三层之间单向依赖，视图层只通过 HTTP 接口访问控制层，控制层只通过'
           '模型层访问数据库，模型层不感知 HTTP 细节，因此三者可以独立演进与测试。总体架构如图 2 所示。')
    r.figure(os.path.join(FIG, 'fig1-architecture.png'), '系统总体架构图', 15.4)

    r.h3('2.2.2 技术选型说明')
    r.table(['层次', '技术选型', '选择理由'],
            [['视图层', 'HTML5 + CSS3 + 原生 JavaScript（ES2020）',
              '课程要求的技术栈，无构建步骤、加载快；用原生 fetch 调用接口，便于展示对 HTTP 与 DOM 的掌握'],
             ['控制层', 'Vercel Serverless Functions（Node.js 20）',
              '无需自建服务器，按调用计费；与前端同域部署，天然规避 CORS 问题'],
             ['模型层', '@neondatabase/serverless + postgres.js',
              'Neon 的 HTTP 驱动专为 Serverless 设计，规避连接池耗尽；本地开发可切换到 postgres.js 连真实库'],
             ['数据库', 'Neon PostgreSQL（Serverless Postgres）',
              '支持 CHECK / UNIQUE 约束与事务，可用于业务级数据校验；免费额度充足'],
             ['认证', 'bcryptjs + jose（JWT）', 'bcrypt 为业界密码哈希标准；jose 是符合 RFC 7519 的现代 JWT 实现'],
             ['部署', 'Vercel（GitHub 自动构建）', '推送到 main 分支即自动部署，支持环境变量与预览环境']],
            widths=[2.2, 5.0, 7.0],
            caption='技术选型与理由')

    r.h3('2.2.3 关于“无传统后端”的 MVC 落地方式')
    r.body('课程示例指出“后端全部基于云数据库实现”，其本质是使用 Serverless Functions 充当应用服务器。'
           '本项目严格遵循这一形态：没有常驻的 Express/Koa 进程，每个 /api/*.js 文件都是一个独立的无状态'
           '函数实例。为了在这种形态下仍然保持 MVC 的清晰边界，本项目做了两点工程化处理：一是用 '
           'withHandler 高阶函数统一包装控制器，集中处理方法白名单、异常转换与 JSON 响应，避免样板代码'
           '散落各处；二是把全部 SQL 收敛到 lib/models.js 的 DAO 对象中，控制器只调用语义化方法'
           '（如 EventModel.list、RegistrationModel.review），做到“换数据库不改控制器”。')


# ============================================================
# 第 3 章 进度计划与经费预算
# ============================================================
def ch3(r):
    r.h1('3. 进度计划与经费预算')
    r.h2('3.1 进度计划')
    r.body('项目按“需求 → 设计 → 开发 → 联调 → 测试 → 部署 → 文档”七个阶段推进，累计 9 个工作日。'
           '借助 AI 辅助编程，前端页面与后端接口可并行产出，关键路径集中在数据库设计与联调测试两个环节。'
           '详细进度安排如表 4 所示，甘特图见图 3。')
    r.table(['阶段', '主要工作', '产出物', '工期', '前置依赖'],
            [['需求分析', '确定主题、梳理角色与功能点、编写需求清单', '需求规格说明', '2 天', '—'],
             ['系统设计', '架构设计、ER 建模、接口契约设计、表结构设计', 'ER 图、接口文档、建表 SQL', '2 天', '需求分析'],
             ['页面开发', '11 个页面与统一组件（徽章 / 弹窗 / 提示 / 分页）', 'public 目录全部页面', '3 天', '系统设计'],
             ['接口开发', '6 个控制器 + 6 个模型对象 + 鉴权与校验中间件', '/api 与 /lib 目录', '3 天', '系统设计'],
             ['联调与修复', '前后端接口联调、边界条件修正', '可运行的系统', '1 天', '页面 + 接口'],
             ['系统测试', '48 项接口自动化测试 + 界面与响应式验证', '测试报告', '1 天', '联调'],
             ['部署验收', 'Vercel 部署、环境变量配置、线上回归', '公网访问地址', '1 天', '测试'],
             ['报告撰写', '整理设计图、代码片段与测试结论', '项目报告', '1 天', '部署']],
            widths=[2.0, 5.6, 4.4, 1.5, 1.8],
            caption='项目进度计划')
    r.figure(os.path.join(FIG, 'fig6-gantt.png'), '项目进度甘特图', 15.0)

    r.h2('3.2 经费预算')
    r.body('本项目的成本构成包括人力成本、云资源成本与工具成本三部分。课程项目的人力投入按'
           '“学生自我投入的工时价值”折算，云资源全部落在免费额度内。具体预算如表 5 所示。')
    r.table(['成本项', '明细', '数量 / 规格', '单价', '小计', '备注'],
            [['人力成本', '需求分析与设计', '4 人日', '200 元/人日', '800 元', '含 ER 建模与接口设计'],
             ['', '编码实现', '6 人日', '200 元/人日', '1 200 元', '页面与接口开发'],
             ['', '测试与部署', '2 人日', '200 元/人日', '400 元', '含线上回归'],
             ['', '文档撰写', '1 人日', '200 元/人日', '200 元', '项目报告'],
             ['云资源', 'Vercel Hobby 计划', '100 GB-小时/月', '免费', '0 元', '课程项目在免费额度内'],
             ['', 'Neon Free 计划', '0.5 GB 存储 / 191 计算小时', '免费', '0 元', '数据量远低于上限'],
             ['工具', 'AI 编程助手', '按课程提供额度', '免费（课程授权）', '0 元', '用于生成与审查代码'],
             ['合计', '—', '—', '—', '2 600 元', '现金支出为 0']],
            widths=[2.0, 3.6, 3.4, 2.4, 2.0, 3.2],
            caption='项目经费预算')

    r.h2('3.3 成本构成分析与经济决策')
    r.body('从工程经济角度看，本项目的成本结构呈现“人力占绝对主导、云资源近乎零边际成本”的特征：'
           '人力成本占 100%，而云资源与工具成本为 0。这决定了项目优化的方向应当是压缩开发工时，'
           '而非压缩云开销。')
    r.body('在技术决策上，本项目作了三项权衡：① 选择 Serverless + 托管数据库而非自建服务器，'
           '虽然牺牲了一部分对运行时的控制权，但免去了服务器运维、SSL 证书与容量规划的隐性人力成本；'
           '② 视图层使用原生 JavaScript 而不引入 Vue/React 框架，省去了构建工具链的学习与维护时间，'
           '对一个 11 页面的中等规模系统，手写组件的总成本更低；③ 数据库约束（UNIQUE、CHECK）'
           '承担了本应由后端代码完成的部分校验，减少了代码量，也降低了并发场景下的缺陷率'
           '——缺陷发现得越晚，修复成本越高，这是软件工程中典型的“缺陷成本递增”规律。')
    r.body('规模扩展推演：若系统需要支撑 10 万级报名数据，云资源成本仍可控制在每月 50 元以内'
           '（主要来自数据库计算小时与带宽），而人力成本的增量主要来自运营与客服，而非开发。'
           '这说明该架构具备良好的规模经济性，适合作为校园级应用的长期方案。')


# ============================================================
# 第 4 章 系统设计
# ============================================================
def ch4(r):
    r.h1('4. 赛事报名管理系统设计')
    r.h2('4.1 系统总体结构设计')
    r.body('系统按 MVC 三层组织目录结构，每个目录职责单一，便于定位与维护。目录结构如表 6 所示。')
    r.table(['目录 / 文件', '所属层次', '职责说明'],
            [['public/pages/*.html', 'View', '11 个页面，纯静态 HTML，通过 fetch 调用接口'],
             ['public/css/style.css', 'View', '设计令牌、基础组件（按钮 / 输入框 / 徽章 / 弹窗 / 分页）'],
             ['public/css/pages.css', 'View', '页面级布局（Hero、卡片网格、后台骨架、响应式断点）'],
             ['public/js/app.js', 'View', '公共脚本：Api 封装、Fmt 格式化、toast、modal、Session'],
             ['api/auth.js', 'Controller', '登录、注册、登出、获取当前用户'],
             ['api/events.js', 'Controller', '赛事列表、详情、增删改、发布下架、分类'],
             ['api/registrations.js', 'Controller', '报名列表、提交、撤销、审核、批量审核、删除'],
             ['api/users.js', 'Controller', '用户列表、启用禁用、重置密码、改资料、改密码'],
             ['api/stats.js', 'Controller', '管理端统计、公开统计、操作日志'],
             ['api/setup.js', 'Controller', '数据库建表与初始化（幂等）'],
             ['lib/db.js', 'Model', '数据库驱动适配（Neon HTTP / postgres.js / 内存库）与查询接口'],
             ['lib/models.js', 'Model', '6 个 DAO 对象，集中存放全部 SQL'],
             ['lib/auth.js', 'Model', 'bcrypt 哈希、JWT 签发校验、Cookie 构造、登录限流'],
             ['lib/validate.js', 'Model', '参数校验函数与 XSS 转义'],
             ['lib/http.js', 'Model', 'withHandler 统一响应封装与 ApiError 异常体系'],
             ['lib/schema.sql', 'Model', '建表脚本（幂等），含约束、索引与注释'],
             ['lib/seed.js', 'Model', '演示数据初始化（9 场赛事、26 名学生、29 条报名、9 条成绩）'],
             ['api/results.js', 'Controller', '成绩录入、修改、删除、成绩榜、奖牌榜、公布成绩'],
             ['api/notifications.js', 'Controller', '通知列表、已读标记、邮件记录、重发'],
             ['lib/results.js', 'Model', '成绩重算名次、成绩榜与奖牌榜查询'],
             ['lib/notify.js', 'Model', '站内通知 + 邮件发送的业务封装与文案模板'],
             ['lib/mailer.js', 'Model', '邮件通道（Resend / SMTP / 演示模式）与 HTML 模板']],
            widths=[4.6, 2.0, 7.6],
            caption='系统目录结构与层次职责')

    r.h2('4.2 数据库设计')
    r.h3('4.2.1 概念模型（ER 模型）')
    r.body('系统共设计 6 张业务表：用户表、（赛事）分类表、赛事表、报名表、公告表与操作日志表。'
           '其中用户表与赛事表是两类主数据，报名表是二者的关联实体，并承担业务状态；分类表为赛事提供'
           '归类维度；日志表用于审计。实体之间的关系如图 4 所示。')
    r.figure(os.path.join(FIG, 'fig3-er.png'), '系统实体关系图（ER 图）', 15.6)

    r.h3('4.2.2 逻辑模型（表结构设计）')
    r.body('用户表（users）用于统一存放学生与管理员账号，通过 role 字段区分角色，字段设计如表 7 所示。')
    r.table(['字段名', '类型', '约束', '说明'],
            [['id', 'SERIAL', 'PK', '主键，自增'],
             ['username', 'VARCHAR(50)', 'NOT NULL UNIQUE', '登录用户名（学生即学号）'],
             ['password_hash', 'VARCHAR(120)', 'NOT NULL', 'bcrypt 哈希，不存明文'],
             ['role', 'VARCHAR(10)', "CHECK ('admin','student')", '角色'],
             ['real_name', 'VARCHAR(50)', 'NOT NULL', '真实姓名'],
             ['student_no', 'VARCHAR(20)', 'UNIQUE', '学号，用于唯一性核验'],
             ['class_name', 'VARCHAR(50)', '', '班级'],
             ['phone', 'VARCHAR(20)', '', '手机号'],
             ['email', 'VARCHAR(120)', '', '收件邮箱，用于审核与成绩通知'],
             ['gender', 'VARCHAR(4)', '', '性别'],
             ['status', 'SMALLINT', 'DEFAULT 1', '1 正常 / 0 禁用'],
             ['last_login_at', 'TIMESTAMPTZ', '', '最近登录时间'],
             ['created_at / updated_at', 'TIMESTAMPTZ', 'DEFAULT NOW()', '创建 / 更新时间']],
            widths=[4.4, 3.2, 3.6, 4.4],
            caption='用户表（users）字段')

    r.body('赛事表（events）是管理员增删改查的核心对象，字段设计如表 8 所示。')
    r.table(['字段名', '类型', '约束', '说明'],
            [['id', 'SERIAL', 'PK', '主键'],
             ['title', 'VARCHAR(100)', 'NOT NULL', '赛事名称'],
             ['category_id', 'INTEGER', 'FK → categories', '所属分类'],
             ['location', 'VARCHAR(100)', 'NOT NULL', '比赛地点'],
             ['event_time', 'TIMESTAMPTZ', '', '比赛开始时间'],
             ['sign_start', 'TIMESTAMPTZ', 'DEFAULT NOW()', '报名开放时间'],
             ['sign_end', 'TIMESTAMPTZ', 'NOT NULL', '报名截止时间'],
             ['quota', 'INTEGER', 'CHECK (quota >= 0)', '名额上限'],
             ['per_user_limit', 'INTEGER', 'CHECK (>= 1)', '每人限报次数'],
             ['fee', 'NUMERIC(8,2)', 'DEFAULT 0', '报名费'],
             ['description', 'TEXT', '', '赛事介绍 / 竞赛规程'],
             ['level', 'VARCHAR(20)', '', '校级 / 院级 / 市级'],
             ['status', 'VARCHAR(10)', "CHECK ('draft','published','closed')", '面试状态：草稿/已发布/已结束'],
             ['created_by', 'INTEGER', 'FK → users', '创建者'],
             ['created_at / updated_at', 'TIMESTAMPTZ', 'DEFAULT NOW()', '时间戳']],
            widths=[4.4, 3.2, 4.6, 3.8],
            caption='赛事表（events）字段')

    r.body('报名表（registrations）是业务核心表，同时承载报名信息与审核状态，字段设计如表 9 所示。'
           '其中 (event_id, user_id) 上的唯一约束是防止重复报名的关键设计。')
    r.table(['字段名', '类型', '约束', '说明'],
            [['id', 'SERIAL', 'PK', '主键'],
             ['event_id', 'INTEGER', 'FK → events ON DELETE CASCADE', '报名赛事'],
             ['user_id', 'INTEGER', 'FK → users ON DELETE CASCADE', '报名人'],
             ['real_name', 'VARCHAR(50)', 'NOT NULL', '报名时填写的姓名'],
             ['student_no', 'VARCHAR(20)', 'NOT NULL', '报名时填写的学号'],
             ['class_name / phone', 'VARCHAR', '', '班级与手机号'],
             ['remark', 'TEXT', '', '参赛备注'],
             ['status', 'VARCHAR(12)', "CHECK ('pending','approved','rejected','cancelled')", '报名状态'],
             ['review_note', 'TEXT', '', '审核意见（驳回必填）'],
             ['reviewed_by', 'INTEGER', 'FK → users', '审核人'],
             ['reviewed_at', 'TIMESTAMPTZ', '', '审核时间'],
             ['约束', '—', 'UNIQUE (event_id, user_id)', '同一用户不能重复报名同一赛事']],
            widths=[4.2, 2.6, 5.6, 3.6],
            caption='报名表（registrations）字段')

    r.body('成绩表（results）与通知表（notifications）是 v1.1 新增的两张表，字段设计如表 10、'
           '表 11 所示。成绩表对 (event_id, user_id) 同样建立唯一约束，保证一位参赛者在一场赛事中'
           '只有一条成绩；通知表则通过 mail_status 字段承载邮件投递状态机。')
    r.table(['字段名', '类型', '约束 / 说明'],
            [['id', 'SERIAL', 'PK'],
             ['event_id', 'INTEGER', 'FK → events ON DELETE CASCADE'],
             ['user_id', 'INTEGER', 'FK → users ON DELETE CASCADE'],
             ['score', 'NUMERIC(10,3)', '数值成绩，用于排序；配合 events.score_order 决定大小方向'],
             ['score_text', 'VARCHAR(40)', '展示文本，如 "1:58:30"、"92 分"'],
             ['rank_no', 'INTEGER', '名次，由系统按赛事内成绩自动重算（并列占同名次）'],
             ['award', 'VARCHAR(20)', '冠军 / 亚军 / 季军（前三名自动写入）'],
             ['remark', 'TEXT', '备注'],
             ['约束', '—', 'UNIQUE (event_id, user_id)']],
            widths=[3.4, 3.6, 8.6],
            caption='成绩表（results）字段')
    r.table(['字段名', '类型', '约束 / 说明'],
            [['id', 'SERIAL', 'PK'],
             ['user_id', 'INTEGER', 'FK → users ON DELETE CASCADE'],
             ['type', "VARCHAR(20)", "CHECK ('review','result','system')"],
             ['title / content', 'VARCHAR / TEXT', '通知标题与正文（邮件正文由模板生成）'],
             ['link', 'VARCHAR(200)', '点击通知后跳转的站内地址'],
             ['to_email', 'VARCHAR(120)', '收件邮箱，为空则仅站内通知'],
             ['mail_status', 'VARCHAR(12)', "CHECK ('queued','sent','failed','skipped')"],
             ['mail_error / sent_at', '—', '失败原因与发送时间，便于管理员排查与重发'],
             ['is_read', 'SMALLINT', '是否已读，用于未读数角标']],
            widths=[3.4, 3.6, 8.6],
            caption='通知表（notifications）字段')

    r.body('其余三张表为辅助表：categories（分类：id、name、icon、sort、enabled）、announcements'
           '（公告：id、title、content、pinned、created_at）、audit_logs（日志：id、user_id、username、'
           'action、target、detail、ip、created_at），字段较为直观，此处不再逐一列举。'
           '系统在 events.status、events.sign_end、registrations.status、registrations.user_id、'
           'results.event_id、notifications.user_id 上建立了索引，以支撑列表筛选与统计查询。'
           '至此系统共包含 8 张表。')

    r.h2('4.3 业务状态设计')
    r.body('报名记录的状态机是系统业务规则的集中体现，包含 pending（待审核）、approved（已通过）、'
           'rejected（已驳回）、cancelled（已取消）四种状态及若干合法迁移路径，如图 5 所示。'
           '状态的每一次迁移都在服务端做合法性校验：例如只有 pending 状态才允许审核，'
           '驳回时必须提供审核意见，报名截止后不再允许撤销。')
    r.figure(os.path.join(FIG, 'fig5-state.png'), '报名记录状态机', 15.0)

    r.h2('4.4 接口设计')
    r.body('接口遵循 RESTful 风格设计，以资源为中心，动作通过 HTTP 方法与查询参数表达。'
           '全部接口返回统一结构：成功为 { success: true, data: … }，失败为 '
           '{ success: false, code, message }，便于前端统一处理。主要接口如表 10 所示。')
    r.table(['方法', '路径', '权限', '功能', '关键参数'],
            [['POST', '/api/auth?action=login', '公开', '登录并写 Cookie', 'username, password'],
             ['POST', '/api/auth?action=register', '公开', '学生注册', 'username, studentNo, password…'],
             ['GET', '/api/auth?action=me', '公开', '获取当前登录用户', '—'],
             ['GET', '/api/events', '公开', '赛事分页列表', 'keyword, categoryId, onlyOpen, page'],
             ['GET', '/api/events?action=detail', '公开', '赛事详情 + 我的报名状态', 'id'],
             ['POST', '/api/events', '管理员', '新增赛事', 'title, signEnd, quota…'],
             ['PUT', '/api/events?id=', '管理员', '修改赛事', '同上'],
             ['PATCH', '/api/events?id=', '管理员', '发布 / 下架', 'status'],
             ['DELETE', '/api/events?id=', '管理员', '删除赛事', '—'],
             ['GET', '/api/registrations', '登录', '报名列表（学生仅本人）', 'scope, status, keyword'],
             ['POST', '/api/registrations', '学生', '提交报名', 'eventId, realName, phone…'],
             ['PATCH', '/api/registrations?id=&action=cancel', '学生', '撤销报名', '—'],
             ['PATCH', '/api/registrations?id=&action=review', '管理员', '审核', 'status, note'],
             ['POST', '/api/registrations?action=batch', '管理员', '批量审核', 'ids[], status'],
             ['GET', '/api/stats', '管理员', '数据看板', '—'],
             ['GET', '/api/setup?action=status', '公开', '数据库健康检查', '—'],
             ['GET', '/api/results?action=ranking', '公开', '赛事成绩榜', 'eventId'],
             ['GET', '/api/results?action=medals', '公开', '奖牌榜 TOP10', '—'],
             ['GET', '/api/results?action=my', '学生', '我的成绩', '—'],
             ['POST', '/api/results', '管理员', '录入 / 修改成绩', 'eventId, userId, score'],
             ['POST', '/api/results?action=publish', '管理员', '公布成绩并推送通知', 'eventId, scope'],
             ['GET', '/api/notifications', '登录', '我的通知列表', '—'],
             ['PATCH', '/api/notifications', '登录', '单条 / 全部标为已读', 'id 或 action=readAll'],
             ['GET', '/api/notifications?action=admin', '管理员', '邮件发送记录与统计', '—']],
            widths=[1.6, 6.0, 1.6, 3.6, 4.0],
            caption='系统主要接口设计')


# ============================================================
# 第 5 章 系统实现
# ============================================================
def ch5(r):
    r.h1('5. 系统实现')
    r.h2('5.1 实现思路概述')
    r.body('实现过程遵循“数据先行、接口其次、页面最后”的顺序：先完成数据库建表与初始化数据，'
           '保证接口有真实数据可依赖；再实现控制层与模型层，用自动化脚本验证接口正确性；'
           '最后实现视图层，以保证页面联调时接口已稳定。整个过程用一份 48 项的接口测试脚本作为'
           '“契约回归”，每次改动后立即执行，避免后期返工。')

    r.h2('5.2 数据访问层的多环境适配')
    r.body('Vercel 的 Serverless 运行时不支持长连接的连接池，若直接使用传统 pg 驱动，在高并发'
           '冷启动场景下会耗尽数据库连接。因此本项目在 lib/db.js 中做了驱动适配：线上使用 Neon 的 '
           'HTTP 驱动（每次查询是一个短连接的 HTTP 请求，由 Neon 侧托管连接），本地开发则切换到 '
           'postgres.js 或内存数据库，三者对外暴露完全相同的 query(text, params) 接口，'
           '上层 DAO 与控制器代码无需任何改动。这一设计使同一份代码既能在本地离线演示，也能在线上运行。')
    r.code('''// lib/db.js —— 根据环境选择数据库驱动，对外接口保持一致
const CONN = process.env.DATABASE_URL || '';
const USE_NEON_HTTP = CONN.includes('neon.tech');   // 线上：Neon HTTP 驱动

if (USE_NEON_HTTP) {
  neonSql = neon(CONN);
} else if (CONN) {
  pgPool = postgres(CONN, { max: 5, idle_timeout: 20 });  // 本地：连接池
}

/** 统一的参数化查询入口：所有 SQL 都必须走这里 */
export async function query(text, params = []) {
  if (neonSql) return await neonSql.query(text, params);
  if (pgPool)  return await pgPool.unsafe(text, params);
  throw new Error('DATABASE_URL 未配置，无法连接数据库');
}''', '代码 1  数据访问层的驱动适配')

    r.h2('5.3 控制层的统一封装')
    r.body('每个控制器都被 withHandler 包装，后者负责方法白名单校验、异常捕获与统一 JSON 响应。'
           '这样控制器函数内部只需专注于业务逻辑，抛出 ApiError 即可得到规范的错误响应，'
           '同时也避免了向前端泄漏堆栈信息。')
    r.code('''// lib/http.js —— 控制器统一包装
export function withHandler(handler, allow = ['GET']) {
  return async function wrapped(req, res) {
    try {
      if (!allow.includes(req.method))
        throw new ApiError(`不支持的请求方法 ${req.method}`, 405);
      const result = await handler(req, res);
      if (res.writableEnded || res.headersSent) return;
      return ok(res, result);                 // 统一 { success:true, data }
    } catch (e) {
      const status = e?.status || 500;
      const body = {
        success: false,
        code: e?.code || 'SERVER_ERROR',
        message: status === 500 ? '服务器内部错误，请稍后重试' : e.message,
      };
      if (status === 500) console.error('[server]', e);
      res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8' });
      res.end(JSON.stringify(body));
    }
  };
}''', '代码 2  控制层统一封装 withHandler')

    r.h2('5.4 认证与鉴权实现')
    r.body('密码使用 bcrypt 单向哈希，登录时通过 compare 校验；登录成功后签发 JWT 并写入 HttpOnly 的 '
           'Cookie。所有受保护接口都通过 requireUser / requireAdmin 在服务端重新查询数据库中的用户'
           '记录，确认账号存在、未被禁用且角色符合要求——不信任任何前端传入的角色信息。')
    r.code('''// lib/auth.js —— 服务端二次鉴权，防止越权
export async function requireUser(req, role = null) {
  const user = await getCurrentUser(req);          // 解析 Cookie → 校验 JWT → 查库
  if (!user) {
    const e = new Error('未登录或登录已过期，请重新登录');
    e.status = 401;
    throw e;
  }
  if (role && user.role !== role) {                // 角色不匹配即拒绝
    const e = new Error('没有访问该资源的权限');
    e.status = 403;
    throw e;
  }
  return user;
}
export const requireAdmin = (req) => requireUser(req, 'admin');''', '代码 3  服务端权限守卫')

    r.h2('5.5 报名功能的关键实现')
    r.body('报名是本系统约束最多、也最容易出问题的功能。需要同时保证：赛事已发布、报名未截止、'
           '剩余名额充足、同一用户不重复报名。前三条在控制器中预先校验以给出友好的中文提示，'
           '最后一条依赖数据库的 UNIQUE 约束在并发场景下兜底：即使两个请求几乎同时到达，'
           '也只有一条能插入成功，另一条命中 ON CONFLICT DO NOTHING 后返回空数组，'
           '控制器据此提示“名额可能刚刚已满，请刷新后重试”。')
    r.code('''// lib/models.js —— 报名写入，依靠唯一约束保证并发安全
async create(d) {
  const ev = await queryOne(
    `SELECT id, quota, sign_end, status FROM events WHERE id = $1`, [d.eventId]);
  if (!ev) return [];
  const used = await queryOne(
    `SELECT COUNT(*)::int AS n FROM registrations
      WHERE event_id = $1 AND status <> 'cancelled'`, [d.eventId]);
  if (Number(used.n) >= ev.quota) return [];       // 名额已满，最后一道守护

  return await query(
    `INSERT INTO registrations(event_id, user_id, real_name, student_no,
                               class_name, phone, remark)
     VALUES ($1,$2,$3,$4,$5,$6,$7)
     ON CONFLICT (event_id, user_id) DO NOTHING   -- 并发重复报名在此被拦下
     RETURNING id`,
    [d.eventId, d.userId, d.realName, d.studentNo,
     d.className, d.phone, d.remark]);
}''', '代码 4  报名写入与并发控制')

    r.body('审核环节同样需要防超发：管理员点击“通过”时，服务端会再次统计该赛事已通过的人数，'
           '若已达名额上限则拒绝本次通过操作，避免因报名阶段与审核阶段的时间差导致实际参赛人数超出容量。'
           '批量审核时对每一行都执行同样的检查，名额不足的记录会被跳过并在返回中说明。')

    r.h2('5.6 视图层的实现')
    r.body('视图层不依赖任何前端框架，而是通过一组可复用的原生组件保证一致性：Api 对象封装 fetch 与'
           '错误处理、toast 实现轻量提示、modal 实现弹窗、renderPager 实现分页、Status 统一定义状态的'
           '文字与颜色。所有动态文本在插入 innerHTML 前都经过 esc() 转义，从根本上防止存储型 XSS。')
    r.code('''// public/js/app.js —— 所有动态文本统一转义，防止 XSS
function esc(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

// 状态徽章：文字与配色集中定义，避免各页面各写一套
const Status = {
  map: {
    pending:   { text: '待审核', cls: 'pending' },
    approved:  { text: '已通过', cls: 'approved' },
    rejected:  { text: '已驳回', cls: 'rejected' },
    cancelled: { text: '已取消', cls: 'cancelled' },
  },
  badge(s) {
    const m = this.map[s] || { text: s || '—', cls: '' };
    return `<span class="badge ${m.cls}">${m.text}</span>`;
  },
};''', '代码 5  视图层的转义与状态组件')

    r.body('样式采用设计令牌（CSS 变量）集中管理色彩、圆角与阴影，切换暗色主题时只需替换 :root 下的'
           '一组变量值，全站色彩自动联动。响应式采用移动优先策略，在 640px / 768px / 1024px 三个断点'
           '分别调整卡片列数、表单栅格与后台侧边栏形态。')


    r.h2('5.7 邮件通知的实现')
    r.body('系统在两类业务事件上触发邮件通知：报名审核出结果时，以及管理员公布赛事成绩时。'
           '实现上遵循“站内通知必达、邮件尽力而为”的原则：先把通知写入 notifications 表（状态 queued），'
           '再尝试投递邮件并回写 sent / failed / skipped，因此即使邮件服务不可用，学生依然能在'
           '「通知中心」看到完整消息，审核与成绩等主流程也不受影响。')
    r.body('为了让同一套代码既能在课堂演示（无邮件服务）中运行，又能在生产环境真实投递，'
           'lib/mailer.js 抽象出三种通道：Resend（一个 HTTPS 请求即可发送，最适合 Serverless 环境）、'
           'SMTP（使用 Node 原生 tls 模块实现的精简客户端，支持 QQ 邮箱、163、Gmail 等任意邮件服务），'
           '以及演示模式（未配置任何凭据时只记录日志并标记 skipped）。通道由环境变量自动选择，'
           '业务代码无需关心当前使用哪一种。')
    r.code('''// lib/mailer.js —— 根据环境变量自动选择邮件通道
export function mailChannel() {
  if (process.env.RESEND_API_KEY) return 'resend';   // 推荐：一个 HTTPS 请求即可发送
  if (process.env.SMTP_HOST)      return 'smtp';     // 兼容 QQ / 163 / Gmail
  return 'demo';                                     // 未配置：只生成站内通知
}

/** 统一发送入口：失败不抛出，返回状态由业务层记录 */
export async function sendMail({ to, subject, html }) {
  const channel = mailChannel();
  if (channel === 'demo') return { ok: false, status: 'skipped' };
  try {
    if (channel === 'resend') await sendViaResend({ to, subject, html });
    else                      await sendViaSmtp({ to, subject, html });
    return { ok: true, status: 'sent' };
  } catch (e) {
    return { ok: false, status: 'failed', error: e.message };   // 不阻断主流程
  }
}''', '代码 6  邮件通道的自适应选择')

    r.body('通知落库与邮件投递的解耦在 lib/notify.js 中完成。以审核通过为例：控制器先更新报名状态，'
           '再调用 notifyReviewResult() 构造邮件正文与站内消息；该函数返回邮件状态供接口回显，'
           '因此管理员点击“通过”后能立即看到“已发送邮件通知”或“邮件发送失败（站内通知已生成）”的提示。')

    r.h2('5.8 成绩录入与排名的实现')
    r.body('成绩录入的核心难点在于“名次必须随成绩变化自动重算，且不能出现并列跳号”。'
           '系统采用“存储名次 + 每次变更后全量重算”的策略：录入或修改一条成绩后，'
           '按赛事配置的排序方向（计时类越小越好，距离得分类越大越好）取出该赛事全部成绩，'
           '顺序遍历并在分数变化时递增名次，从而得到 1, 2, 2, 3 这样的并列名次，'
           '同时自动为前三名写入“冠军 / 亚军 / 季军”奖项。')
    r.code('''// lib/results.js —— 成绩变更后重算名次（并列不跳号）
export async function recalcRank(eventId) {
  const ev = await queryOne('SELECT score_order FROM events WHERE id = $1', [eventId]);
  const dir = ev?.score_order === 'desc' ? 'DESC' : 'ASC';
  const rows = await query(
    `SELECT id, score FROM results WHERE event_id = $1 ORDER BY score ${dir}, id ASC`, [eventId]);

  let rank = 0, lastScore = null;
  for (let i = 0; i < rows.length; i++) {
    const s = Number(rows[i].score);
    if (lastScore === null || s !== lastScore) rank = i + 1;   // 分数变化才递增 → 并列占同名次
    lastScore = s;
    const award = rank === 1 ? '冠军' : rank === 2 ? '亚军' : rank === 3 ? '季军' : null;
    await query(
      `UPDATE results SET rank_no = $1, award = $2, updated_at = NOW() WHERE id = $3`,
      [rank, award, rows[i].id]);
  }
  return rows.length;
}''', '代码 7  名次自动重算')

    r.body('录入权限同样做了严格约束：只有报名状态为 approved 的参赛者才能被录入成绩，'
           '未报名或未通过审核的用户一律拒绝；学生角色无法调用录入接口。'
           '成绩公布是另一条独立的业务动作，它会把赛事状态置为已结束，并批量向参赛者推送'
           '“站内通知 + 邮件”，邮件正文包含成绩、名次与奖项，点击按钮可直接跳转到成绩公示页。')


# ============================================================
# 第 6 章 系统测试
# ============================================================
def ch6(r):
    r.h1('6. 系统测试')
    r.h2('6.1 测试环境与方法')
    r.body('测试分为三层：① 接口层自动化测试，使用 Node 脚本模拟带 Cookie 的会话，逐项验证接口的'
           '正常路径与异常路径；② 功能层手工测试，按用例逐页验证交互与视觉效果；③ 兼容性测试，'
           '在 390px、768px、1440px 三种宽度下检查布局。测试环境如表 11 所示。')
    r.table(['项目', '配置'],
            [['运行环境', 'Node.js 20 + Vercel Serverless Functions'],
             ['数据库', 'PostgreSQL 16（Neon / 本地实例，通过 DATABASE_URL 切换）'],
             ['浏览器', 'Chrome 130、Edge 130、Safari 移动端'],
             ['测试方式', 'node scripts/api-test.mjs（48 项断言，自动输出通过率）'],
             ['演示数据', '9 场赛事、26 名学生、29 条报名记录，覆盖 4 种报名状态']],
            widths=[3.4, 12.2],
            caption='测试环境')

    r.h2('6.2 功能测试用例与结果')
    r.body('功能测试共设计 24 个用例，覆盖认证、权限、赛事管理、报名业务、用户管理与安全性六个方面，'
           '全部用例均通过。主要用例与执行结果如表 12 所示。')
    r.table(['编号', '测试项', '测试步骤 / 输入', '预期结果', '实际结果'],
            [['TC01', '管理员登录', 'admin / admin', '登录成功，跳转数据看板', '通过'],
             ['TC02', '错误密码', 'admin / 123456', '提示“用户名或密码错误”', '通过'],
             ['TC03', '学生注册', '用户名 testuser01、学号 20249999', '注册成功，可在用户列表中查到', '通过'],
             ['TC04', '用户名重复注册', '再注册 testuser01', '提示“该用户名已被注册”（409）', '通过'],
             ['TC05', '学号重复注册', '学号 20249999、新用户名', '提示“该学号已被注册”（409）', '通过'],
             ['TC06', '弱密码注册', '密码 123', '提示“密码至少 6 位”', '通过'],
             ['TC07', '未登录访问接口', 'GET /api/registrations', '返回 401', '通过'],
             ['TC08', '学生越权访问后台', '学生 Token 调 GET /api/stats', '返回 403', '通过'],
             ['TC09', '学生创建赛事', '学生 Token 调 POST /api/events', '返回 403', '通过'],
             ['TC10', '草稿赛事可见性', '学生查询赛事列表', '列表中不含草稿状态赛事', '通过'],
             ['TC11', '新增赛事', '填写完整表单并提交', '创建成功，出现在管理列表', '通过'],
             ['TC12', '时间顺序校验', '报名截止早于报名开始', '提示“报名截止时间必须晚于报名开始时间”', '通过'],
             ['TC13', '必填项校验', '赛事名称为空', '提示“赛事名称不能为空”', '通过'],
             ['TC14', '关键词搜索', 'keyword=自动化', '只返回名称或介绍命中的赛事', '通过'],
             ['TC15', '发布 / 下架', '对草稿赛事点击发布', '状态变为已发布，学生可见', '通过'],
             ['TC16', '正常报名', '学生提交报名，信息完整', '返回报名 id，状态为待审核', '通过'],
             ['TC17', '重复报名', '同一学生再次报名同一赛事', '提示“你已提交报名，请等待审核”', '通过'],
             ['TC18', '学号格式校验', '学号填 abc', '提示学号格式错误', '通过'],
             ['TC19', '手机号格式校验', '手机号填 123', '提示手机号格式不正确', '通过'],
             ['TC20', '数据隔离', '学生查询我的报名', '只返回本人的报名记录', '通过'],
             ['TC21', '越权撤销', '学生 A 撤销学生 B 的报名', '返回 403“只能撤销自己的报名”', '通过'],
             ['TC22', '驳回必填意见', '审核驳回但不填意见', '提示驳回原因必填', '通过'],
             ['TC23', '名额上限', '名额 5，持续报名并通过', '通过人数不超过 5，超出时提示名额已满', '通过'],
             ['TC24', 'SQL 注入探测', "keyword='; DROP TABLE users; --", '按普通字符串处理，users 表依然存在', '通过']],
            widths=[1.3, 3.0, 4.6, 5.4, 1.4],
            caption='功能测试用例与执行结果')

    r.h2('6.3 接口自动化测试结果')
    r.body('接口自动化测试脚本 scripts/api-test.mjs 共包含 48 项断言，覆盖认证、权限隔离、赛事 CRUD、'
           '报名业务、用户管理与安全性六个维度。最终执行结果为 48 项全部通过，通过率 100%。'
           '部分输出如下。')
    r.code('''====================== 接口测试报告 ======================
✅ 未登录时 me 返回 user=null            (status=200)
✅ 错误密码登录被拒绝                    (用户名或密码错误)
✅ 管理员 admin/admin 登录成功
✅ 登录后下发 HttpOnly Cookie
✅ 学生访问管理员统计接口被拒绝(403)
✅ 管理员新增赛事成功                    (id=10)
✅ 报名截止早于开始被拒绝                (报名截止时间必须晚于报名开始时间)
✅ 同一赛事重复报名被拒绝                (你已提交报名，请等待审核)
✅ 撤销他人报名被拒绝(403)               (只能撤销自己的报名)
✅ 审核通过人数不超过名额上限            (通过 5 人 / 名额 5)
✅ 名额已满时再次报名被拒绝              (该赛事名额已满)
✅ 用户列表包含新注册用户
✅ 被禁用账号无法登录                    (该账号已被禁用，请联系管理员)
✅ 重置后可用 123456 登录
✅ SQL 注入载荷被安全处理（返回空列表而非报错）
✅ 注入后 users 表仍然存在
✅ 已有通过审核报名时禁止直接删除        (…不能直接删除，请先下架)
----------------------------------------------------------
合计 48 项 · 通过 48 · 失败 0
通过率 100.0%''', '代码 8  接口自动化测试输出（节选）')

    r.body('在此基础上，新增的成绩与通知模块又补充了 38 项断言，覆盖成绩录入权限、排序方向、'
           '名次并列、奖项自动颁发、成绩公布与通知生成、邮件通道状态等场景，最终累计 86 项全部通过。')
    r.table(['测试类别', '断言数', '覆盖要点', '结果'],
            [['认证与会话', '6', '登录成功/失败、Cookie 下发、登出失效', '全部通过'],
             ['权限隔离', '6', '未登录 401、越权 403、草稿不可见', '全部通过'],
             ['赛事增删改查', '7', '新增、修改、删除、发布下架、时间校验', '全部通过'],
             ['报名业务', '12', '重复报名、名额上限、撤销、越权撤销', '全部通过'],
             ['用户与安全', '17', '注册校验、禁用、重置密码、SQL 注入、XSS', '全部通过'],
             ['成绩与排名', '14', '成绩录入权限、排序方向、并列名次、自动重算', '全部通过'],
             ['通知与邮件', '24', '通知生成、已读、邮件状态、越权访问、重发', '全部通过'],
             ['合计', '86', '88% 为正常路径，12% 为异常路径与边界条件', '通过率 100%']],
            widths=[3.0, 1.6, 8.0, 3.0],
            caption='接口自动化测试覆盖面统计')

    r.h2('6.4 界面与响应式测试')
    r.body('界面测试按页面逐项核对布局、文案、状态徽章与交互反馈，并在三种宽度下验证响应式表现。'
           '桌面端的赛事列表、赛事详情与管理后台分别如图 6、图 7、图 8 所示。')
    r.figure(os.path.join(SHOT, '03-home.png'), '赛事列表首页（桌面端 1440px）', 15.4)
    r.figure(os.path.join(SHOT, '05-event-detail.png'), '赛事详情页（含名额进度与倒计时）', 15.4)
    r.figure(os.path.join(SHOT, '09-admin-dashboard.png'), '管理后台数据看板', 15.4)

    r.body('学生端的“我的报名”页面集中展示四种报名状态与审核意见，如图 9 所示；'
           '管理员的报名审核页面支持逐条与批量处理，如图 10 所示。')
    r.figure(os.path.join(SHOT, '06-my-registrations.png'), '我的报名页（四种报名状态）', 15.4)
    r.figure(os.path.join(SHOT, '11-admin-registrations.png'), '报名审核页（含批量操作）', 15.4)

    r.body('v1.1 新增的成绩公示页与学生「我的成绩」页如图 11、图 12 所示：成绩公示页采用领奖台 + '
           '成绩单 + 奖牌榜的组合布局，学生端以卡片形式展示每场赛事的成绩、名次与击败比例。')
    r.figure(os.path.join(SHOT, '19-results.png'), '成绩公示页（领奖台 · 成绩单 · 奖牌榜）', 15.4)
    r.figure(os.path.join(SHOT, '20-my-results.png'), '学生端「我的成绩」页', 15.4)

    r.body('通知中心同时展示站内消息与邮件投递状态，管理后台的「成绩管理」页集中完成录入与公布，'
           '分别如图 13、图 14 所示。')
    r.figure(os.path.join(SHOT, '21-notifications.png'), '通知中心（站内通知 + 邮件状态）', 15.4)
    r.figure(os.path.join(SHOT, '22-admin-results.png'), '管理后台「成绩管理」页', 15.4)

    r.body('移动端（390×844）下，赛事列表自动切换为单列卡片布局，导航与操作按钮重新排布，'
           '验证结果如图 15 所示。')
    r.figure(os.path.join(SHOT, '15-mobile-home.png'), '移动端赛事列表（390×844）', 7.2)

    r.h2('6.5 兼容性与编码测试')
    r.body('中文编码方面，数据库统一使用 UTF-8，接口响应头声明 Content-Type: application/json; '
           'charset=utf-8，页面声明 lang="zh-CN"。在赛事名称、参赛备注、赛事介绍等字段中录入中文、'
           '英文、数字与 emoji 混合内容后再读取，均能原样显示，未出现乱码。'
           '暗色主题方面，切换后全站色彩联动，刷新页面后主题偏好通过 localStorage 保持。'
           '测试中发现并修复的问题汇总如表 13 所示。')
    r.table(['序号', '问题描述', '原因分析', '修复方式'],
            [['1', '赛事详情接口返回 500', '查询语句的别名在相关子查询中不可引用（跨数据库兼容性差异）',
              '改为 LEFT JOIN + GROUP BY 的等价写法'],
             ['2', '重复学号注册返回 500 而非友好提示', '未捕获数据库唯一约束冲突异常',
              '在注册逻辑中捕获 23505 错误码并转换为 409 提示'],
             ['3', '审核通过后仍可超额', '审核阶段未复核名额',
              '通过前再次统计已通过人数，超限则拒绝'],
             ['4', '窄屏下后台侧边栏遮挡内容', '侧边栏未做断点处理',
              '1024px 以下改为抽屉式导航并加遮罩'],
             ['5', '手机上状态徽章换行挤压', '徽章未设置 nowrap',
              '为徽章增加 white-space: nowrap'],
             ['6', '成绩概览接口返回 500', '聚合查询中使用了相关子查询与 COUNT(DISTINCT CASE)',
              '改为两个预聚合派生表 LEFT JOIN，标准 SQL 且性能更好'],
             ['7', '自动化测试中途大量 401', '测试脚本高频登录触发登录限流（说明防护生效）',
              '限流阈值改为环境变量可配，测试环境单独放宽'],
             ['8', '学生成绩、通知接口偶发 401', '测试用例之间共用 Cookie 会话互相覆盖',
              '为每个测试段落签发独立客户端会话']],
            widths=[1.2, 4.4, 5.2, 4.8],
            caption='测试中发现的问题与修复记录')


# ============================================================
# 第 7 章 结束语
# ============================================================
def ch7(r):
    r.h1('7. 结束语')
    r.body('本次课程项目从需求分析、架构设计、编码实现、测试验证到部署上线，完整走了一遍互联网应用的'
           '工程化开发流程。与课堂上的知识讲解相比，独立完成一个系统让我对若干概念有了更具体的认识。')
    r.body('第一，MVC 不只是“把代码分成三个文件夹”。真正的价值在于依赖方向的收敛：视图层不知道 SQL，'
           '模型层不知道 HTTP，因此当我要把数据库从本地 PostgreSQL 换成 Neon、或者把驱动从 postgres.js '
           '换成 HTTP 驱动时，只需修改 lib/db.js 一个文件，其余代码一行未动。这种“改动影响半径可控”的'
           '感受，是分层的意义所在。')
    r.body('第二，数据一致性必须由数据库兜底。最初我试图用 JavaScript 判断“是否已报名”“名额是否已满”，'
           '在并发测试中出现了同一用户两条报名记录的情况。最终通过 (event_id, user_id) 唯一约束与 '
           'ON CONFLICT DO NOTHING 解决，并在审核环节再次复核名额。这让我理解到：业务规则写在应用层是为了'
           '友好的用户体验，写在数据库层才是为了正确性，两者缺一不可。')
    r.body('第三，安全是每个接口的责任，而不是登录页的责任。项目中我刻意做了三件事：所有 SQL 使用'
           '参数化查询、所有受保护接口在服务端重新校验角色、所有动态文本插入页面前转义。'
           '在自动化测试中用 SQL 注入载荷与 XSS 载荷做了验证，确认这些措施确实生效。')
    r.body('第四，AI 辅助编程显著提升了效率，但不能替代对业务的理解。借助 AI 生成了大量页面结构与'
           '样板代码，但报名名额控制、审核状态机、越权防护这些关键设计仍需要人来判断与验证。'
           '本次项目中 AI 生成的初版有一次金额名超额问题，正是通过我编写的测试用例才被发现——'
           '这说明测试用例本身也是重要的设计产物。')
    r.body('在初版的基础上，本项目又在 v1.1 中补齐了两块关键能力：一是成绩录入与排名，'
           '通过“每次变更后全量重算名次”的策略实现了并列不跳号的名次计算与冠亚季军自动颁发；'
           '二是邮件通知，把报名审核结果与成绩公布通过站内通知与邮件双通道送达，'
           '并以“站内必达、邮件尽力而为”的解耦设计保证了演示环境下的可用性。'
           '这两块功能的实现让我体会到：业务功能之外的“非功能设计”（可降级、可观测、可重发）'
           '往往比功能本身更能决定一个系统是否好用。')
    r.body('系统目前仍有不足：一是缺少报名费在线支付，收费类赛事仍需线下处理；二是暂无证书生成与'
           '成绩导出功能，赛事结束后管理员只能手工整理；三是缺少压力测试数据，尚未验证数千并发下的表现。'
           '后续计划引入 Vercel Cron 定时任务做报名截止提醒，并补充成绩单导出与电子证书生成，'
           '使系统更贴近真实赛事运营场景。')
    r.body('总的来说，这次项目让我把 HTML/CSS/JavaScript、数据库设计、接口设计、安全防护与'
           '云平台部署串联成了一个完整的能力闭环，也为今后参与更复杂的企业级项目打下了基础。')


# ============================================================
# 附录：人工操作清单
# ============================================================
def appendix(r):
    r.h1('附录 A  人工操作清单（复现手册）')
    r.body('本附录用于说明将本项目从零部署到 Vercel 并完成验收所需的人工操作，按顺序执行即可复现。')
    r.h2('A.1 环境准备')
    for t in [
        '1）注册并登录 GitHub 账号，用于托管代码仓库；',
        '2）注册并登录 Vercel 账号（推荐使用 GitHub 账号登录，便于仓库授权）；',
        '3）本地安装 Node.js 20 以上版本，命令行执行 node -v 确认；',
        '4）本地安装 Git，并配置用户名与邮箱：git config --global user.name / user.email。',
    ]:
        r.bullet(t)
    r.h2('A.2 创建 Vercel 项目与数据库')
    for t in [
        '1）在 Vercel 控制台新建项目，选择 HTML starter 模板，命名为 sports-event-system；',
        '2）进入项目的 Storage 页签，点击 Create Database，选择 Neon（Postgres），区域选择默认；',
        '3）创建完成后，在 Storage 页面复制环境变量，Vercel 会自动将其注入项目（变量名为 DATABASE_URL）；',
        '4）在 Settings → Environment Variables 中确认 DATABASE_URL 已存在，并额外添加 JWT_SECRET'
        '（任意长随机字符串），用于签发登录令牌；',
        '5）在 Settings → Deployment Protection 中选择 None，关闭部署保护，否则外部无法访问。',
    ]:
        r.bullet(t)
    r.h2('A.3 本地开发与调试')
    for t in [
        '1）克隆仓库到本地：git clone <仓库地址>，进入目录后执行 npm install；',
        '2）新建 .env.local 文件，写入 DATABASE_URL=…（可从 Vercel 复制）；',
        '3）执行 npm run dev 启动本地服务器，访问 http://127.0.0.1:3000；',
        '4）首次启动会自动建表并灌入演示数据，控制台会打印“已建表并灌入演示数据”；',
        '5）如需重置数据，以管理员身份访问 POST /api/setup?action=reset&force=1。',
    ]:
        r.bullet(t)
    r.h2('A.4 部署与验收')
    for t in [
        '1）将代码提交到 GitHub 的 main 分支：git add -A && git commit -m "feat: 完成赛事报名系统" && git push；',
        '2）Vercel 会自动开始构建，约 1 分钟完成，构建日志可在 Deployments 中查看；',
        '3）部署完成后打开分配的域名，首页应显示赛事列表；',
        '4）使用 admin / admin 登录，应进入数据看板；使用 20240001 / 123456 登录，应进入学生首页；',
        '5）逐项验收：新建赛事 → 发布 → 学生报名 → 管理员审核 → 学生查看结果 → 撤销报名；',
        '6）执行 npm test（需本地服务已启动）运行 48 项接口测试，确认全部通过。',
    ]:
        r.bullet(t)
    r.h2('A.5 配置邮件通知（可选）')
    r.body('不配置邮件服务时，系统自动进入演示模式：审核与成绩通知仍会写入通知中心，只是不真实投递。'
           '若希望课堂演示时真的收到邮件，可按以下任一方式配置，配置完成后在 Vercel 中重新部署即可生效。')
    for t in [
        '方式一（推荐，Resend）：注册 resend.com 并创建 API Key；在 Vercel 环境变量中添加 '
        'RESEND_API_KEY 与 MAIL_FROM（如 "赛事系统 <onboarding@resend.dev>"），重新部署即可。',
        '方式二（QQ / 163 邮箱 SMTP）：在邮箱设置中开启 SMTP 服务并获取授权码；'
        '添加环境变量 SMTP_HOST（如 smtp.qq.com）、SMTP_PORT（465）、SMTP_USER、SMTP_PASS（授权码）'
        '与 MAIL_FROM，重新部署后即可发信。',
        '验证方式：以管理员身份进入「通知与邮件」页，页面顶部会显示当前邮件通道与“运行正常 / 演示模式”状态；'
        '执行一次报名审核后，即可在该页看到“已发送”记录。',
    ]:
        r.bullet(t)

    r.h2('A.6 演示账号一览')
    r.table(['账号', '密码', '角色', '可用功能'],
            [['admin', 'admin', '赛事管理员', '数据看板、赛事管理、报名审核、用户管理'],
             ['20240001', '123456', '学生', '报名、撤销报名、查看我的报名'],
             ['20240002 ~ 20240006', '123456', '学生', '同上（预置了不同状态的报名记录）']],
            widths=[4.0, 2.4, 3.0, 6.2],
            caption='演示账号')


# ============================================================
# 主流程
# ============================================================
def main():
    r = Report()
    build_cover(r)

    # 先收集目录条目：正文构建时记录
    body_parts = []
    for fn in (ch1, ch2, ch3, ch4, ch5, ch6, ch7, appendix):
        fn(r)

    # 在封面之后插入目录：重建文档太复杂，改为先在正文前留占位，再用 XML 移动
    build_toc(r, r.toc_entries)
    # 把目录段落从文末移到封面之后（正文第一段之前）
    body = r.doc.element.body
    children = list(body)
    # 找到第一个 Heading（"1. 任务描述"）的位置
    first_h1_idx = None
    for i, ch in enumerate(children):
        if ch.tag.endswith('}p'):
            texts = ''.join(t.text or '' for t in ch.iter(qn('w:t')))
            if texts.startswith('1. 任务描述'):
                first_h1_idx = i
                break
    # 目录段落为从 "目  录" 开始到 first_h1_idx 之前的最后 N 段
    toc_start = None
    for i in range(first_h1_idx - 1, -1, -1):
        ch = children[i]
        if ch.tag.endswith('}p'):
            texts = ''.join(t.text or '' for t in ch.iter(qn('w:t')))
            if texts.strip() == '目  录':
                toc_start = i
                break
    if toc_start is not None:
        toc_nodes = children[toc_start:first_h1_idx]
        for node in toc_nodes:
            body.remove(node)
        anchor = None
        for i, ch in enumerate(list(body)):
            if ch.tag.endswith('}p'):
                texts = ''.join(t.text or '' for t in ch.iter(qn('w:t')))
                if texts.startswith('1. 任务描述'):
                    anchor = ch
                    break
        for node in toc_nodes:
            if anchor is not None:
                anchor.addprevious(node)

    # 页脚页码
    sec = r.doc.sections[0]
    footer_p = sec.footer.paragraphs[0] if sec.footer.paragraphs else sec.footer.add_paragraph()
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer_p.add_run()
    set_run_font(run, TIMES, 9)
    fld1 = OxmlElement('w:fldChar'); fld1.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText'); instr.set(qn('xml:space'), 'preserve'); instr.text = ' PAGE '
    fld2 = OxmlElement('w:fldChar'); fld2.set(qn('w:fldCharType'), 'end')
    run._r.append(fld1); run._r.append(instr); run._r.append(fld2)

    r.doc.save(OUT)
    print('已生成:', OUT)


if __name__ == '__main__':
    main()
