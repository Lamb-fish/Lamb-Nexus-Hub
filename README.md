# Lamb-Nexus-Hub
基于 Vue 3 与 Django 的现代化技术社区，融合技术博客、知识共享、社区互动与密码学安全机制。 | A modern technical community built with Vue 3 and Django, integrating blogging, knowledge sharing, community interaction, and cryptographic security.

## 账号与文章安全

[官方栏目运营指南](docs/COLUMN_OPERATIONS.md)说明六个账号的独立登录、首次密码交付、超级管理员头像菜单、授权审计和栏目密钥备份。已安装首发内容的环境升级后需单独执行一次账号启用，容器启动不会自行设置密码。

阅读页支持导出平台签名与历史验证，创作中心可进入私密文章，账号设置提供身份验证器与账号安全中心。初始化新增的独立 KEK 时使用项目虚拟环境执行 `scripts/init_env.py`。协议、密钥轮换、备份和恢复见 [密码学与认证说明](docs/SECURITY_PROTOCOLS.md)。

## 生产部署

[部署及运维手册](docs/DEPLOYMENT.md) 包含独立的 HTTPS 演练、生产参数、证书、密钥、加密备份、异库恢复和日志管理。[本轮部署验收](docs/operations/REPORT.md) 保存实测结果与限制。开发用 `compose.yaml`，生产和演练单独使用 `compose.production.yaml`。

## 本地运行

在仓库根目录执行以下命令。第一次启动会创建本地密钥、数据库卷并应用迁移。

```powershell
python scripts/init_env.py
docker compose -p lambnexushub up -d --build --wait
docker compose -p lambnexushub exec api python manage.py seed_readings
```

