# -*- coding: utf-8 -*-
"""
build_report_full.py —— 生成完整版《互联网应用开发技术项目报告》

严格遵循模板结构（1~7 章），并在第 6 章后增加「系统部署与运维实践」章节，
记录从 Vercel 到 Netlify 的完整部署过程与 13 个问题的排查记录。

版式规范（来自模板）：
  · 正文  宋体 五号(10.5pt)  行间距 固定值 18 磅
  · 一级标题 14pt 加粗、二级标题 12pt 加粗
  · 图片居中 + 图题；表题居中 + 表格
"""
import os
import datetime as dt

from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)
FIG = os.path.join(BASE, 'figures')
SHOT = os.path.join(BASE, 'screenshots')
TPL = os.path.join(ROOT, 'templates', 'report-template.docx')
OUT = os.path.join(ROOT, '互联网应用开发技术项目报告-赛事报名管理系统-完整版.docx')

SONG = '宋体'
HEI = '黑体'
TIMES = 'Times New Roman'
SITE = 'https://sports-event-system.netlify.app'


def border_table(table, sz=6, color='A6ADBA'):
    tblPr = table._tbl.tblPr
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
    tbl = table._tbl
    tblPr = tbl.tblPr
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
    grid = tbl.tblGrid
    if grid is not None:
        tbl.remove(grid)
    grid = OxmlElement('w:tblGrid')
    for w in widths_cm:
        gc = OxmlElement('w:gridCol')
        gc.set(qn('w:w'), str(int(w * 567)))
        grid.append(gc)
    tblPr.addnext(grid)
    for row in table.rows:
        for i, w in enumerate(widths_cm):
            if i >= len(row.cells):
                continue
            tcPr = row.cells[i]._tc.get_or_add_tcPr()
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
        body = self.doc.element.body
        for child in list(body):
            if child.tag.endswith('sectPr'):
                continue
            body.remove(child)
        self.fig_no = 0
        self.tab_no = 0
        self.toc_entries = []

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
        return self.p(text, indent=True, **kw)

    def h1(self, text):
        para = self.doc.add_paragraph()
        fmt_para(para, align=WD_ALIGN_PARAGRAPH.LEFT, line=None, before=12, after=6, exact=False)
        para.paragraph_format.line_spacing = 1.5
        run = para.add_run(text)
        set_run_font(run, HEI, 14, bold=False)
        pPr = para._p.get_or_add_pPr()
        outline = OxmlElement('w:outlineLvl')
        outline.set(qn('w:val'), '0')
        pPr.append(outline)
        self.toc_entries.append((1, text))
        return para

    def h2(self, text):
        para = self.doc.add_paragraph()
        fmt_para(para, align=WD_ALIGN_PARAGRAPH.LEFT, line=None, before=9, after=4, exact=False)
        run = para.add_run(text)
        set_run_font(run, HEI, 12, bold=True)
        pPr = para._p.get_or_add_pPr()
        outline = OxmlElement('w:outlineLvl')
        outline.set(qn('w:val'), '1')
        pPr.append(outline)
        self.toc_entries.append((2, text))
        return para

    def h3(self, text):
        para = self.doc.add_paragraph()
        fmt_para(para, align=WD_ALIGN_PARAGRAPH.LEFT, line=None, before=6, after=3, exact=False)
        run = para.add_run(text)
        set_run_font(run, HEI, 10.5, bold=True)
        self.toc_entries.append((3, text))
        return para

    def figure(self, path, caption, width_cm=14.6):
        if not os.path.exists(path):
            self.p(f'[缺图：{os.path.basename(path)}]', indent=False, align=WD_ALIGN_PARAGRAPH.CENTER)
            return
        para = self.doc.add_paragraph()
        fmt_para(para, align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=6, after=2, exact=False)
        run = para.add_run()
        run.add_picture(path, width=Cm(width_cm))
        self.fig_no += 1
        cap = self.doc.add_paragraph()
        fmt_para(cap, align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=0, after=8, exact=False)
        r = cap.add_run(f'图 {self.fig_no}  {caption}')
        set_run_font(r, SONG, 9)

    def table(self, headers, rows, widths=None, caption=None, font_size=9):
        if widths:
            total = sum(widths)
            widths = [w * 15.6 / total for w in widths]
        if caption:
            self.tab_no += 1
            cap = self.doc.add_paragraph()
            fmt_para(cap, align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=6, after=2, exact=False)
            r = cap.add_run(f'表 {self.tab_no}  {caption}')
            set_run_font(r, SONG, 9)
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        border_table(t)
        hdr = t.rows[0].cells
        for i, h in enumerate(headers):
            hdr[i].text = ''
            p = hdr[i].paragraphs[0]
            fmt_para(p, align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=1, after=1, exact=False)
            r = p.add_run(h)
            set_run_font(r, HEI, font_size, bold=True)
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
                fmt_para(p, align=WD_ALIGN_PARAGRAPH.CENTER if i == 0 else WD_ALIGN_PARAGRAPH.LEFT,
                         line=None, before=1, after=1, exact=False)
                p.paragraph_format.line_spacing = 1.05
                r = p.add_run(str(val) if val is not None else '')
                set_run_font(r, SONG, font_size)
        if widths:
            set_col_widths(t, widths)
        sp = self.doc.add_paragraph()
        fmt_para(sp, line=None, before=0, after=4, exact=False)
        return t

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
        fmt_para(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_indent=0, line=18, before=0, after=0)
        p.paragraph_format.left_indent = Pt(21 + level * 21)
        r = p.add_run(text)
        set_run_font(r, SONG, 10.5, bold=False)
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
    run = p.add_run('——校园赛事报名管理系统')
    set_run_font(run, '微软雅黑', 22, bold=True, color=RGBColor(0x1F, 0x6F, 0xEB))

    for _ in range(2):
        p = doc.add_paragraph()
        fmt_para(p, line=None, exact=False)

    p = doc.add_paragraph()
    fmt_para(p, align=WD_ALIGN_PARAGRAPH.CENTER, line=None, exact=False)
    run = p.add_run(f'在线演示：{SITE}')
    set_run_font(run, '微软雅黑', 12, color=RGBColor(0x5A, 0x64, 0x79))

    for _ in range(4):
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


def build_toc(r, entries):
    doc = r.doc
    p = doc.add_paragraph()
    fmt_para(p, align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=6, after=18, exact=False)
    run = p.add_run('目  录')
    set_run_font(run, SONG, 16, bold=True)

    pages = {}
    cur = 2
    last_h1 = None
    for lvl, text in entries:
        if lvl == 1:
            pages[text] = cur
            last_h1 = text
            cur += 2
        else:
            pages[text] = pages.get(last_h1, cur)
    for lvl, text in entries:
        para = doc.add_paragraph()
        fmt_para(para, align=WD_ALIGN_PARAGRAPH.LEFT, line=None, before=1, after=1, exact=False)
        para.paragraph_format.left_indent = Pt((lvl - 1) * 18)
        tabs = para.paragraph_format.tab_stops
        tabs.add_tab_stop(Cm(15.6), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        run = para.add_run(text)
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
           '“校园赛事报名管理系统”作为项目主题，实现从赛事发布、学生报名、审核管理、成绩录入到数据统计'
           '的业务闭环。')
    r.body('对照课程任务要求，本项目需要满足以下七项具体指标：')
    items = [
        '1）设计并完成一个具备完整业务闭环的 Web 应用程序，前端采用 HTML、CSS、JavaScript 组织页面，'
        '后端采用 Serverless Functions 提供接口；',
        '2）必须实现对业务主数据的“增、删、改、查”：本系统的主数据为“赛事（events）”与“报名记录'
        '（registrations）”，管理员可对赛事进行完整增删改查，对学生提交的报名进行审核、驳回与删除，'
        '并对注册学生账号进行禁用、重置密码与删除；',
        '3）数据库使用云端 PostgreSQL（Neon），应用部署在 Serverless 平台（最终落地为 Netlify），'
        '数据库连接串通过环境变量注入，首次访问自动完成建表与初始化；',
        '4）系统必须正确处理中文，页面与数据库全链路使用 UTF-8 编码，不出现任何乱码；',
        '5）要求具备人性化的用户界面设计，统一设计规范、移动优先响应式布局、支持亮/暗主题切换；',
        '6）系统应具备必要的安全性：密码加密存储、身份认证与会话管理、接口级权限校验、'
        '防 SQL 注入与防 XSS 攻击；',
        '7）系统必须真实部署上线，可被外部访问并演示完整业务流程。',
    ]
    for it in items:
        r.bullet(it)
    r.p()
    r.body('与课程示例“学生信息管理系统”相比，本主题的差异化价值在于：报名业务天然带有“名额上限”'
           '“报名时间窗口”“审核状态流转”三类约束，因此除了常规的增删改查，还必须在服务端实现并发'
           '安全的名额控制与状态机的合法性校验。此外，本项目在部署阶段遇到了多个 Serverless 平台的'
           '典型问题，排查与解决过程在第 7 章单独记录，这是纯本地开发无法获得的工程经验。')


