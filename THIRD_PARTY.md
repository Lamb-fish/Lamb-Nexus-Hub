# 第三方组件与素材

前端版本与传递依赖见 `frontend/package-lock.json`，Python 环境见 `backend/requirements.txt`。Vite 构建生成 `frontend/dist/dependency-licenses.md`，随 Nginx 静态站点提供。

2026-12-26 生产主机使用 Ubuntu 软件包 Certbot 2.9.0（Apache-2.0，含 MIT 许可组件，见 `/usr/share/doc/certbot/copyright`）和系统自带的 OpenSSL、systemd、curl。仅用于证书运维，仓库不分发这些软件包。

2026-12-26 迁移使用 Ubuntu 提供的 age 1.1.1（BSD-3-Clause，内含其他许可组件，详见软件包的 `/usr/share/doc/age/copyright`）和本机阿里云 Workbench CLI。仓库不分发这两个工具，网站未增加运行依赖。

| 组件 | 用途 | 上游许可 |
| --- | --- | --- |
| Vue、Vue Router、Vite、@vitejs/plugin-vue、vue-tsc | 前端与构建 | MIT |
| TypeScript、Playwright | 类型检查、浏览器测试 | Apache-2.0 |
| Tailwind CSS、@tailwindcss/vite、tailwind-merge、clsx | 样式与类名组合 | MIT |
| shadcn-vue、Reka UI | 前台按钮与交互基础 | MIT |
| class-variance-authority | 按钮变体 | Apache-2.0 |
| Element Plus | 后台表格、弹窗、消息和分页 | MIT |
| Apache ECharts 6.1.0 | 数据看板折线图与环形图，Nginx 镜像附 `/echarts-NOTICE.txt` | Apache-2.0 |
| zrender 6.1.0、tslib 2.3.0 | 图表渲染与 TypeScript 辅助函数 | BSD-3-Clause、0BSD |
| Lucide | 导航与操作图标 | ISC，包含来自 Feather 的 MIT 许可部分 |
| md-editor-v3、Mermaid、KaTeX | 编辑、流程图与公式 | MIT；KaTeX 字体详见其包内许可证 |
| highlight.js 11.12.0 | 文章与编辑器代码高亮 | BSD-3-Clause |
| Cropper.js 1.6.2 | 编辑器工具栏图片裁剪 | MIT |
| DOMPurify | Markdown 与 SVG 输出清理 | MPL-2.0 或 Apache-2.0 |
| Django、Django REST framework、python-dotenv | 服务端、API、开发配置 | BSD-3-Clause |
| cryptography | Ed25519、AES-GCM | Apache-2.0 或 BSD-3-Clause |
| argon2-cffi、PyOTP、Gunicorn | 密码哈希、双因素认证、WSGI | MIT |
| Psycopg、psycopg-binary | PostgreSQL 驱动 | LGPL-3.0-only，二进制发行包含第三方库 |
| Pillow | 头像、文章图片、博客背景与站点截图解码、缩放和 JPEG 重编码 | MIT-CMU，分发包内附编解码库许可 |
| django-otp 1.8.1 | TOTP 时间步验证 | Unlicense |
| qrcode 8.2 | 本地生成绑定二维码 | BSD-3-Clause |
| Swagger UI Dist | 本地 OpenAPI 接口文档 | Apache-2.0 |
| PostgreSQL | 数据库 | PostgreSQL License |
| Nginx | 反向代理与静态文件 | BSD-2-Clause |

按钮源自 [shadcn-vue 官方注册表](https://www.shadcn-vue.com/r/styles/new-york-v4/button.json)，项目保留组件文件并定制配色与尺寸。上游许可随组件保存于 `frontend/src/components/ui/button/LICENSE`。

个人博客四套主题采用项目自有 Vue 布局和 CSS 变量，复用现有 Lucide 图标。站长推荐卡使用本地横幅素材，成员投稿截图与个人背景由用户自行提供。

品牌原图为用户提供的 `图片/品牌图.jpg`，首页使用用户提供的 `hero-banner.png` 等比例压缩版本。仓库根目录的 MIT 许可证来自原始 Git 历史。品牌原图的第三方再授权范围未提供。文章卡片几何纹理通过 CSS 绘制。示例正文由本项目编写。

## 2026-12-15 生产运维

运维脚本复用项目已锁定的 cryptography（Apache-2.0 或 BSD-3-Clause）、python-dotenv（BSD-3-Clause）和 PyOTP（MIT）。数据库导入导出使用 PostgreSQL 16 镜像内的 pg_dump 与 pg_restore（PostgreSQL License）。入口使用 Nginx（BSD-2-Clause），Gunicorn 使用 MIT 许可。未新增 Python 或 npm 运行依赖。演练证书和密钥均不随仓库发布。

## 2026-12-16 远程内部验收

服务器已有 Certbot 5.12.0。SSH 中断后按用户选择在本机 WSL 隔离目录使用 Certbot 与 acme 5.12.0、josepy 2.4.0、pyOpenSSL 26.5.1、requests 2.34.2（Apache-2.0）及 cryptography 51.0.1（Apache-2.0 或 BSD-3-Clause）。完整版本见隔离目录 tools.txt。证书工具未随仓库分发，未新增业务运行依赖。

复用既有 OpenSSH 客户端（BSD 类许可）、Playwright（Apache-2.0）、系统 Edge、镜像自带的 python-dotenv 1.2.4（BSD-3-Clause）与宿主机 cryptography。未新增项目运行依赖，客户端、镜像及服务器配置不随仓库分发。

## 2026-12-15 验收与图片处理

- 性能实验使用 bcrypt 5.0.0（Apache-2.0）、Matplotlib 3.10.8（Matplotlib License，基于 PSF 许可证）、NumPy 2.4.3（BSD-3-Clause）。仅在本地进行测试和绘图，未加入网站运行依赖。图表使用本机 Microsoft YaHei 渲染，仓库未分发字体文件。
- `frontend/tests/brand-assets.mjs` 使用现有 Playwright 与 Edge 的 Canvas 编码器，按原比例生成横幅、登录、空状态、404 与站点图标的 WebP 文件。原始品牌文件及授权范围保持不变。
- 第二轮兼容性复测使用 Playwright 1.65.2（Apache-2.0）管理的 Firefox 159.0（主体 MPL-2.0）、WebKit 27.2（包含 LGPL 与 BSD 许可组件）及其辅助工具。浏览器与工具仅安装在本机测试缓存，未随网站或仓库分发。系统 Edge、Chrome 沿用本机安装及各自许可。

## 2026-12-19 栏目身份与账号安全

沿用 Vue（MIT）、Lucide（ISC，含 Feather MIT 部分）、Element Plus（MIT）、Django（BSD-3-Clause）、DRF（BSD）、cryptography（Apache-2.0 或 BSD-3-Clause）、django-otp（BSD）、PyOTP（MIT）和 Playwright（Apache-2.0）。本机凭据辅助工具调用 Windows DPAPI、.NET 系统随机数生成器和本机 Windows Forms，不分发系统组件。未新增依赖。

## 2026-12-18 官方栏目

- 初稿由站主提供。发布文稿按主题修订，原有品牌 Logo 由站主提供，权属及使用范围不变。文章文末列出参考资料，外部资料按各自许可使用。
- 栏目徽章、头像角标与封面使用项目已安装的 Lucide Vue Next，含 ISC 和 Feather MIT 部分。[许可与版权声明](docs/licenses/lucide.txt)随素材附上。复用现有 Vue、Playwright、系统 Edge 和 Pillow，无新增运行依赖。字体由本机渲染，未分发字体文件。