打开 [本地社区](http://127.0.0.1:8088/)。最后一条命令可选，会创建四个禁用密码登录的示例作者和七篇原创入门文章。注册用户可直接开始写作。管理员可在本机交互式创建。

```powershell
docker compose -p lambnexushub exec api python manage.py createsuperuser
```

入口包括社区首页、文章探索 `/explore`、博客广场 `/blogs`、独立站点 `/directory`、创作中心 `/studio`、设置 `/account` 与管理员工作台 `/admin`。应用由 Nginx 同源代理 `/api/`，浏览器使用会话 Cookie 和 CSRF 令牌。

## 开发与验证

在开发机已有依赖时直接使用现有环境。首次运行本机工具时，在项目虚拟环境安装 `backend/requirements.txt`，并在 `frontend` 执行 `npm ci`。启动 Compose 数据库后，可用 Django 的 `runserver 127.0.0.1:8000` 与 Vite 的 `npm run dev` 做热更新开发。

```powershell
cd frontend
npm run build
cd ..
.\.venv\Scripts\python backend/manage.py test community.tests community.test_profiles community.test_publishing community.test_discovery community.test_console community.test_security community.test_validation community.test_acceptance community.test_identity community.test_launch community.browser_checks
```

浏览器测试加载真实构建产物，使用 Django 创建的临时 PostgreSQL 数据库。Windows 默认使用系统 Edge，其他环境可通过 `HUB_BROWSER_CHANNEL` 选择已安装的 Playwright 浏览器通道。前端启动、数据模型与本地测试结果见 [开发进度](PROGRESS.md)。[逐页截图、性能实验和安全回归报告](docs/validation/REPORT.md) 包含复测命令和原始数据。另见 [四浏览器、密钥配置及三轮性能复测](docs/validation/recheck/REPORT.md)。

## 身份、资料与接口

首次调用 `GET /api/session/` 取得 CSRF 令牌。浏览器同源携带 Cookie，写请求使用 `X-CSRFToken`。注册和登录响应都会返回更新后的令牌，前端随后进入 `/blogs/{username}`。注册事务同时创建账号和唯一的博客资料记录。展示昵称可更改，用户名用于稳定的博客路径。

`GET/PUT/PATCH /api/account/` 读取或更新本人资料。`PUT /api/account/avatar/` 接收 multipart 文件字段 `avatar`，支持 JPEG、PNG、WebP，上限 768 KiB、800 万像素。服务器重编码为最长边 256 px 的 JPEG 后保存在 PostgreSQL；`DELETE` 可移除头像。昵称、简介、头像与用户填写的外链会展示在公开博客。未发布文章的新博客也有自己的公开地址，博客广场按公开作品收录。

| 角色 | 可执行的操作 |
| --- | --- |
| 成员 member | 设置本人资料，管理自己的文章与评论，关注和收藏 |
| 版主 moderator | 维护公开文章、可见评论与词条，审核站点、设置精选、处理举报并查看统计和日志 |
| 管理员 admin | 版主操作，另可启停非管理员账号、授予和撤回版主、设置站长推荐、管理公告与进入维护工具 |

正文读取独立校验作者和可见性。角色对应 Django 的 `is_staff` / `is_superuser`，授权变化在后续请求生效。注册与资料接口拒绝客户端指定角色。每个注册或登录动作分别按账号（15 次）和来源 IP（100 次）限制十分钟内的尝试次数，命中时返回 HTTP 429 与 Retry-After。

接口字段、方法、参数、响应和权限见 [本地 Swagger UI](http://127.0.0.1:8088/api/docs/) 和 [OpenAPI 3.1 JSON](backend/hub/openapi.json)。文档页随前端构建，契约由后端在 `/api/openapi.json` 提供。认证、资料、角色、对象授权与登录限流分别位于 `accounts.py`、`profiles.py`、`roles.py`、`permissions.py`、`throttling.py`。TOTP 验证和配置在 `two_factor.py`；文章签名/验签和加密/解密继续复用 `crypto.py`。

## 社区管理与系统维护

通过社区登录并完成已启用的动态码验证后，从个人设置进入 [工作台](http://127.0.0.1:8088/admin)。折叠菜单可切换模块，顶部标签页保留各自的查询与页码。看板按上海时区汇总最近七天当前公开的文章和评论，撤回或删除会改变统计结果。

- 文章审核修改会保留历史版本并重新签名。删除前请确认目标，删除文章会一并移除其版本和讨论。已使用的分类须先迁移或重命名。
- 文章、评论与站点的举报从前台提交。处理人先点击对象检查内容，需要时单独执行编辑、删除或下架，再填写结论。结案本身不会移除内容。
- 站点通过审核后可设为精选或站长推荐。下架时两种标记一并取消。站长原博客保留固定外链。
- [Django Admin](http://127.0.0.1:8088/maintenance/) 复用社区会话，仅超级用户可进入。仅开放公告维护、操作日志与访问计数只读查询。管理员通过服务器端的 `createsuperuser` 创建，两个网页入口均不能授予管理员权限。

## 文章与评论

在创作中心新建文章，编辑器默认保存普通草稿。可导入 UTF-8 的 `.md` 或 `.markdown`，上传封面或通过工具栏插入正文图片。选择「公开」并发布后，文章进入社区信息流和个人博客。公开文章接受评论和定向回复。

作者可在阅读页撤回文章，在编辑页查看历史快照并恢复到编辑器。保存恢复内容会产生新版本。编辑器提交当前版本号，遇到并发修改时返回 HTTP 409，并保留编辑区，方便导出正文。Markdown 导出仅包括正文，上传图片保留原站点路径。

文章图片限 PNG、JPEG、WebP，最多 4 MiB 和 1600 万像素。服务端按实际内容解码，将最长边缩放到 1920 px 以内并重新编码为 JPEG。上传者可读取自己的图片，其他用户只能读取当前公开文章引用的站内图片。

## 社区、主题及站点审核

- 在任意前台页面按 Ctrl / Cmd + K 聚焦搜索，输入关键词后回车。首页同时查询公开文章、公开创作者与已审核的独立站点。探索页支持组合分类、标签和搜索条件。
- 在个人设置中选择 Classic 横幅、Cyber 侧栏、Garden 画廊或 Academic 索引。预览显示当前表单和本人的公开作品。保存后更新博客资料与外观。恢复默认外观会重置主题、主色与背景，点击保存设置后生效。头像使用独立的上传与移除操作。
- 登录后在博客导航提交名称、网址、分类、简介及截图。管理角色可在「站点管理」审核、下架或标为精选。截图和背景只接受不超过 4 MiB、1600 万像素的 PNG、JPEG 或 WebP，经 Pillow 重编码后保存。链接仅允许 HTTP / HTTPS，禁用内嵌凭据和本地地址字面量。站点审核与封面展示使用提交的图片，全程无需请求目标站点。
- `POST /api/visits/` 需要 CSRF 令牌，前台每次成功路由切换或刷新上报一次，忽略页内锚点变化、后台、文档和未匹配路由。`GET /api/overview/` 返回 PostgreSQL 累计页面浏览量、起算时间、当前 API 进程运行秒数及实际社区统计。浏览量包含同一浏览器多次访问和本地预览。预置示例作品和账号也计入数据库汇总。

## 配置与数据

`.env` 保存在本机并被 Git 忽略。数据库和密钥文件需要分别备份；丢失 AES 密钥会使既有私密正文和 TOTP 密钥无法恢复。公开文章与普通草稿使用社区文章接口，普通草稿及其历史快照以明文保存并校验作者权限。私密文章在独立页面创建，每个版本都以信封密文保存。旧加密草稿在作者修改保存时转为普通草稿。公开文章以平台 Ed25519 密钥签名，历史公钥可由运维通过 `HUB_PAST_SIGNING_PUBLIC_KEYS` 配置为逗号分隔的 Base64 值。密码使用 Argon2id。

Compose 默认仅将 Web 与本机开发数据库绑定到回环地址。本机已验证 HTTPS、Secure Cookie、密钥轮换与数据库恢复，公网域名、证书续期和容量仍需在目标环境验收。第三方许可见 [组件清单](THIRD_PARTY.md)。