# ============================================================
# 第 2 章 需求分析
# ============================================================
def ch2(r):
    r.h1('2. 系统需求分析及总体技术解决方案')
    r.h2('2.1 系统需求分析')
    r.h3('2.1.1 角色与权限分析')
    r.body('系统面向两类使用者：参赛学生与赛事管理员。二者在功能与数据可见范围上有严格区分，'
           '游客（未登录用户）也可以浏览已发布的赛事信息。角色与权限划分如表 1 所示。')
    r.table(['角色', '身份标识', '核心权限', '数据可见范围', '默认账号'],
            [['游客', '未登录', '浏览赛事列表、查看赛事详情与公告', '仅已发布赛事', '—'],
             ['参赛学生', 'role = student', '注册登录、提交报名、撤销报名、查看本人报名与成绩、维护个人资料',
              '仅本人的报名与成绩', '20240001 / 123456'],
             ['赛事管理员', 'role = admin', '赛事增删改查、发布下架、报名审核、成绩录入、用户管理、数据看板',
              '全部数据', 'admin / admin']],
            widths=[2.2, 2.6, 6.0, 2.8, 3.0],
            caption='系统角色与权限划分')

    r.h3('2.1.2 功能需求分析')
    r.body('根据业务流程，系统功能可划分为认证、赛事、报名、成绩、通知、用户、统计七个模块，'
           '各模块的具体功能点如表 2 所示。')
    r.table(['模块', '编号', '功能点', '说明', '角色'],
            [['认证', 'F01', '学生注册', '用户名唯一、学号唯一、邮箱格式校验', '游客'],
             ['', 'F02', '登录 / 登出', '签发 JWT 并写入 HttpOnly Cookie，8 小时有效', '全部'],
             ['赛事', 'F03', '赛事列表与检索', '关键词搜索、分类筛选、只看报名中、分页', '全部'],
             ['', 'F04', '赛事详情', '名额进度、报名倒计时、当前用户报名状态', '全部'],
             ['', 'F05', '新增 / 修改赛事', '全字段服务端校验，含时间先后顺序校验', '管理员'],
             ['', 'F06', '删除赛事', '已有通过审核报名时禁止删除', '管理员'],
             ['', 'F07', '发布 / 下架', '草稿 → 已发布 → 已结束的状态切换', '管理员'],
             ['报名', 'F08', '提交报名', '校验发布状态、报名截止、名额上限、重复报名', '学生'],
             ['', 'F09', '撤销报名', '仅限本人，且报名尚未截止', '学生'],
             ['', 'F10', '我的报名', '按状态筛选、查看审核意见、被驳回后可重新报名', '学生'],
             ['', 'F11', '报名审核', '通过 / 驳回（驳回必须填写意见）', '管理员'],
             ['', 'F12', '批量审核', '多选后批量处理，名额不足者自动跳过', '管理员'],
             ['成绩', 'F13', '成绩录入', '为审核通过的参赛者录入成绩，自动重算名次', '管理员'],
             ['', 'F14', '成绩公示', '赛事成绩单、领奖台、奖牌榜 TOP10', '全部'],
             ['', 'F15', '我的成绩', '个人成绩、名次、击败比例与奖项', '学生'],
             ['', 'F16', '公布成绩', '一键公布并向全部参赛者推送通知', '管理员'],
             ['通知', 'F17', '站内通知中心', '消息列表、未读角标、标记已读', '学生'],
             ['', 'F18', '邮件通知', '审核结果与成绩公布自动发信，支持重发', '系统'],
             ['用户', 'F19', '个人资料与改密', '资料维护、原密码校验', '学生'],
             ['', 'F20', '学生账号管理', '搜索、启用禁用、重置密码、删除', '管理员'],
             ['统计', 'F21', '数据看板', '总量统计、分类分布、热度 TOP5、待审核清单', '管理员'],
             ['', 'F22', '操作日志', '记录登录、增删改、审核等关键操作', '管理员']],
            widths=[1.6, 1.4, 3.4, 7.4, 1.4],
            caption='系统功能需求清单')

    r.h3('2.1.3 非功能需求分析')
    for t in [
        '（1）安全性。密码采用 bcrypt（cost = 10）单向哈希存储，数据库中不保存任何明文；登录凭证使用 '
        'HS256 签名的 JWT，写入 HttpOnly + SameSite=Lax + Secure 的 Cookie，前端脚本无法读取；'
        '所有数据库访问均使用参数化查询，杜绝 SQL 注入；每个受保护接口都在服务端重新查询用户角色，'
        '不信任前端传入的 role 字段，防止越权；登录接口设置基于 IP 的频率限制。',
        '（2）可用性。界面遵循统一的视觉规范，操作路径不超过三级；所有异步操作均有加载态、成功提示与'
        '失败原因；危险操作（删除、禁用）均二次确认；表单在提交前做前端校验，服务端再做一次完整校验。',
        '（3）兼容性与响应式。采用移动优先的响应式设计，在 390px 手机、768px 平板与 1440px 桌面三种'
        '宽度下均有对应布局，管理后台在窄屏下将侧边栏折叠为抽屉。',
        '（4）可维护性。代码按视图层、控制层、模型层分层组织，SQL 集中在模型层；数据库建表脚本幂等，'
        '可反复执行；项目附带 269 项自动化测试，覆盖主流程、数据一致性、边界情况与打包兼容性。',
        '（5）统一编码。数据库、HTTP 响应头、页面声明三处均使用 UTF-8，中文全链路无转码损失。',
    ]:
        r.body(t)

    r.h3('2.1.4 界面需求分析')
    r.body('系统共包含 16 个页面：面向公众的赛事列表首页、赛事详情页、成绩公示页、关于页；'
           '面向学生的登录页、注册页、我的报名页、我的成绩页、通知中心页、个人中心页；'
           '面向管理员的 6 个后台页面（数据看板、赛事管理、报名审核、成绩管理、用户管理、通知与邮件）。'
           '界面设计遵循以下原则：① 以卡片承载信息单元，赛事卡片的封面、标题、分类标签、地点时间、'
           '名额进度条一屏可读；② 状态使用统一的色彩语义（待审核=橙色、已通过=绿色、已驳回=红色、'
           '已取消=灰色）；③ 管理后台采用“左侧导航 + 顶部栏 + 内容区”的经典布局，移动端自动折叠为抽屉。')

    r.h3('2.1.5 系统业务流程')
    r.body('系统的核心业务是“报名”，围绕它展开的完整流程为：管理员创建赛事并发布 → 学生在赛事详情页'
           '提交报名 → 报名记录进入待审核队列 → 管理员逐条或批量审核 → 审核结果通过站内通知与邮件'
           '反馈给学生 → 比赛结束后管理员录入成绩、系统自动计算名次 → 管理员公布成绩并向参赛者推送通知。'
           '系统的功能边界与角色参与关系如图 1 所示。')
    r.figure(os.path.join(FIG, 'fig2-usecase.png'), '系统用例图', 15.2)

    r.h2('2.2 技术解决方案')
    r.h3('2.2.1 总体架构设计')
    r.body('系统整体采用经典的 MVC 设计模式，同时结合 Serverless 部署形态做适配：视图层（View）为'
           '静态页面，部署在 CDN 节点；控制层（Controller）为 `/api` 目录下的 8 个控制器，'
           '每个承担一个资源域的接口职责；模型层（Model）由 DAO 对象、鉴权、校验、统一响应等'
           '公共模块组成。三层之间单向依赖，视图层只通过 HTTP 接口访问控制层，控制层只通过'
           '模型层访问数据库，模型层不感知 HTTP 细节。总体架构如图 2 所示。')
    r.figure(os.path.join(FIG, 'fig1-architecture.png'), '系统总体架构图', 15.4)

    r.h3('2.2.2 技术选型说明')
    r.table(['层次', '技术选型', '选择理由'],
            [['视图层', 'HTML5 + CSS3 + 原生 JavaScript（ES2020）',
              '课程要求的技术栈，无构建步骤、加载快；用原生 fetch 调用接口，便于展示对 HTTP 与 DOM 的掌握'],
             ['控制层', 'Serverless Functions（Netlify Functions v2）',
              '无需自建服务器，按调用计费；与前端同域部署，天然规避 CORS 问题'],
             ['模型层', '@neondatabase/serverless + postgres.js',
              'Neon 的 HTTP 驱动专为 Serverless 设计，规避连接池耗尽；本地开发可切换到 postgres.js'],
             ['数据库', 'Neon Serverless PostgreSQL 18',
              '支持 CHECK / UNIQUE 约束与事务，可用于业务级数据校验；免费额度充足'],
             ['认证', 'bcryptjs + jose（JWT）', 'bcrypt 为业界密码哈希标准；jose 是符合 RFC 7519 的现代 JWT 实现'],
             ['邮件', 'Resend / 原生 SMTP 客户端', '双通道设计，未配置时自动降级为仅站内通知'],
             ['部署', 'Netlify（GitHub 自动构建）', '推送即自动部署，免费额度宽松，内置 Netlify DB（底层即 Neon）']],
            widths=[2.2, 5.2, 7.0],
            caption='技术选型与理由')

    r.h3('2.2.3 关于“无传统后端”的 MVC 落地方式')
    r.body('课程示例指出“后端全部基于云数据库实现”，其本质是使用 Serverless Functions 充当应用服务器。'
           '本项目严格遵循这一形态：没有常驻的 Express/Koa 进程，每个 `/api/*.js` 文件都是一个独立的'
           '无状态函数。为了在这种形态下仍然保持 MVC 的清晰边界，本项目做了两点工程化处理：'
           '一是用 `withHandler` 高阶函数统一包装控制器，集中处理方法白名单、异常转换与 JSON 响应；'
           '二是把全部 SQL 收敛到 `lib/models.js` 的 DAO 对象中，控制器只调用语义化方法，'
           '做到“换数据库不改控制器”。')


