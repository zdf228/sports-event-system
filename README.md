# 校园赛事报名管理系统

> 互联网应用开发技术课程项目 · 基于 HTML/CSS/JS + Serverless Functions + Neon PostgreSQL 实现

一个面向校园体育赛事的在线报名与审核管理系统，实现「赛事发布 → 学生报名 → 管理员审核 → 数据统计」的完整业务闭环。

---

## 一、技术栈

| 层次 | 技术 | 说明 |
| --- | --- | --- |
| 视图层 View | HTML5 + CSS3 + 原生 JavaScript | 无构建工具，移动优先响应式，支持亮/暗主题 |
| 控制层 Controller | Vercel Serverless Functions（Node.js 20） | `/api/*.js`，负责鉴权、参数校验与统一响应 |
| 模型层 Model | @neondatabase/serverless / postgres.js | DAO 封装，全部参数化 SQL |
| 数据库 | Neon PostgreSQL | 6 张业务表，含 UNIQUE / CHECK 约束 |
| 认证 | bcryptjs + jose (JWT) | 密码哈希 + HttpOnly Cookie 会话 |
| 部署 | Vercel | GitHub 推送自动构建，环境变量注入连接串 |

## 二、目录结构

```
sports-event-system/
├── api/                     # 控制层：Serverless Functions
│   ├── auth.js              #   登录 / 注册 / 登出 / 当前用户
│   ├── events.js            #   赛事列表、详情、增删改、发布下架
│   ├── registrations.js     #   报名提交、撤销、审核、批量审核
│   ├── results.js           #   成绩录入、排名重算、奖牌榜、公布成绩
│   ├── notifications.js     #   站内通知、已读标记、邮件记录与重发
│   ├── users.js             #   用户管理、资料修改、改密码
│   ├── stats.js             #   数据看板与操作日志
│   └── setup.js             #   建表与初始化（幂等）
├── lib/                     # 模型层：业务与数据
│   ├── db.js                #   数据库驱动适配（Neon HTTP / postgres / 内存库）
│   ├── models.js            #   6 个 DAO 对象，集中存放 SQL
│   ├── auth.js              #   bcrypt、JWT、Cookie、登录限流
│   ├── results.js           #   成绩重算名次、成绩榜与奖牌榜查询
│   ├── notify.js            #   站内通知 + 邮件发送的业务封装
│   ├── mailer.js            #   邮件通道（Resend / SMTP / 演示模式）
│   ├── validate.js          #   参数校验与 XSS 转义
│   ├── http.js              #   withHandler 统一响应封装
│   ├── schema.sql           #   建表脚本（幂等）
│   └── seed.js              #   演示数据初始化
├── public/                  # 视图层
│   ├── pages/               #   11 个页面
│   ├── css/                 #   style.css（设计令牌与组件） + pages.css（页面布局）
│   └── js/app.js            #   Api / Fmt / toast / modal / Session 公共脚本
├── scripts/
│   ├── dev-server.mjs       #   本地开发服务器（模拟 Vercel 路由）
│   ├── init-db.mjs          #   命令行初始化数据库
│   ├── api-test.mjs         #   86 项接口自动化测试
│   ├── consistency-check.mjs #   67 项演示数据一致性自查
│   ├── edge-case-check.mjs  #   31 项边界与异常路径
│   ├── test-netlify-adapter.mjs # 22 项 Netlify 适配层验证
│   ├── render_ui.py         #   界面效果图绘制
│   ├── render_ui_extra.py   #   其余页面效果图
│   ├── render_figures.py    #   报告插图（架构图 / ER 图 / 时序图等）
│   └── build_report.py      #   生成项目报告 docx
├── netlify.toml             # Netlify 构建/路由配置
├── netlify/functions/api.mjs # Netlify Functions v2 适配入口
├── vercel.json              # Vercel 配置（备用）
└── package.json
```

## 三、快速开始

### 1. 安装依赖

```bash
npm install
```

### 2. 配置数据库

在项目根目录创建 `.env.local`：

