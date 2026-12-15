# Lamb Nexus Hub V2.0 · 本地验收报告

2026-12-15，Windows 11，上海时间。浏览器、数据库和所有测试请求均限定在本机。Compose 已启动，入口为 [127.0.0.1:8088](http://127.0.0.1:8088/)。站长博客只核对链接地址，未抓取任何投稿站点。

| 验收对象 | 本轮结果 | 证据 |
| --- | --- | --- |
| Vue 生产构建、Django、PostgreSQL | vue-tsc 和 Vite 通过。Nginx 返回的 OpenAPI 与仓库文件一致，共 52 条路径、76 个操作 | [接口定义](../../backend/hub/openapi.json) |
| Edge 159.0.4402.55 | 34 项后端用例和 1 项多步骤浏览器用例通过，45.621 秒 | [完整日志](msedge.txt) |
| Chrome 158.0.8127.108 | 独立重跑多步骤浏览器用例通过，23.913 秒 | [完整日志](chrome.txt) |
| 页面检查 | 29 个截图检查点，未检出横向溢出或失效图片。另存登录和后台截图 | [逐页记录](visual.json) · [截图索引](#页面与交互) |
| 本机 Nginx 实站 | 默认动画下检查桌面、移动各 7 个页面，横向溢出均为 0，未记录页面异常或 HTTP 4xx/5xx，滚动到底阅读进度为 100% | [运行记录](live.json) |
| 本地性能 | 24 次冷上下文首页加载，2,592 条 HTTP 测量记录，1,276 批密码学测量 | [实验环境](environment.json) · [原始样本](#复测与数据) |
| 上线前配置 | 本地 HTTP 配置有 4 条部署警告，尚未验收公网 HTTPS | [Django 检查](deploy-check.txt) |

## 页面与交互

实站截图使用已运行的 Compose、Nginx 和持久数据库。页面展示库中已有的七篇示例文章，来源是可选命令 `seed_readings`。保留原库数据，未在前端硬编码文章或统计。首页访问会正常计入页面访问量。涉及账号、发布、审核、密钥和私密内容的写入均在临时测试环境完成。截图中的测试账号、文章及后台计数只反映当次测试库。

| 页面 | 桌面 1440 × 960 | 移动 390 × 844 |
| --- | --- | --- |
| 实站首页 | [浅色](screens/live-community-1440.png) | [深色](screens/live-community-390.png) |
| 实站文章 | [正文与目录](screens/live-post-1440.png) | [移动阅读](screens/live-post-390.png) |
| 社区首页 | [桌面](screens/home-1440.png) | [移动](screens/home-390.png) |
| 文章探索 | [桌面](screens/explore-1440.png) | [移动](screens/explore-390.png) |
| 博客广场 | [桌面](screens/blogs-1440.png) | [移动](screens/blogs-390.png) |
| 独立博客导航 | [桌面](screens/directory-1440.png) | [移动](screens/directory-390.png) |
| 个人主页 | [桌面](screens/profile-1440.png) | [移动](screens/profile-390.png) |
| 图表与验签 | [桌面](screens/reading-1440.png) | [移动](screens/reading-390.png) |
| 登录 | [桌面](screens/login-1440.png) | [移动](screens/login-390.png) |
| 创作中心 | [桌面](screens/studio-1440.png) | [移动](screens/studio-390.png) |
| 编辑器 | [桌面](screens/editor-1440.png) | [移动](screens/editor-390.png) |
| 账号设置 | [桌面](screens/account-1440.png) | [移动](screens/account-390.png) |
| 安全中心 | [桌面](screens/security-1440.png) | [移动](screens/security-390.png) |
| 私密文章 | [桌面](screens/private-1440.png) | [移动](screens/private-390.png) |
| 接口文档 | [桌面](screens/docs-1440.png) | [移动](screens/docs-390.png) |
| 404 | [桌面](screens/404-1440.png) | [移动](screens/404-390.png) |
| 搜索无结果 | [桌面](screens/empty-1440.png) | [移动](screens/empty-390.png) |
| 管理工作台 | [桌面](../preview/admin.png) | [移动](screens/admin-390.png) |
| 接口错误与重试 | — | [503 提示](screens/error-390.png) |

- 两个独立用户会话完成注册、登录后进入本人博客、修改资料、头像上传、保存与重置主题、独立退出。检查四套主题、深浅色持久化、搜索快捷键、分类筛选、关注动态、点赞收藏及取消、站点提交与审核。
- 浏览器实际导入和导出 Markdown、上传图片、发布、跨用户评论及回复、撤回、恢复旧版本并删除。检查冷启动 Mermaid、KaTeX、代码高亮和复制、目录、验签面板、私密文章版本回读。后台完成首次绑定、登录、图表、侧栏、标签页、分页、审核、举报、文章和评论管理、分类标签、公告及维护入口检查。
- 公开页面覆盖 360、390、768、1024、1440 px。Playwright 使用系统 Edge 和 Chrome 无头模式，均为 Chromium。移动检查采用视口模拟，未覆盖 iOS/Android 真机、Safari 或 Firefox。截图回归启用减少动态效果，实站检查保留默认动画。
- 仅在临时库的浏览器测试中，由 Playwright 一次性返回 503 验证错误界面，点击「重新加载」后从真实 API 取得列表。快速跳页时 Django 测试服务器记录部分 Broken pipe，原日志保留。首次回归因保存提示与新增空状态都使用 status 而定位不唯一，已按文案定位并完整重跑。

### 本轮修正

横幅按原比例输出 780、1560、2172 像素宽的 WebP。登录、空状态、404 和站点图标使用同一批用户素材，未重绘或裁切原图。保留星海雾蓝、奶油暖白和三栏社区布局。调整窄屏操作区、深色对比度、正文行距、目录和签名面板。限制社区主区域的样式作用域，消除 Swagger 的额外留白。

首页入口直接加载，其余页面按路由分包。会话初始化与公开页数据并行，受保护页面等待会话确认。首次渲染跳过切页淡入，后续站内跳转保留过渡。横幅离屏暂停粒子动画，标签页隐藏时暂停运行时间刷新。Nginx 仅压缩静态资源。正文与评论独立处理加载失败，私密文章首次保存后即保留新 ID，避免列表刷新失败时再次新建。

## 首页性能

[原始记录 · 调整前](before.json) · [调整后](after.json) · [采样脚本](../../frontend/tests/first-load.mjs)

每阶段每个尺寸使用 6 个全新 Edge 上下文，依次访问本机 Nginx，未限速。等待文章行与横幅解码后再等 700 ms，读取最后一条最大内容绘制（LCP）和首次内容绘制（FCP），按中位数汇总。资源体积是 Resource Timing 中 encodedBodySize 的总和，不含入口 HTML、请求头或响应头。不同上下文仍可能共享系统和服务端缓存。

| 视口 | 横幅字节 前 → 后 | 首屏资源字节 前 → 后 | LCP 毫秒 前 → 后 | FCP 毫秒 前 → 后 |
| --- | ---: | ---: | ---: | ---: |
| 1440 | 2,465,331 → 143,012 | 2,679,695 → 243,452 | 292 → 108 | 74 → 108 |
| 390 | 2,465,331 → 46,264 | 2,679,695 → 146,705 | 232 → 90 | 64 → 90 |

首屏资源体积分别减少 90.9% 和 94.5%。两种视口的 LCP 中位数下降，FCP 分别增加 34 和 26 ms。优化后首个桌面样本的 LCP 和 FCP 均为 908 ms，已纳入统计。样本量有限，本机回环结果无法预测公网或低端设备表现。Vite 对编辑器、管理台等异步大块仍给出超过 500 kB 的提示。

![首页两种视口前后对照](first-load.png)

## 功能和安全回归

| 检查项 | 方法与结果 |
| --- | --- |
| SQL 参数绑定与搜索范围 | 在 Django 执行器检查带引号、下划线和百分号的普通检索词，仅通过绑定参数传入。仅命中字面量对应的公开文章，不返回同名草稿。分页 12 + 4 篇无重复。 |
| Markdown 与 XSS 防护 | 关闭原始 HTML，收紧 DOMPurify 的 HTML 和 SVG 规则。浏览器净化断言、公式、图表及代码复制同时通过。 |
| CSRF、Session、限流 | 注册登录及会话轮换通过。登录后对文章、私密文章、安全中心、TOTP 缺失 CSRF 的写入均返回 403 和 no-store。登录超过测试阈值返回 429 和 Retry-After，窗口过期后恢复。 |
| 权限与会话失效 | 普通用户管理入口、跨账号写入、草稿与私密历史隔离、管理员角色限制通过。修正停用后再启用账号可能恢复旧会话的问题，未活跃的旧浏览器会话复测仍未登录。当前停用操作会遍历有效数据库会话，大规模部署需另测耗时。 |
| 双因素和近期认证 | 管理员在完成绑定前无完整会话。动态码重放、恢复码复用被拒。检查 Secret 密文和恢复码摘要。近期认证拒绝未来时间及超时，补齐拒绝响应的缓存控制。 |
| 文件和外链 | 验证头像、文章图、站点截图、背景的解码、重编码和可见性。拒绝无截图投稿、不允许的协议、含凭据地址、本地地址字面量和无效端口。主题输入仅接受允许的配置。未访问投稿链接。 |
| Ed25519 | 改动正文、标题、作者、版本、可见性、发布时间或公钥均无法验签。签名异常时版本和修订一起回滚。换钥后新旧版本均可核验。平台签名证明平台对特定版本的签署，不能证明作者本人持有签名私钥。 |
| 私密文章与密钥 | 测试库序列化检查标题、摘要、正文未以明文出现，公开检索无命中。不同版本的封装密钥和 nonce 不同，密文、作者、版本或文章 ID 变化及错误 KEK 均导致解密失败。跨用户访问拒绝，测试库重封、备份及恢复通过。独立临时配置验证旧签名私钥不保留、历史公钥匹配、旧 KEK 可供重封。未轮换运行站点的密钥。 |

[新增回归用例](../../backend/community/test_validation.py) · [权限测试](../../backend/community/test_console.py) · [协议测试](../../backend/community/test_security.py) · [临时密钥轮换结果](key-rotation.txt) · [密码学边界](../SECURITY_PROTOCOLS.md)

私密文章使用服务端静态加密，服务端在授权后可解密。结果仅覆盖本项目受控测试数据、已列路径和断言，未进行公网探测。Django 部署检查 W004、W008、W012、W016 分别涉及 HSTS、HTTPS 重定向、Session 与 CSRF Cookie 的 Secure 标记。当前 Compose 仅本机 HTTP，未开启这些选项。

## 接口性能

宿主机 Windows 11 10.0.26300，Intel Core Ultra 9 275HX，24 个逻辑处理器，约 63.4 GiB 内存。Python 3.13.14、Django 5.2.20、DRF 3.18.3、psycopg 3.3.9、Docker 29.5.2 和 PostgreSQL 16.15。脚本仅允许 127.0.0.1 与测试库。使用 Django LiveServerTestCase 和本机 PostgreSQL，测量包含 HTTP 请求与响应体读取，未经过 Nginx 或生产应用服务器。

- 100、1,000、5,000 篇文章，正文均为 2,048 字节 ASCII。详情目标按正常流程签名发布，其余文章批量创建供列表查询，无互动行。关键词 Benchmark 匹配全部文章。
- 1、4、8 个并发客户端各持不同测试用户的 Session，每组每个客户端预热一次并检查总数或验签结果，然后同步连续读取，共 48 次有效测量。每阶段 27 组、1,296 次，前后均无非 200 响应。每组吞吐量按首请求发起至末响应结束的墙钟时间计算。
- 最新列表与检索先按权限、筛选和排序选取当页主键，再聚合该页互动数据。热度排序仍先计算全量排名。每种配置测一次，P50 取中位数，P95 取排序后第 ⌈0.95n⌉ 项。未模拟真实流量分布、大量互动、持续写入或公网延迟。

**5,000 篇、8 个并发会话**

| 接口 | P50 毫秒 前 → 后 | P95 毫秒 前 → 后 | 请求/秒 前 → 后 |
| --- | ---: | ---: | ---: |
| 最新文章 | 94.62 → 66.66 | 120.00 → 84.83 | 78.97 → 118.57 |
| 关键词搜索 | 94.58 → 72.18 | 116.85 → 93.68 | 79.87 → 102.49 |
| 已签名详情 | 55.35 → 54.78 | 69.70 → 76.33 | 137.34 → 134.66 |

此组最新文章与搜索的中位耗时下降约 29.6%、23.7%。详情 P95 上升 6.62 ms。100 篇、8 并发时最新文章 P50 从 66.85 升至 69.07 ms，说明本轮改善集中在较大列表。短时单轮测试无法区分调度抖动和稳定差异。

![优化后的三种接口在各规模和并发下的 P50 与 P95](api.png)

## 密码学实验

cryptography 51.0.1，OpenSSL 4.1.1，bcrypt 5.0.0，argon2-cffi 25.1.0。使用临时随机输入、密钥和 Python perf_counter_ns，每组丢弃两批预热。口令派生每组 12 次、每批 1 次，其余每组 40 批、每批 25 次。下表是每批平均单次耗时的中位数，批次 P95 见 [汇总表](crypto-summary.csv)。

| 算法 | 参数 | 单次中位数 |
| --- | --- | ---: |
| PBKDF2-HMAC-SHA256 | 600,000 次，16 B 盐，32 B 输出 | 174.05 ms |
| bcrypt | cost 12，盐预生成 | 187.02 ms |
| Argon2id | t=2，m=102,400 KiB，p=8，16 B 盐，32 B 输出 | 40.23 ms |
| ECDSA P-256 + SHA-256 | 384 B 消息，预生成密钥 | 签名 16.65 µs，验签 47.87 µs |
| Ed25519 | 384 B 消息，预生成密钥 | 签名 20.26 µs，验签 62.29 µs |

同一轮使用 24 B 随机口令与固定测试盐。这些参数的计算量和内存成本不同，耗时排名不能用于推断安全强度。验签输入使用预先签好的消息。

| 正文字节数 | AES-128-GCM 加密 / 解密 µs | AES-256-GCM 加密 / 解密 µs |
| --- | ---: | ---: |
| 1,024 | 0.664 / 0.548 | 0.626 / 0.516 |
| 16,384 | 2.424 / 1.988 | 2.292 / 2.176 |
| 65,536 | 7.196 / 6.898 | 11.736 / 7.790 |

每次加密计入新 12 B 随机 nonce 的生成，解密重复使用同一条合法密文。两种密钥长度使用相同 AAD。小尺寸差距接近测量波动，64 KiB 的 AES-256-GCM 加密在本次运行中较慢。

![口令、签名和加密算法中位耗时](crypto.png)

### 签名与信封加密的额外耗时

签名基线计算正文 SHA-256 和规范化编码，比较加入 Ed25519 签名后的耗时。私密写入基线为标题、摘要与正文的 JSON 编码，比较额外生成随机 32 B DEK、12 B nonce、AES 密钥封装及 AES-256-GCM 加密后的耗时。读取包含解封、认证解密和 JSON 解析。表中增量是两组中位数之差。

| 正文 | 摘要编码 → 含签名 µs | 签名增量 µs | 编码 → 含信封加密 µs | 加密增量 µs | 私密读取 µs |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 KiB | 3.258 → 26.112 | 22.854 | 2.866 → 4.964 | 2.098 | 3.594 |
| 16 KiB | 6.950 → 27.878 | 20.928 | 24.358 → 29.324 | 4.966 | 11.310 |
| 64 KiB | 21.020 → 42.570 | 21.550 | 107.330 → 113.670 | 6.340 | 36.068 |

正文增长时，签名输入中的正文摘要长度保持不变，本轮签名增量约 21–23 µs。私密写入的基线编码成本随正文增长。本节只计内存中的运算，未包含权限、事务、数据库、密钥读取或网络开销。HTTP 详情保持验签开启，未用关闭保护的接口估算线上百分比。

![规范化、签名与信封开销](overhead.png)

## 复测与数据

[环境](environment.json) · [密码学原始批次](crypto.csv) · [HTTP 优化前](http-before.csv) · [HTTP 优化后](http-after.csv) · [HTTP 全部 54 组汇总](http-summary.csv) · [截图目录](screens/)

在仓库根目录使用已有环境。依赖版本见上文，绘图环境为 Matplotlib 3.10.8、NumPy 2.4.3 和 Microsoft YaHei。浏览器脚本依赖本机安装的对应通道。实站与首屏脚本要求本地首页已有公开文章。复跑会更新同名文件，留档前先复制原始结果。保留的 before 文件来自调整前实测，当前代码只能复测调整后的实现。

```powershell
docker compose -p lambnexushub up -d --build --wait
Push-Location frontend
npm run build
node tests/live.mjs
node tests/first-load.mjs after
Pop-Location
$env:HUB_BROWSER_CHANNEL='msedge'
$env:HUB_REVIEW='1'
$env:HUB_CAPTURE_ADMIN='1'
.\.venv\Scripts\python.exe backend/manage.py test community.tests community.test_profiles community.test_discovery community.test_console community.test_publishing community.test_security community.test_validation community.browser_checks --noinput -v 2
Remove-Item Env:HUB_REVIEW,Env:HUB_CAPTURE_ADMIN
$env:HUB_BROWSER_CHANNEL='chrome'
.\.venv\Scripts\python.exe backend/manage.py test community.browser_checks --noinput -v 2
$env:HUB_BENCH_STAGE='after'
.\.venv\Scripts\python.exe backend/manage.py test community.performance_checks --noinput
.\.venv\Scripts\python.exe scripts/crypto_bench.py
python scripts/plot_bench.py
docker compose -p lambnexushub exec -T api python manage.py check --deploy
```

[浏览器流程](../../frontend/tests/browser.mjs) · [逐页断言](../../frontend/tests/review.mjs) · [实站检查](../../frontend/tests/live.mjs) · [并发采样](../../backend/community/performance_checks.py) · [密码学采样](../../scripts/crypto_bench.py) · [绘图与汇总](../../scripts/plot_bench.py)