# ============================================================
# 第 3 章 进度计划与经费预算
# ============================================================
def ch3(r):
    r.h1('3. 进度计划与经费预算')
    r.h2('3.1 进度计划')
    r.body('项目按“需求 → 设计 → 开发 → 联调 → 测试 → 部署 → 文档”七个阶段推进，累计 10 个工作日。'
           '其中部署阶段因平台层面的问题排查耗时超出预期，详细记录见第 7 章。进度安排如表 4 所示，'
           '甘特图见图 3。')
    r.table(['阶段', '主要工作', '产出物', '工期', '前置依赖'],
            [['需求分析', '确定主题、梳理角色与功能点、编写需求清单', '需求规格说明', '2 天', '—'],
             ['系统设计', '架构设计、ER 建模、接口契约设计、表结构设计', 'ER 图、接口文档、建表 SQL', '2 天', '需求分析'],
             ['页面开发', '16 个页面与统一组件（徽章 / 弹窗 / 提示 / 分页）', 'public 目录全部页面', '3 天', '系统设计'],
             ['接口开发', '8 个控制器 + 6 个模型对象 + 鉴权与校验中间件', '/api 与 /lib 目录', '3 天', '系统设计'],
             ['联调与修复', '前后端接口联调、边界条件修正', '可运行的系统', '1 天', '页面 + 接口'],
             ['系统测试', '269 项自动化测试 + 界面与响应式验证', '测试报告', '1 天', '联调'],
             ['部署上线', 'Netlify 部署、环境变量配置、问题排查', '公网访问地址', '2 天', '测试'],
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
             ['', '测试与部署', '3 人日', '200 元/人日', '600 元', '含线上问题排查'],
             ['', '文档撰写', '1 人日', '200 元/人日', '200 元', '项目报告'],
             ['云资源', 'Netlify Free 计划', '100 GB 带宽 / 125k 函数调用', '免费', '0 元', '课程项目在免费额度内'],
             ['', 'Neon Free 计划', '0.5 GB 存储 / 191 计算小时', '免费', '0 元', '数据量远低于上限'],
             ['工具', 'AI 编程助手', '按课程提供额度', '免费（课程授权）', '0 元', '用于生成与审查代码'],
             ['合计', '—', '—', '—', '2 800 元', '现金支出为 0']],
            widths=[2.0, 3.6, 4.0, 2.4, 2.0, 3.2],
            caption='项目经费预算')

    r.h2('3.3 成本构成分析与经济决策')
    r.body('从工程经济角度看，本项目的成本结构呈现“人力占绝对主导、云资源近乎零边际成本”的特征：'
           '人力成本占 100%，而云资源与工具成本为 0。这决定了项目优化的方向应当是压缩开发工时，'
           '而非压缩云开销。')
    r.body('在技术决策上，本项目作了三项权衡：① 选择 Serverless + 托管数据库而非自建服务器，'
           '虽然牺牲了对运行时的控制权，但免去了服务器运维、SSL 证书与容量规划的隐性人力成本；'
           '② 视图层使用原生 JavaScript 而不引入 Vue/React 框架，省去了构建工具链的学习与维护时间；'
           '③ 数据库约束（UNIQUE、CHECK）承担了本应由后端代码完成的部分校验，减少了代码量，'
           '也降低了并发场景下的缺陷率——缺陷发现得越晚，修复成本越高，这是软件工程中典型的'
           '“缺陷成本递增”规律。')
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
    r.table(['目录 / 文件', '层次', '职责说明'],
            [['public/pages/*.html', 'View', '16 个页面，纯静态 HTML，通过 fetch 调用接口'],
             ['public/css/style.css', 'View', '设计令牌、基础组件（按钮 / 输入框 / 徽章 / 弹窗 / 分页）'],
             ['public/css/pages.css', 'View', '页面级布局（Hero、卡片网格、后台骨架、响应式断点）'],
             ['public/css/results.css', 'View', '成绩、通知中心等新增页面的专用样式'],
             ['public/js/app.js', 'View', '公共脚本：Api 封装、Fmt 格式化、toast、modal、Session、Notify'],
             ['public/_redirects', 'Router', 'Netlify 路由规则：/api/* 转发到函数，页面路径美化'],
             ['api/auth.js', 'Controller', '登录、注册、登出、获取当前用户'],
             ['api/events.js', 'Controller', '赛事列表、详情、增删改、发布下架、分类统计'],
             ['api/registrations.js', 'Controller', '报名列表、提交、撤销、审核、批量审核、删除'],
             ['api/results.js', 'Controller', '成绩录入、成绩榜、奖牌榜、公布成绩'],
             ['api/notifications.js', 'Controller', '通知列表、已读标记、邮件记录、重发'],
             ['api/users.js', 'Controller', '用户列表、启用禁用、重置密码、改资料、改密码'],
             ['api/stats.js', 'Controller', '管理端统计、公开统计、操作日志'],
             ['api/setup.js', 'Controller', '健康检查、建表与初始化（幂等）'],
             ['lib/db.js', 'Model', '数据库驱动适配（Neon HTTP / postgres.js / pg-mem）与查询接口'],
             ['lib/models.js', 'Model', '6 个 DAO 对象，集中存放全部 SQL'],
             ['lib/results.js', 'Model', '成绩重算名次、成绩榜与奖牌榜查询'],
             ['lib/notify.js', 'Model', '站内通知 + 邮件发送的业务封装与文案模板'],
             ['lib/mailer.js', 'Model', '邮件通道（Resend / SMTP / 演示模式）与 HTML 模板'],
             ['lib/auth.js', 'Model', 'bcrypt 哈希、JWT 签发校验、Cookie 构造、登录限流'],
             ['lib/validate.js', 'Model', '参数校验函数与 XSS 转义'],
             ['lib/http.js', 'Model', 'withHandler 统一响应封装与 ApiError 异常体系'],
             ['lib/schema.sql', 'Model', '建表脚本（幂等），含约束、索引与注释'],
             ['lib/schema.sql.js', 'Model', '建表脚本的 JS 模块形式（供 Serverless 打包携带）'],
             ['lib/seed.js', 'Model', '演示数据初始化（10 场赛事、成绩、通知）'],
             ['netlify/functions/api.js', 'Adapter', 'Netlify Functions 入口，把 Web Request 转为 Node req/res'],
             ['scripts/*.mjs', 'Tooling', '本地服务器、初始化、自动化测试、构建自检']],
            widths=[4.8, 1.9, 7.5],
            caption='系统目录结构与层次职责')

    r.h2('4.2 数据库设计')
    r.h3('4.2.1 概念模型（ER 模型）')
    r.body('系统共设计 9 张表：用户表、（赛事）分类表、赛事表、报名表、成绩表、通知表、公告表、'
           '操作日志表与系统元信息表。其中用户表与赛事表是两类主数据，报名表是二者的关联实体并承担'
           '业务状态，成绩表以报名为前提，通知表承载消息与邮件投递状态。实体之间的关系如图 4 所示。')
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
            widths=[4.4, 3.2, 3.8, 4.2],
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
             ['score_order', "VARCHAR(6)", "DEFAULT 'asc'", '成绩方向：asc 计时类 / desc 得分类'],
             ['description', 'TEXT', '', '赛事介绍 / 竞赛规程'],
             ['level', 'VARCHAR(20)', '', '校级 / 院级 / 市级'],
             ['status', 'VARCHAR(10)', "CHECK ('draft','published','closed')", '草稿 / 已发布 / 已结束'],
             ['created_by', 'INTEGER', 'FK → users', '创建者'],
             ['created_at / updated_at', 'TIMESTAMPTZ', 'DEFAULT NOW()', '时间戳']],
            widths=[4.2, 3.0, 4.6, 3.8],
            caption='赛事表（events）字段')

    r.body('报名表（registrations）是业务核心表，同时承载报名信息与审核状态，(event_id, user_id) 上的'
           '唯一约束是防止重复报名的关键设计，字段如表 9 所示。')
    r.table(['字段名', '类型', '约束', '说明'],
            [['id', 'SERIAL', 'PK', '主键'],
             ['event_id', 'INTEGER', 'FK → events ON DELETE CASCADE', '报名赛事'],
             ['user_id', 'INTEGER', 'FK → users ON DELETE CASCADE', '报名人'],
             ['real_name', 'VARCHAR(50)', 'NOT NULL', '报名时填写的姓名'],
             ['student_no', 'VARCHAR(20)', 'NOT NULL', '报名时填写的学号'],
             ['class_name / phone', 'VARCHAR', '', '班级与手机号'],
             ['remark', 'TEXT', '', '参赛备注'],
             ['status', 'VARCHAR(12)', "CHECK (pending/approved/rejected/cancelled)", '报名状态'],
             ['review_note', 'TEXT', '', '审核意见（驳回必填）'],
             ['reviewed_by / reviewed_at', '—', 'FK → users', '审核人与审核时间'],
             ['约束', '—', 'UNIQUE (event_id, user_id)', '同一用户不能重复报名同一赛事']],
            widths=[4.2, 2.8, 5.4, 3.6],
            caption='报名表（registrations）字段')

    r.body('成绩表（results）与通知表（notifications）承载了 v1.1 新增的成绩与通知能力，'
           '字段设计如表 10、表 11 所示。')
    r.table(['字段名', '类型', '约束 / 说明'],
            [['id', 'SERIAL', 'PK'],
             ['event_id / user_id', 'INTEGER', 'FK，均级联删除'],
             ['score', 'NUMERIC(10,3)', '数值成绩，用于排序'],
             ['score_text', 'VARCHAR(40)', '展示文本，如 "1:58:30"、"92 分"'],
             ['rank_no', 'INTEGER', '名次，系统自动重算（并列占同名次）'],
             ['award', 'VARCHAR(20)', '冠军 / 亚军 / 季军（前三名自动写入）'],
             ['约束', '—', 'UNIQUE (event_id, user_id)']],
            widths=[3.4, 3.4, 8.8],
            caption='成绩表（results）字段')
    r.table(['字段名', '类型', '约束 / 说明'],
            [['id', 'SERIAL', 'PK'],
             ['user_id', 'INTEGER', 'FK → users'],
             ['type', 'VARCHAR(20)', "CHECK ('review','result','system')"],
             ['title / content', 'VARCHAR / TEXT', '通知标题与正文'],
             ['link', 'VARCHAR(200)', '点击后跳转的站内地址'],
             ['to_email', 'VARCHAR(120)', '收件邮箱，为空则仅站内通知'],
             ['mail_status', 'VARCHAR(12)', "CHECK ('queued','sent','failed','skipped')"],
             ['mail_error / sent_at', '—', '失败原因与发送时间，便于排查与重发'],
             ['is_read', 'SMALLINT', '是否已读，用于未读数角标']],
            widths=[3.4, 3.4, 8.8],
            caption='通知表（notifications）字段')

    r.body('其余三张表为辅助表：categories（分类）、announcements（公告）、audit_logs（操作日志）。'
           '系统在 events.status、events.sign_end、registrations.status、registrations.user_id、'
           'results.event_id、notifications.user_id 等字段上建立了索引，以支撑列表筛选与统计查询。')

    r.h2('4.3 业务状态设计')
    r.body('报名记录的状态机是系统业务规则的集中体现，包含 pending、approved、rejected、cancelled '
           '四种状态及若干合法迁移路径，如图 5 所示。状态的每一次迁移都在服务端做合法性校验：'
           '只有 pending 状态才允许审核，驳回时必须提供审核意见，报名截止后不再允许撤销。')
    r.figure(os.path.join(FIG, 'fig5-state.png'), '报名记录状态机', 15.0)

    r.body('报名提交的核心时序为：前端提交 → 控制器校验赛事状态与截止时间 → 查询是否重复报名 → '
           '写入报名记录 → 生成站内通知。完整的时序关系如图 6 所示。')
    r.figure(os.path.join(FIG, 'fig4-sequence.png'), '参赛者提交报名业务时序图', 15.2)

    r.h2('4.4 接口设计')
    r.body('接口遵循 RESTful 风格设计，以资源为中心，动作通过 HTTP 方法与查询参数表达。'
           '全部接口返回统一结构：成功为 `{ success: true, data: … }`，失败为 '
           '`{ success: false, code, message }`。主要接口如表 12 所示。')
    r.table(['方法', '路径', '权限', '功能'],
            [['POST', '/api/auth?action=login', '公开', '登录并写 Cookie'],
             ['POST', '/api/auth?action=register', '公开', '学生注册'],
             ['GET', '/api/auth?action=me', '公开', '获取当前登录用户'],
             ['GET', '/api/events', '公开', '赛事分页列表（关键词 / 分类 / 只看报名中）'],
             ['GET', '/api/events?action=detail', '公开', '赛事详情 + 我的报名状态'],
             ['GET', '/api/events?action=categories', '公开', '分类列表（数字随筛选联动）'],
             ['POST', '/api/events', '管理员', '新增赛事'],
             ['PUT / PATCH / DELETE', '/api/events?id=', '管理员', '修改 / 发布下架 / 删除'],
             ['GET', '/api/registrations', '登录', '报名列表（学生仅本人）'],
             ['POST', '/api/registrations', '学生', '提交报名'],
             ['PATCH', '/api/registrations?id=&action=cancel', '学生', '撤销报名'],
             ['PATCH', '/api/registrations?id=&action=review', '管理员', '审核（通过 / 驳回）'],
             ['POST', '/api/registrations?action=batch', '管理员', '批量审核'],
             ['GET', '/api/results?action=ranking', '公开', '赛事成绩榜'],
             ['GET', '/api/results?action=medals', '公开', '奖牌榜 TOP10'],
             ['POST', '/api/results', '管理员', '录入 / 修改成绩（自动重算名次）'],
             ['POST', '/api/results?action=publish', '管理员', '公布成绩并推送通知'],
             ['GET / PATCH', '/api/notifications', '登录', '通知列表 / 标记已读'],
             ['GET', '/api/setup?action=status', '公开', '数据库健康诊断'],
             ['POST', '/api/setup?action=init', '公开', '建表与初始化（幂等）']],
            widths=[2.6, 6.6, 1.6, 4.8],
            caption='系统主要接口设计')