```ini
# 必需
DATABASE_URL=postgresql://user:password@host/dbname?sslmode=require
JWT_SECRET=your-random-secret-string

# 可选：邮件通知（不配置则进入演示模式，只生成站内通知）
RESEND_API_KEY=re_xxxxxxxx            # 方式一：Resend（推荐）
MAIL_FROM=赛事报名系统 <onboarding@resend.dev>
APP_BASE_URL=https://your-app.vercel.app

# SMTP_HOST=smtp.qq.com               # 方式二：QQ / 163 / Gmail
# SMTP_PORT=465
# SMTP_USER=your@qq.com
# SMTP_PASS=你的授权码
```

> 若 **不配置** `DATABASE_URL`，本地开发服务器会自动落回内存数据库（pg-mem），
> 无需安装任何数据库即可离线演示全部功能。

### 3. 启动

```bash
npm run dev
```

访问 <http://127.0.0.1:3000>。首次启动会自动建表并灌入演示数据。

也可以单独初始化数据库：

```bash
npm run init-db
```

### 4. 运行接口测试

```bash
npm test
```

输出 86 项断言结果与通过率。另有三套补充检查，合计 206 项。

## 四、演示账号

| 账号 | 密码 | 角色 | 说明 |
| --- | --- | --- | --- |
| `admin` | `admin` | 赛事管理员 | 数据看板、赛事管理、报名审核、用户管理 |
| `20240001` | `123456` | 学生 | 报名、撤销、查看我的报名 |
| `20240002` ~ `20240006` | `123456` | 学生 | 预置了不同状态的报名记录与成绩 |

## 五、功能清单

**学生端**
- 注册（用户名 / 学号唯一校验、邮箱格式校验）、登录、登出
- 浏览赛事：关键词搜索、分类筛选、只看报名中、分页
- 赛事详情：名额进度、报名倒计时、已报名名单、当前报名状态
- 提交报名：表单预填个人资料、前后端双重校验
- 我的报名：按状态筛选、查看审核意见、撤销报名、重新报名
- **我的成绩**：成绩、名次、击败比例、奖项统计
- **通知中心**：站内消息、未读角标、邮件投递状态、一键已读
- 个人中心：修改资料（含收件邮箱）、修改密码

**管理端**
- 数据看板：总量统计、分类分布、赛事热度 TOP5、待审核清单、操作日志
- 赛事管理：新增、编辑、删除、发布 / 下架、成绩排序方向、按条件检索
- 报名审核：逐条通过 / 驳回（驳回必填意见）、批量审核、删除
- **成绩管理**：批量录入成绩、自动重算名次与奖项、一键公布并推送通知
- **通知与邮件**：邮件通道状态、投递记录、失败原因、一键重发
- 用户管理：学生列表、搜索、启用 / 禁用、重置密码、删除

**公开页**
- **成绩公示**：领奖台、完整成绩单、奖牌榜 TOP10

## 六、关键设计

### 1. 并发安全的名额控制

报名写入依赖数据库唯一约束 `UNIQUE (event_id, user_id)` 兜底：

```sql
INSERT INTO registrations(event_id, user_id, real_name, ...)
VALUES ($1, $2, $3, ...)
ON CONFLICT (event_id, user_id) DO NOTHING
RETURNING id
```

即使两个请求同时到达，也只有一条能插入成功；审核环节再复核一次已通过人数，
避免报名与审核之间的时间差导致实际参赛人数超出容量。

### 2. 报名状态机

```
pending ──管理员通过──▶ approved
   │                      │
   ├──管理员驳回──▶ rejected │
   │                      │
   └──学生撤销──────────────┴──▶ cancelled
        ▲                          │
        └──重新提交（未截止时）───────┘
```

### 3. 服务端二次鉴权

每个受保护接口都通过 `requireUser(req, role)` 重新查询数据库中的用户记录，
不信任前端传入的 role 字段，防止越权访问。

### 4. 成绩排名与并列处理

成绩录入后按赛事配置的排序方向（计时类越小越好 / 得分类越大越好）全量重算名次，
分数相同时占用相同名次不跳号（1, 2, 2, 3），前三名自动写入冠亚季军：

```js
if (lastScore === null || s !== lastScore) rank = i + 1;  // 分数变化才递增
```

### 5. 邮件通知的三通道自适应

| 通道 | 触发条件 | 适用场景 |
| --- | --- | --- |
| Resend | 配置 `RESEND_API_KEY` | 生产环境（推荐，一个 HTTPS 请求即可发送） |
| SMTP | 配置 `SMTP_HOST` | 已有 QQ / 163 / Gmail 邮箱，用原生 TLS 实现 |
| 演示模式 | 都未配置 | 课堂演示，只生成站内通知不真实投递 |