# ============================================================
# 第 5 章 系统实现
# ============================================================
def ch5(r):
    r.h1('5. 系统实现')
    r.h2('5.1 实现思路概述')
    r.body('实现过程遵循“数据先行、接口其次、页面最后”的顺序：先完成数据库建表与初始化数据，'
           '保证接口有真实数据可依赖；再实现控制层与模型层，用自动化脚本验证接口正确性；'
           '最后实现视图层。整个过程用一份 269 项的测试脚本作为“契约回归”，每次改动后立即执行。')

    r.h2('5.2 数据访问层的多环境适配')
    r.body('Vercel 与 Netlify 的 Serverless 运行时不支持长连接连接池，若直接使用传统 pg 驱动，'
           '在高并发冷启动场景下会耗尽数据库连接。因此本项目在 `lib/db.js` 中做了驱动适配：'
           '线上使用 Neon 的 HTTP 驱动，本地开发则可切换到 postgres.js 或内存数据库，'
           '三者对外暴露完全相同的 `query(text, params)` 接口。')
    r.code('''// lib/db.js —— 按优先级识别连接串，适配多个平台
const CONN =
  process.env.DATABASE_URL ||          // 通用 / Vercel
  process.env.NETLIFY_DATABASE_URL ||  // Netlify DB 自动注入
  process.env.POSTGRES_URL ||          // 其他集成别名
  '';

if (USE_MEMORY) {
  try {
    const { newDb } = await import('pg-mem');   // 本地离线演示
    memPool = { raw: newDb(), pg: db.adapters.createPg() };
  } catch (e) {
    // 生产环境未安装 pg-mem 时不能让模块崩溃，记录错误后由 query() 抛出明确提示
    initError = `数据库未配置且无法加载内存库：${e.message}`;
  }
} else if (USE_NEON_HTTP) {
  neonSql = neon(CONN);
} else {
  pgPool = postgres(CONN, { max: 5, idle_timeout: 20 });
}

/** 统一的参数化查询入口：所有 SQL 都必须走这里 */
export async function query(text, params = []) {
  if (neonSql) return await neonSql.query(text, params);
  if (memPool) return (await globalThis.__MEM_POOL__.query(text, params)).rows;
  if (pgPool)  return await pgPool.unsafe(text, params);
  throw new Error(initError || '数据库未配置：请设置 DATABASE_URL');
}''', '代码 1  数据访问层的驱动适配')

    r.h2('5.3 控制层的统一封装')
    r.body('每个控制器都被 `withHandler` 包装，后者负责方法白名单校验、异常捕获与统一 JSON 响应。'
           '这样控制器函数内部只需专注于业务逻辑，抛出 `ApiError` 即可得到规范的错误响应。')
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
           'Cookie。所有受保护接口都通过 `requireUser` / `requireAdmin` 在服务端重新查询数据库中的'
           '用户记录，确认账号存在、未被禁用且角色符合要求——不信任任何前端传入的角色信息。')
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
export const requireAdmin = (req) => requireUser(req, 'admin');

/** 判断是否 HTTPS 生产环境，涵盖 Vercel / Netlify / 通用生产环境 */
function isSecureContext() {
  return Boolean(
    process.env.VERCEL || process.env.NETLIFY ||
    process.env.NODE_ENV === 'production'
  );
}''', '代码 3  服务端权限守卫与安全 Cookie')

    r.h2('5.5 报名功能的关键实现')
    r.body('报名是本系统约束最多的功能，需要同时保证：赛事已发布、报名未截止、剩余名额充足、'
           '同一用户不重复报名。前三条在控制器中预先校验以给出友好提示，最后一条依赖数据库的 '
           'UNIQUE 约束在并发场景下兜底。')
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
           '若已达名额上限则拒绝本次通过操作，避免因报名阶段与审核阶段的时间差导致实际参赛人数超载。')

    r.h2('5.6 成绩录入与排名的实现')
    r.body('成绩录入的核心难点在于“名次必须随成绩变化自动重算，且不能出现并列跳号”。'
           '系统采用“存储名次 + 每次变更后全量重算”的策略：按赛事配置的排序方向取出全部成绩，'
           '顺序遍历并在分数变化时递增名次，从而得到 1, 2, 2, 3 这样的并列名次。')
    r.code('''// lib/results.js —— 成绩变更后重算名次（并列不跳号）