设计原则「站内必达、邮件尽力而为」：邮件失败不会阻断报名审核与成绩公布，
失败状态记录在 `notifications.mail_status` 中，管理员可在后台一键重发。

### 6. 多环境数据库适配

`lib/db.js` 对外暴露统一的 `query(text, params)` 接口，内部根据环境自动选择
Neon HTTP 驱动（线上）、postgres.js（本地真实库）或 pg-mem（离线演示），
上层 DAO 与控制器代码零改动。

## 七、部署到 Netlify

> 为什么不是 Vercel：Vercel 对国内新建账号有风控（`user_blocked`），
> Netlify 免费额度更宽松，且 **Netlify DB 底层就是 Neon**，
> 与项目报告的技术栈描述一致。

1. 将代码推送到 GitHub 的 `main` 分支；
2. Netlify 控制台 → **Add new site** → **Import an existing project** → 选 GitHub 仓库；
3. 构建配置**保持默认**（`netlify.toml` 已指定 Publish directory = `public`）；
4. **Database** → 创建 Netlify DB，自动注入 `NETLIFY_DATABASE_URL`；
5. **Environment variables** 添加 `JWT_SECRET`（必需）与 `APP_BASE_URL`（建议）；
6. 点 **Deploy site**，约 1~2 分钟完成；
7. 访问域名，首次打开自动建表并灌入演示数据。

验证：`https://你的域名/api/health` 应返回 `{"platform":"netlify",...}`。

### 多平台兼容

同一份代码无需修改即可运行在三种环境：

| 平台 | 函数入口 | 数据库变量 |
| --- | --- | --- |
| Netlify | `netlify/functions/api.mjs`（v2，ESM） | `NETLIFY_DATABASE_URL` / `DATABASE_URL` |
| Vercel | `api/*.js`（原生 Serverless） | `DATABASE_URL` |
| 本地 | `scripts/dev-server.mjs` | 无（自动用内存库） |

`lib/db.js` 按 `DATABASE_URL → NETLIFY_DATABASE_URL → POSTGRES_URL` 顺序自动识别连接串。

## 八、编码与安全

- 全链路 UTF-8：数据库、HTTP 响应头、页面 `lang="zh-CN"` 三处一致；
- 密码 bcrypt（cost=10）单向哈希，数据库无明文；
- 会话使用 HttpOnly + SameSite=Lax Cookie，前端脚本无法读取；
- 全部 SQL 参数化，杜绝注入；所有动态文本插入 DOM 前经 `esc()` 转义，防止 XSS；
- 登录接口基于 IP 的频率限制，抵御暴力破解。

## 九、文档与部署

- **部署与课堂演示手册**：`部署与课堂演示手册.md`（手把手教你部署 + 演示脚本）
- 项目报告：`互联网应用开发技术项目报告-赛事报名管理系统.docx`（34 页）
- 报告插图源文件：`scripts/figures/`
- 界面效果图：`scripts/screenshots/`

## 十、测试覆盖

`npm test` 共 **86 项断言**，覆盖 8 个维度：

| 维度 | 断言数 | 覆盖要点 |
| --- | --- | --- |
| 认证与会话 | 6 | 登录成功/失败、Cookie 下发、登出失效 |
| 权限隔离 | 6 | 未登录 401、越权 403、草稿不可见 |
| 赛事增删改查 | 7 | 新增、修改、删除、发布下架、时间校验 |
| 报名业务 | 12 | 重复报名、名额上限、撤销、越权撤销 |
| 用户与安全 | 17 | 注册校验、禁用、重置密码、SQL 注入、XSS |
| 成绩与排名 | 14 | 录入权限、排序方向、并列名次、自动重算 |
| 通知与邮件 | 24 | 通知生成、已读、邮件状态、越权访问、重发 |
| 合计 | **86** | 通过率 100% |

另有：
- `npm run test:data` — 67 项演示数据一致性（赛事时间线、成绩与报名对应、奖牌榜、通知归属）
- `npm run test:edge` — 31 项边界情况（非法成绩、越权、分页、XSS、空值）
- `npm run test:netlify` — 22 项 Netlify 适配层（请求转发、Cookie 透传、路径安全）