export async function recalcRank(eventId) {
  const ev = await queryOne('SELECT score_order FROM events WHERE id = $1', [eventId]);
  const dir = ev?.score_order === 'desc' ? 'DESC' : 'ASC';
  const rows = await query(
    `SELECT id, score FROM results WHERE event_id = $1 ORDER BY score ${dir}, id ASC`, [eventId]);

  let rank = 0, lastScore = null;
  for (let i = 0; i < rows.length; i++) {
    const s = Number(rows[i].score);
    if (lastScore === null || s !== lastScore) rank = i + 1;   // 分数变化才递增
    lastScore = s;
    const award = rank === 1 ? '冠军' : rank === 2 ? '亚军' : rank === 3 ? '季军' : null;
    await query(
      `UPDATE results SET rank_no = $1, award = $2, updated_at = NOW() WHERE id = $3`,
      [rank, award, rows[i].id]);
  }
  return rows.length;
}''', '代码 5  名次自动重算')

    r.h2('5.7 邮件通知的实现')
    r.body('系统在两类业务事件上触发邮件通知：报名审核出结果时，以及管理员公布成绩时。'
           '实现上遵循“站内通知必达、邮件尽力而为”的原则：先写入 notifications 表（状态 queued），'
           '再尝试投递并回写状态，因此即使邮件服务不可用，学生依然能在通知中心看到消息。')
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
}''', '代码 6  邮件三通道自适应')

    r.h2('5.8 视图层的实现')
    r.body('视图层不依赖任何前端框架，而是通过一组可复用的原生组件保证一致性：Api 对象封装 fetch 与'
           '错误处理、toast 实现轻量提示、modal 实现弹窗、renderPager 实现分页、Status 统一定义状态的'
           '文字与颜色。所有动态文本在插入 innerHTML 前都经过 `esc()` 转义，防止存储型 XSS。')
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
};''', '代码 7  视图层的转义与状态组件')

    r.body('样式采用设计令牌（CSS 变量）集中管理色彩、圆角与阴影，切换暗色主题时只需替换 `:root` 下的'
           '一组变量值，全站色彩自动联动。响应式采用移动优先策略，在 640px / 768px / 1024px 三个断点'
           '分别调整卡片列数、表单栅格与后台侧边栏形态。')


# ============================================================
# 第 6 章 系统测试
# ============================================================
def ch6(r):
    r.h1('6. 系统测试')
    r.h2('6.1 测试环境与方法')
    r.body('测试分为四层：① 接口自动化测试，用 Node 脚本模拟带 Cookie 的会话逐项验证；'
           '② 数据一致性检查，验证演示数据是否自洽；③ 边界与异常路径测试；'
           '④ 部署前自测，检查 Serverless 打包兼容性。测试环境如表 13 所示。')
    r.table(['项目', '配置'],
            [['运行环境', 'Node.js 24 + Netlify Functions v2'],
             ['数据库', 'Neon Serverless PostgreSQL 18（线上） / pg-mem（本地）'],
             ['浏览器', 'Chrome 130、Edge 130、Safari 移动端'],
             ['测试方式', 'npm test / test:data / test:edge / test:netlify / test:preflight'],
             ['演示数据', '10 场赛事、14 名学生、10 条报名、21 条成绩']],
            widths=[3.4, 12.2],
            caption='测试环境')

    r.h2('6.2 测试体系与覆盖率')
    r.body('项目共编写五套自动化测试，合计 269 项断言，全部通过。各套件的覆盖范围见表 14。')
    r.table(['套件', '命令', '断言数', '覆盖要点'],
            [['主流程', 'npm test', '86', '认证、权限、赛事 CRUD、报名、用户管理、安全'],
             ['数据一致性', 'npm run test:data', '68', '赛事时间线、成绩与报名对应、奖牌榜、分类计数'],
             ['边界情况', 'npm run test:edge', '31', '非法成绩、越权、分页、XSS、空值'],
             ['Netlify 适配层', 'npm run test:netlify', '22', '请求转发、Cookie 透传、路径安全'],
             ['部署前自测', 'npm run test:preflight', '62', '文件完整性、配置正确性、打包兼容性'],
             ['合计', '—', '269', '通过率 100%']],
            widths=[3.0, 4.6, 1.8, 7.0],
            caption='自动化测试体系')

    r.h2('6.3 功能测试用例与结果')
    r.body('功能测试共设计 24 个用例，覆盖认证、权限、赛事管理、报名业务、成绩与通知、安全性六个方面，'
           '全部用例均通过。主要用例与执行结果如表 15 所示。')
    r.table(['编号', '测试项', '测试步骤 / 输入', '预期结果', '实际'],
            [['TC01', '管理员登录', 'admin / admin', '登录成功，跳转数据看板', '通过'],
             ['TC02', '错误密码', 'admin / 123456', '提示“用户名或密码错误”', '通过'],
             ['TC03', '学生注册', '用户名 testuser01、学号 20249999', '注册成功，可在列表中查到', '通过'],
             ['TC04', '用户名重复注册', '再注册 testuser01', '提示“该用户名已被注册”（409）', '通过'],
             ['TC05', '学号重复注册', '学号 20249999、新用户名', '提示“该学号已被注册”（409）', '通过'],
             ['TC06', '弱密码注册', '密码 123', '提示“密码至少 6 位”', '通过'],
             ['TC07', '未登录访问接口', 'GET /api/registrations', '返回 401', '通过'],
             ['TC08', '学生越权访问后台', '学生 Token 调 GET /api/stats', '返回 403', '通过'],
             ['TC09', '学生创建赛事', '学生 Token 调 POST /api/events', '返回 403', '通过'],
             ['TC10', '草稿赛事可见性', '学生查询赛事列表', '列表中不含草稿状态赛事', '通过'],
             ['TC11', '新增赛事', '填写完整表单并提交', '创建成功，出现在管理列表', '通过'],
             ['TC12', '时间顺序校验', '报名截止早于报名开始', '提示“报名截止时间必须晚于报名开始”', '通过'],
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
            widths=[1.2, 2.8, 4.8, 5.6, 1.2],
            caption='功能测试用例与执行结果')

    r.h2('6.4 成绩与排名测试')
    r.body('成绩模块是 v1.1 新增能力，单独设计了测试用例，重点验证名次计算的正确性。')
    r.table(['编号', '测试项', '输入', '预期结果', '实际'],
            [['TC25', '成绩录入权限', '学生 Token 调用 POST /api/results', '返回 403', '通过'],
             ['TC26', '未报名者录入', '为未报名的用户录入成绩', '提示“该用户没有报名此赛事”', '通过'],
             ['TC27', '降序排序', 'scoreOrder=desc，分数 92/78/85', '92 分排名第一', '通过'],
             ['TC28', '名次连续', '录入 3 条不同分数', '名次为 1,2,3 无跳号', '通过'],
             ['TC29', '奖项自动颁发', '前 3 名', '冠军 / 亚军 / 季军依次写入', '通过'],
             ['TC30', '修改后重算', '把第 3 名改成分数最高', '名次自动更新，新第一为修改者', '通过'],
             ['TC31', '非法成绩', 'score="abc"、score=-5', '均被拒绝并给出明确提示', '通过'],
             ['TC32', '无成绩不可公布', '对空成绩赛事调用 publish', '提示“该赛事还没有成绩记录”', '通过']],
            widths=[1.2, 3.0, 4.4, 5.6, 1.2],
            caption='成绩与排名测试用例')

    r.h2('6.5 接口自动化测试输出')
    r.body('主流程测试脚本执行结果如下（节选），86 项断言全部通过。')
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
✅ desc 排序方向：92 分排第一
✅ 前三名自动颁发奖项                    (冠军/亚军/季军)
✅ 修改成绩后名次自动重算                (新第一 99 分)
✅ 审核结果自动生成站内通知              (未读 1 → 2)
✅ 被禁用账号无法登录                    (该账号已被禁用，请联系管理员)
✅ SQL 注入载荷被安全处理（返回空列表而非报错）
✅ 注入后 users 表仍然存在
----------------------------------------------------------
合计 86 项 · 通过 86 · 失败 0
通过率 100.0%''', '代码 8  接口自动化测试输出（节选）')

    r.h2('6.6 界面测试')
    r.body('界面测试按页面逐项核对布局、文案、状态徽章与交互反馈，并在三种宽度下验证响应式表现。'
           '登录页如图 7 所示，赛事列表首页如图 8 所示。')
    r.figure(os.path.join(SHOT, '01-login.png'), '登录页面（桌面端 1440px）', 15.4)
    r.figure(os.path.join(SHOT, '03-home.png'), '赛事列表首页（桌面端 1440px）', 15.4)

    r.body('赛事详情页展示名额进度、报名倒计时与最新报名名单，如图 9 所示；注册页面如图 10 所示。')
    r.figure(os.path.join(SHOT, '05-event-detail.png'), '赛事详情页（含名额进度与倒计时）', 15.4)
    r.figure(os.path.join(SHOT, '02-register.png'), '学生注册页面', 15.4)

    r.body('管理后台采用“左侧导航 + 顶部栏 + 内容区”布局，数据看板如图 11 所示。')
    r.figure(os.path.join(SHOT, '09-admin-dashboard.png'), '管理后台数据看板', 15.4)

    r.body('赛事管理页面支持增删改查与发布下架，如图 12 所示；报名审核页面支持逐条与批量处理，'
           '如图 13 所示。')
    r.figure(os.path.join(SHOT, '10-admin-events.png'), '管理后台「赛事管理」页', 15.4)
    r.figure(os.path.join(SHOT, '11-admin-registrations.png'), '管理后台「报名审核」页', 15.4)

    r.body('成绩公示页采用领奖台 + 成绩单 + 奖牌榜的组合布局，如图 14 所示；管理后台的成绩管理页'
           '支持批量录入与一键公布，如图 15 所示。')
    r.figure(os.path.join(SHOT, '19-results.png'), '成绩公示页（领奖台 · 成绩单 · 奖牌榜）', 15.4)
    r.figure(os.path.join(SHOT, '22-admin-results.png'), '管理后台「成绩管理」页', 15.4)

    r.body('学生端的「我的报名」「我的成绩」「通知中心」分别如图 16、图 17、图 18 所示。')
    r.figure(os.path.join(SHOT, '06-my-registrations.png'), '「我的报名」页', 15.4)
    r.figure(os.path.join(SHOT, '20-my-results.png'), '「我的成绩」页', 15.4)
    r.figure(os.path.join(SHOT, '21-notifications.png'), '通知中心（站内通知 + 邮件状态）', 15.4)

    r.h2('6.7 响应式与兼容性测试')
    r.body('移动端（390×844）下，赛事列表自动切换为单列卡片布局，导航与操作按钮重新排布，'
           '验证结果如图 19 所示；暗色主题切换效果如图 20 所示。')
    r.figure(os.path.join(SHOT, '15-mobile-home.png'), '移动端赛事列表（390×844）', 6.2)
    r.figure(os.path.join(SHOT, '04-home-dark.png'), '暗色主题下的赛事列表', 13.5)

    r.body('中文编码方面，数据库统一使用 UTF-8，接口响应头声明 charset=utf-8，页面声明 lang="zh-CN"，'
           '在赛事名称、参赛备注、赛事介绍等字段中录入中英数混排内容后再读取，均能原样显示，未出现乱码。'
           '测试过程中发现并修复的问题汇总如表 17 所示。')
    r.table(['序号', '问题描述', '原因分析', '修复方式'],
            [['1', '赛事详情接口返回 500', '查询语句的别名在相关子查询中不可引用', '改为 LEFT JOIN + GROUP BY'],
             ['2', '重复学号注册返回 500', '未捕获数据库唯一约束冲突', '捕获 23505 错误码转为 409 提示'],
             ['3', '审核通过后仍可超额', '审核阶段未复核名额', '通过前再次统计已通过人数'],
             ['4', '窄屏下后台侧边栏遮挡内容', '侧边栏未做断点处理', '1024px 以下改为抽屉式导航'],
             ['5', '统计接口返回数组 [10]', '多重标量子查询被驱动包装成数组', '拆为三次单表聚合'],
             ['6', '所有状态计数都等于总数', '部分引擎对 FILTER 子句支持不完整', '统一改为 SUM(CASE WHEN)'],
             ['7', '分类按钮只显示数字', '分类名被 CSS 挤压', '改为图标+名称+徽标三段式'],
             ['8', '成绩公示页下拉框为空', '调用了管理员接口导致 403', '新增公开接口 action=published']],
            widths=[1.2, 4.4, 5.2, 4.8],
            caption='测试中发现的问题与修复记录')


# ============================================================
# 第 7 章 部署与运维实践（增值章节）
# ============================================================
def ch7(r):
    r.h1('7. 系统部署与运维实践')
    r.body('本章记录系统从本地开发到公网上线的完整过程。与纯本地开发相比，部署阶段暴露了 13 个'
           '在本地环境中无法复现的问题，这些问题全部与 Serverless 平台的运行机制相关。'
           '排查与解决过程对理解 Serverless 架构具有实际价值。')

    r.h2('7.1 部署方案的选择')
    r.body('课程指定 Vercel 平台，但在注册阶段遇到账号风控拦截：Vercel 的自动反欺诈系统判定新注册的'
           '国内账号存在风险，返回 user_blocked 错误，多次更换邮箱与浏览器均无法通过。'
           '在尝试官方申诉表单的同时，本项目评估并最终选择了 Netlify 作为部署平台。')
    r.table(['对比项', 'Vercel', 'Netlify', '最终选择'],
            [['账号注册', '国内 IP 触发风控，无法完成', 'GitHub 账号直接登录，一次通过', 'Netlify'],
             ['函数形态', 'Vercel Functions', 'Netlify Functions v2（Web 标准 API）', '—'],
             ['数据库', 'Neon（需单独创建）', 'Netlify DB，底层即 Neon', '两者都是 Neon'],
             ['免费额度', '100 GB 带宽 / 月', '100 GB 带宽 + 125k 函数调用 / 月', 'Netlify 更宽松'],
             ['与报告的契合度', '符合要求', '内置数据库同为 Neon，技术栈完全一致', 'Netlify']],
            widths=[2.6, 4.6, 5.4, 3.0],
            caption='部署平台对比与决策')

    r.h2('7.2 部署架构')
    r.body('最终部署架构为：GitHub 仓库作为代码源，Netlify 从 main 分支自动构建并部署，'
           '静态页面发布到 CDN，`/api/*` 请求经重写规则转发到统一函数，函数通过环境变量中的'
           '连接串访问 Neon PostgreSQL。整体链路如图 21 所示。')
    r.table(['组件', '配置', '说明'],
            [['代码仓库', 'GitHub / sports-event-system', 'main 分支推送触发自动构建'],
             ['静态托管', 'Publish directory = public', '16 个页面 + CSS + JS'],
             ['函数', 'netlify/functions/api.js', '统一入口，内部转发到 8 个控制器'],
             ['路由', 'public/_redirects + netlify.toml', '/api/* → 函数，18 条页面美化规则'],
             ['数据库', 'Neon PostgreSQL 18', '连接串通过 DATABASE_URL 注入'],
             ['安全', '密钥扫描 + 环境变量隔离', '连接串与 JWT 密钥不出现在代码仓库'],
             ['线上地址', SITE, '任何人都可访问（Public 可见性）']],
            widths=[2.4, 5.4, 7.8],
            caption='最终部署架构配置')

    r.h2('7.3 部署过程中的问题与解决')
    r.body('从首次部署到访问成功，共遇到 13 个问题。按出现顺序整理如表 20 所示，'
           '其中问题 6 至 10 属于 Serverless 平台的典型陷阱，具有普遍参考价值。')
    r.table(['#', '问题现象', '根本原因', '解决方法'],
            [['1', '构建后首页 404', 'build command 为空导致依赖未安装', '配置 command 执行依赖安装与自检'],
             ['2', '所有接口 404', '函数入口的 config.path 与 redirects 重复声明路由', '移除 config.path，统一由 redirects 路由'],
             ['3', '所有接口都返回 health 响应', '适配层解析路径参数失败，全部落入默认分支', '多级兜底解析 splat 参数'],
             ['4', '接口返回 500', 'pg-mem 位于 devDependencies，生产环境未安装导致模块加载崩溃', '移入 dependencies 并加 try/catch 兜底'],
             ['5', '统计数字显示为 [10]', '多重标量子查询被数据库驱动包装成数组', '拆为三次独立单表聚合'],
             ['6', '构建被密钥扫描拦截', 'esbuild 打包时把环境变量内联进产物，触发智能检测', '关闭智能检测（SECRETS_SCAN_SMART_DETECTION_ENABLED）'],
             ['7', '扫描开关不生效', '扫描控制类变量被标记为 Secret，其值 Netlify 自身读不到', '取消该变量的 Secret 标记'],
             ['8', 'Cannot find module api/setup.js', '使用运行时动态 import，打包器静态分析不到', '改为静态 import 映射表'],
             ['9', 'Identifier __dirname already declared', '多模块合并后同名变量冲突', '移除不再需要的 __dirname 声明'],
             ['10', 'schema.sql 读不到', '打包器不会包含 .sql 资源文件', '转为 JS 模块形式内联（schema.sql.js）'],
             ['11', 'Cookie 缺少 Secure 标志', '判断条件只覆盖了 Vercel', '增加 Netlify 与通用生产环境判断'],
             ['12', '手机访问显示 Team protection', '站点可见性默认为 Private', '在项目设置中改为 Public'],
             ['13', 'git push 连接被重置', 'GitHub 网络间歇性阻断', '加大 Git 缓冲区并重试']],
            widths=[0.8, 4.0, 5.6, 5.2],
            caption='部署过程中的问题与解决记录')

    r.h2('7.4 关键问题的技术分析')
    r.h3('7.4.1 动态导入在 Serverless 打包中的失效')
    r.body('这是部署阶段最隐蔽的问题。适配层最初使用了如下写法，目的是把请求路径映射到对应的控制器文件：')
    r.code('''// 错误写法：路径在运行时计算，打包器无法静态分析
const file = path.join(ROOT, 'api', `${splat}.js`);
const mod = await import(pathToFileURL(file).href);
const handler = mod.default;''', '代码 9  动态 import 导致打包缺失')
    r.body('该写法在本地 Node 环境中完全正常，因为 `api/` 目录就在函数文件旁边。但 Netlify 使用 esbuild '
           '把函数打包后复制到独立的 `/var/task/` 沙箱运行，esbuild 只会打包「静态 import 语句」'
           '引用的文件，运行时计算的路径无法被分析，因此整个 `api/` 目录都没有进入产物，'
           '线上表现为 Cannot find module "/var/task/api/setup.js"。')
    r.body('修正方式是改为静态导入映射表，让打包器能够顺着 import 关系把所有控制器及其依赖一并打包：')
    r.code('''// 正确写法：静态 import，打包器可分析依赖关系
import authController from '../../api/auth.js';
import eventsController from '../../api/events.js';
// ... 其余 6 个控制器

const CONTROLLERS = {
  auth: authController,
  events: eventsController,
  // ...
};''', '代码 10  静态导入映射表')

    r.h3('7.4.2 环境变量内联与密钥扫描的冲突')
    r.body('esbuild 在打包时会把 `process.env.XXX` 替换为编译期的实际值以优化运行性能。'
           '这意味着数据库连接串会以字符串常量的形式出现在构建产物中，被 Netlify 的'
           '智能密钥检测识别为泄露并中断构建。')
    r.body('这个问题有多种解决思路：① 关闭全部密钥扫描（牺牲安全性，不推荐）；'
           '② 使用不打包的方式上传源码（依赖管理复杂）；'
           '③ 仅关闭智能检测，保留对显式标记为 secret 的变量的保护。本项目采用第三种，'
           '既通过构建又维持了必要的保护。')

    r.h3('7.4.3 打包兼容性的自动化检查')
    r.body('上述问题如果在本地就能发现，可以大幅缩短排查时间。为此项目新增了部署前自测脚本，'
           '用静态分析的方式检查三类打包陷阱：同名变量声明、运行时动态 import、对资源文件的直接读取。')
    r.code('''// scripts/preflight-check.mjs —— 打包兼容性检查（节选）
for (const f of SERVER_FILES) {
  const code = await rf(path.join(ROOT, f), 'utf8');
  const lines = code.split('\\n').filter((l) => !l.trim().startsWith('//'));

  if (lines.some((l) => /const\\s+__dirname\\s*=/.test(l))) {
    dirnameDecls++;   // esbuild 合并后会同名冲突
  }
  if (lines.some((l) => /await import\\(\\s*(?!['"])/.test(l))) {
    dynamicImports++; // 打包器不分析运行时路径
  }
  if (/readFile\\([^)]*schema\\.sql/.test(code)) {
    sqlReads++;       // .sql 文件不会被打包
  }
}
ok('服务端代码无 __dirname 重复声明', dirnameDecls === 0);
ok('服务端代码无运行时动态 import', dynamicImports === 0);
ok('服务端代码不依赖 .sql 实体文件', sqlReads === 0);''', '代码 11  部署前打包兼容性自检')

    r.h2('7.5 运维观测能力的设计')
    r.body('为了在最小信息量下快速定位线上问题，系统设计了三个诊断接口，部署后可直接通过浏览器访问：')
    r.table(['接口', '返回内容', '用途'],
            [['/api/health', '平台标识、函数版本、原始路径', '确认函数是否正常部署'],
             ['/api/env', '各环境变量是否存在、数据库主机名', '确认连接串是否注入（不泄露密码）'],
             ['/api/setup?action=status', '驱动类型、连接串来源、建表状态、Node 版本', '确认数据库连接与结构'],
             ['任意接口 + ?trace=1', '完整错误信息与堆栈', '定位运行时异常']],
            widths=[3.8, 5.2, 6.6],
            caption='线上诊断接口设计')
    r.body('这些接口在此次排查中起到了决定性作用。例如 `/api/env` 直接暴露了「环境变量未注入」这一'
           '关键事实，避免了盲目修改连接串；`?trace=1` 则把笼统的「服务器内部错误」还原成'
           '具体的模块缺失信息。这说明可观测性应当作为系统设计的一部分，而不是出问题后的补救措施。')

    r.h2('7.6 部署后的运行状态')
    r.bullet('（1）线上地址：' + SITE + '，站点可见性为 Public，任何人可直接访问；')
    r.bullet('（2）数据库：Neon PostgreSQL 18，驱动为 neon-http，连接串来源 DATABASE_URL；')
    r.bullet('（3）数据规模：9 张表，10 场赛事、14 名学生、10 条报名、21 条成绩、3 条通知；')
    r.bullet('（4）冷启动：首次访问约需 3~8 秒（函数冷启动 + 建表检查），后续响应在 200ms 内；')
    r.bullet('（5）自动部署：向 main 分支推送后，Netlify 自动构建并发布，平均耗时 1~2 分钟。')


# ============================================================
# 第 8 章 结束语
# ============================================================
def ch8(r):
    r.h1('8. 结束语')
    r.body('本次课程项目从需求分析、架构设计、编码实现、测试验证到部署上线，完整走了一遍互联网应用的'
           '工程化开发流程。与课堂上的知识讲解相比，独立完成一个可公开访问的系统让我对若干概念'
           '有了更具体的认识。')
    r.body('第一，MVC 不只是“把代码分成三个文件夹”。真正的价值在于依赖方向的收敛：视图层不知道 SQL，'
           '模型层不知道 HTTP，因此当数据库从本地换到 Neon、驱动从 postgres.js 换成 HTTP 驱动时，'
           '只需修改 `lib/db.js` 一个文件，其余代码一行未动。这种“改动影响半径可控”的感受，'
           '是分层的意义所在。')
    r.body('第二，数据一致性必须由数据库兜底。最初我试图用 JavaScript 判断“是否已报名”“名额是否已满”，'
           '在并发测试中出现了同一用户两条报名记录的情况。最终通过唯一约束与 ON CONFLICT DO NOTHING '
           '解决，并在审核环节再次复核名额。业务规则写在应用层是为了友好的用户体验，写在数据库层'
           '才是为了正确性，两者缺一不可。')
    r.body('第三，安全是每个接口的责任，而不是登录页的责任。项目中我刻意做了三件事：所有 SQL 使用'
           '参数化查询、所有受保护接口在服务端重新校验角色、所有动态文本插入页面前转义。'
           '在自动化测试中用 SQL 注入载荷与 XSS 载荷做了验证，确认这些措施确实生效。')
    r.body('第四，也是本次项目最大的收获——部署不是开发的最后一步，而是一次独立的考验。'
           '在本地运行完美的代码，到了 Serverless 平台可能因为打包方式、环境变量注入时机、'
           '路径解析规则而完全失效。这次遇到的 13 个问题中，有 4 个（动态 import、环境变量内联、'
           '资源文件缺失、同名变量冲突）是打包器与运行时的机制差异导致的，本地测试无论如何'
           '都发现不了。这让我理解到：现代 Web 开发中，「能跑」和「能上线」是两种不同的能力，'
           '后者需要对平台机制有更深入的理解。')
    r.body('第五，可观测性要提前设计。「服务器内部错误」这样的提示在排查时几乎毫无价值，'
           '而一个返回驱动类型与连接串来源的诊断接口能直接把排查范围缩小到单一原因。'
           '项目中后期补充的 `/api/env` 和 `?trace=1` 参数，实际上比任何一次猜测都更快地定位了问题。'
           '如果一开始就把它们设计进去，可以省去大量反复试错。')
    r.body('系统目前仍有不足：一是缺少报名费在线支付，收费类赛事仍需线下处理；'
           '二是暂无证书生成与成绩导出功能；三是缺少压力测试数据，尚未验证数千并发下的表现。'
           '后续计划引入定时任务做报名截止提醒，并补充成绩单导出与电子证书生成，'
           '使系统更贴近真实赛事运营场景。')
    r.body('总的来说，这次项目让我把 HTML/CSS/JavaScript、数据库设计、接口设计、安全防护、'
           '云平台部署与线上问题排查串联成了一个完整的能力闭环，也为今后参与更复杂的企业级项目'
           '打下了基础。')


# ============================================================
# 附录
# ============================================================
def appendix(r):
    r.h1('附录 A  人工操作清单（复现手册）')
    r.body('本附录说明将本项目从零部署到 Netlify 并完成验收所需的人工操作，按顺序执行即可复现。')
    r.h2('A.1 环境准备')
    for t in [
        '1）注册并登录 GitHub 账号，用于托管代码仓库；',
        '2）注册并登录 Netlify 账号（推荐使用 GitHub 账号登录，便于仓库授权）；',
        '3）本地安装 Node.js 18 以上版本，命令行执行 node -v 确认；',
        '4）本地安装 Git，并配置用户名与邮箱。',
    ]:
        r.bullet(t)
    r.h2('A.2 推送代码到 GitHub')
    r.code('''cd "D:\\作业\\work\\sports-event-system"
git init
git add -A
git commit -m "feat: 校园赛事报名管理系统"
git remote add origin https://github.com/<用户名>/sports-event-system.git
git branch -M main
git push -u origin main''', '命令 1  初始化并推送代码')
    r.h2('A.3 在 Netlify 导入项目')
    for t in [
        '1）Netlify 控制台 → Add new site → Import an existing project → 选 GitHub；',
        '2）选择仓库后，构建配置保持默认（netlify.toml 已指定 Publish directory = public）；',
        '3）点击 Deploy，等待 1~2 分钟构建完成。',
    ]:
        r.bullet(t)
    r.h2('A.4 创建数据库')
    for t in [
        '1）项目内点击 Database → Create database，创建 Netlify DB（底层为 Neon）；',
        '2）若未自动注入变量，则在 Neon 控制台（console.neon.tech）复制连接串；',
        '3）在 Netlify 的环境变量页添加 DATABASE_URL = 连接串，并勾选 Contains secret values。',
    ]:
        r.bullet(t)
    r.h2('A.5 配置环境变量')
    r.table(['变量名', '值', 'Secret 标记', '说明'],
            [['DATABASE_URL', 'Neon 连接串', '✅ 勾选', '必需'],
             ['JWT_SECRET', '任意长随机串', '✅ 勾选', '必需，用于签发登录令牌'],
             ['SECRETS_SCAN_SMART_DETECTION_ENABLED', 'false', '❌ 不勾选', '关闭智能密钥检测（必须不勾）'],
             ['SECRETS_SCAN_ENABLED', 'false', '❌ 不勾选', '可选，关闭全部扫描'],
             ['APP_BASE_URL', '站点域名', '❌ 不勾选', '可选，用于邮件链接']],
            widths=[5.6, 3.6, 2.2, 4.2],
            caption='环境变量配置清单')
    r.h2('A.6 初始化数据库')
    r.body('部署完成后，浏览器访问以下地址完成建表与演示数据灌入：')
    r.code('''# 检查数据库连接
https://你的域名/api/setup?action=status

# 建表并灌入演示数据（幂等）
https://你的域名/api/setup?action=init''', '命令 2  数据库初始化')
    r.h2('A.7 设置站点为公开')
    r.bullet('1）Netlify → Manage → 搜索 visibility → 进入「Who can see it」；')
    r.bullet('2）点 Edit visibility，将 Production visibility 改为 Public；')
    r.bullet('3）保存后用手机或他人设备验证可访问。')
    r.h2('A.8 演示账号')
    r.table(['账号', '密码', '角色', '可用功能'],
            [['admin', 'admin', '赛事管理员', '数据看板、赛事管理、报名审核、成绩管理、用户管理、通知与邮件'],
             ['20240001', '123456', '学生', '报名、撤销报名、我的报名、我的成绩、通知中心'],
             ['20240002 ~ 20240006', '123456', '学生', '同上（预置了不同状态的报名与成绩）']],
            widths=[4.0, 2.4, 3.0, 6.2],
            caption='演示账号一览')


# ============================================================
# 主流程
# ============================================================
def main():
    r = Report()
    build_cover(r)
    for fn in (ch1, ch2, ch3, ch4, ch5, ch6, ch7, ch8, appendix):
        fn(r)
    build_toc(r, r.toc_entries)

    # 把目录段落移到封面之后
    body = r.doc.element.body
    children = list(body)
    first_h1_idx = None
    for i, ch in enumerate(children):
        if ch.tag.endswith('}p'):
            texts = ''.join(t.text or '' for t in ch.iter(qn('w:t')))
            if texts.startswith('1. 任务描述'):
                first_h1_idx = i
                break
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
        for ch in list(body):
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
    print(f'图 {r.fig_no} 张 · 表 {r.tab_no} 张')


if __name__ == '__main__':
    main()
