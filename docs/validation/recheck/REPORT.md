# Lamb Nexus Hub V2.0 · 功能、安全、兼容性与性能复测

2026-12-15，上海时间。以下数据来自本次独立复测。[上次验收记录](../REPORT.md) 与基线样本保留在上级目录。

**结论**　39 项后端用例与 Edge 多步骤浏览器用例通过，Chrome 单独重跑该浏览器流程通过。四种浏览器通道的公开页面检查共 56 个检查点通过。3,888 次读取全部返回 200，180 次创建全部返回 201。新增的密钥配置检查能在执行 Django 系统检查时拒绝长度错误和重复用途。当前本机 HTTP 环境有四条部署警告，未验证公网运行条件。

## 1. 范围和可追溯性

- Windows 11 10.0.26300，Intel Core Ultra 9 275HX，24 个逻辑处理器，约 63.4 GiB 内存。Python 3.13.14、Django 5.2.20、DRF 3.18.3、psycopg 3.3.9、PostgreSQL 16.15、Docker 29.5.2、Node 24.11.0、Playwright 1.65.2。详见[采样环境](environment.json)、[前端构建](build.txt)、[后端重建](api-build.txt)。
- 所有测试目标位于本项目本机环境。业务写入、权限与并发回归使用 Django 自动创建和销毁的 PostgreSQL 测试库。实际页面通过本机 Nginx 8088 端口检查，访问按网站原有规则计数。站长外链仅核对地址，未抓取投稿站点。临时密钥实验未改动本机站点的 .env。
- [Edge 与 Django 最终日志](msedge.txt) 共 40 项，耗时 36.056 秒。[Chrome 回归](chrome.txt) 重跑其中一项多步骤浏览器用例，耗时 28.626 秒。快速跳页时 Django 测试服务器记录了 Broken pipe，原日志保留。Vue 类型检查和正式构建通过，仍有异步分包大于 500 kB 的构建提示。
- 访问量、公开文章和账号以运行时数据库为准。浏览器测试库预置示例文章供交互操作。仅本机测试代码计时，不导出正文、密码、Cookie 或密钥。

## 2. 需求与测试证据

| 检查领域 | 本次执行与结果 |
| --- | --- |
| 账号与个人博客 | 双会话注册自动建博客，登录回本人主页，头像、昵称、简介、外链持久化，退出互相独立。密码存储与 Argon2id 断言通过。 |
| 发布与互动 | 创建、编辑、版本冲突、草稿、发布、撤回、历史恢复、删除、分类标签、封面、跨账号评论回复、点赞收藏关注及取消、唯一性回归通过。 |
| 创作与阅读 | Markdown 导入导出、上传、KaTeX、Mermaid 冷启动、代码高亮与复制、目录和阅读进度通过。编辑与阅读两处测试均确认示例 iframe 作为文字保留，DOM 无对应元素。此项属于 XSS 防护回归，覆盖指定渲染样本。 |
| 发现与主题 | 最新、热门、关注动态、搜索快捷键、站点投稿和精选审核、统计持久化、四套主题独立保存和恢复通过。 |
| 管理台 | 角色隔离、后台入口、标签页、报表、列表搜索与分页、文章修订、评论、审核、举报、公告、审计和 Django 维护入口通过。 |
| SQL 参数与搜索权限 | 对含引号、下划线和百分号的普通搜索词检查 ORM 执行参数及匹配范围，值保持参数绑定，同名草稿不公开，两页 16 行无重复。 |
| CSRF、Session、限流 | 缺 CSRF 的写操作被拒绝，登录轮换、注销后旧会话失效、停用再启用、撤销其他会话通过。模拟 HTTPS 且启用安全 Cookie 配置时，检查 Session 的 Secure、HttpOnly、SameSite=Lax 及 CSRF 的 Secure。登录限流返回 429、Retry-After，过期后恢复。 |
| IDOR 与权限提升 | 普通成员不得管理站点、修改他人文章或读取他人草稿、私密正文与版本，管理员不能通过角色接口提权。私密文章仅限所有者，未通过近期认证或会话时间在未来时拒绝操作。 |
| 双因素认证 | 管理员初次绑定前无完整权限，二维码和动态码流程、重放拒绝、一次性恢复码、Secret 密文与恢复码摘要通过。 |
| 上传与外链 | 无效图片、超过字节或像素限制的上传被拒。验证解码、重编码、去重、图片所有权与撤回后的访问范围。站点截图必填，外链拒绝无效协议、内嵌凭据、本地地址字面量和异常端口。 |
| Ed25519 | 正文、标题、作者、版本、发布时间、可见性或公钥变动时验签失败。签名异常回滚，密钥轮换后历史版本仍可验证。平台签署版本不证明作者本人签名。 |
| AES-256-GCM 与密钥 | 检查测试库序列化记录、审计与搜索无指定私密明文。不同版本的 nonce 和封装密钥不同。密文、绑定身份或版本变化及错误 KEK 导致解密失败。重封、备份、恢复、旧格式转换和加密失败事务回滚通过。服务端持有解密能力，保护范围为静态数据。 |

[参数与 CSRF](../../../backend/community/test_validation.py) · [文章与上传](../../../backend/community/test_publishing.py) · [账号](../../../backend/community/test_profiles.py) · [外链与主题](../../../backend/community/test_discovery.py) · [权限](../../../backend/community/test_console.py) · [密码学与认证](../../../backend/community/test_security.py) · [本轮新增断言](../../../backend/community/test_acceptance.py) · [协议说明](../../SECURITY_PROTOCOLS.md)

### 修正与复测记录

1. [首次运行](initial.txt)显示，Django 检查未识别测试配置中 5 种密钥字段长度错误和 4 种重复配置。[新增系统检查](../../../backend/community/checks.py) 在检查及正常迁移流程里验证当前和历史配置，只显示变量名称和错误类别。E001 对应编码或长度，E002 对应重复值。检查无法单凭字节判断任意公钥的来源是否可信。[运行配置检查](check.txt)通过。[独立临时配置](rotation.txt)连续轮换两次，核对历史公钥、旧 KEK 和旧签名种子的清理。
2. 首轮 HTTPS 用例缺同源 Origin，返回 403。补齐后[第二次运行](focused.txt)的退出请求使用不支持的表单格式，返回 415。请求与实际前端保持一致后，[新增五项用例](contracts.txt)全部通过。未放宽 CSRF 或解析规则。
3. [部署检查](deploy.txt)保留 W004、W008、W012、W016。当前 HTTP 服务未启用 HSTS、HTTPS 重定向、Session 和 CSRF 的 Secure 标志。模拟 HTTPS Cookie 测试只验证配置开启时的行为。未测试实际 TLS 终止或公网环境。

## 3. 浏览器兼容性

| 通道 | 本机公开页面 | 账号、创作与后台 | 实站截图 |
| --- | --- | --- | --- |
| Edge 159.0.4402.55 | [14 / 14](msedge-live.json) | 通过 | [桌面首页](screens/msedge-live-community-1440.png) · [移动阅读](screens/msedge-live-post-390.png) |
| Chrome 158.0.8127.108 | [14 / 14](chrome-live.json) | 通过 | [桌面首页](screens/chrome-live-community-1440.png) · [移动阅读](screens/chrome-live-post-390.png) |
| Playwright Firefox 159.0 | [14 / 14](firefox-live.json) | 未在此通道运行 | [桌面首页](screens/firefox-live-community-1440.png) · [移动阅读](screens/firefox-live-post-390.png) |
| Playwright WebKit 27.2 | [14 / 14](webkit-live.json) | 未在此通道运行 | [桌面首页](screens/webkit-live-community-1440.png) · [移动阅读](screens/webkit-live-post-390.png) |

四个通道各运行 1440 × 960 浅色、390 × 844 深色。依次检查首页、阅读、探索、博客广场、导航、接口文档和未登录访问创作中心时的登录跳转，并验证滚动到底进度为 100%。全部检查点横向溢出为 0，最终实站脚本没有记录 HTTP 4xx/5xx 或页面脚本异常。Edge、Chrome 另覆盖 360、768、1024 px。视口模拟无法替代真机，WebKit 通道不等同于 Safari 浏览器。

[WebKit 首次日志](webkit-first.txt)与[Firefox 首次日志](firefox-first.txt)均显示首页等待文章超时，WebKit 单独检查时观察到 502。为本机浏览器进程明确配置回环直连并检查首页状态码后复跑通过，系统代理设置未变。[浏览器脚本](../../../frontend/tests/live.mjs) · [16 张截图](screens/)

## 4. 接口读取实验

[三轮原始数据一](http-run1.csv) · [二](http-run2.csv) · [三](http-run3.csv) · [逐轮汇总](http-summary.csv) · [合并汇总](combined.csv) · [采样代码](../../../backend/community/performance_checks.py)

三轮分别耗时 [27.078 秒](run1.txt)、[26.667 秒](run2.txt)、[26.636 秒](run3.txt)。每轮重建临时数据库，测试 100、1,000、5,000 篇文章与 1、4、8 个独立用户会话的组合。每组分别请求最新列表、关键词搜索、签名详情。每客户端预热一次，检查总数或验签状态后同步开始，每组 48 次有计时的请求，共 3 × 27 × 48 = 3,888 次。

数据为 2,048 字节 ASCII 正文，标题全部匹配同一搜索词。详情使用真实签名文章，列表其他行批量插入，无互动记录。客户端在本机通过 HTTP 访问 Django 测试服务器，含响应体读取。每组汇总 144 次观测，P50 取中位数，P95 取升序第 ⌈0.95n⌉ 项。吞吐量为总请求数除以三轮该组首发至末响应的总时长。

**5,000 篇文章下的结果**　各列均为 P50 / P95，单位为毫秒。

| 并发会话 | 最新列表 | 关键词搜索 | 验签详情 |
| ---: | ---: | ---: | ---: |
| 1 | 30.30 / 50.68 | 41.30 / 62.85 | 26.29 / 49.46 |
| 4 | 37.10 / 54.80 | 48.09 / 71.81 | 34.20 / 53.30 |
| 8 | 68.20 / 89.74 | 75.09 / 107.77 | 57.07 / 81.38 |

8 并发时三项吞吐量分别为 111.19、95.60、127.29 请求/秒。100、1,000、5,000 篇时，8 并发搜索 P95 分别为 92.61、104.50、107.77 ms，最新列表 P95 为 90.26、92.28、89.74 ms。5,000 篇、8 并发搜索 P50 在三轮中分别为 71.04、71.94、91.68 ms，第三轮较慢，合并数据包含全部样本。当前测试未覆盖稀疏搜索、大量互动、持续混合读写、公网网络或生产服务器容量上限。

![三轮合并后的接口延迟](api.png)

## 5. 密码学微基准

[原始批次](crypto.csv) · [P50 及 P95](crypto-summary.csv) · [实验程序](../../../scripts/crypto_bench.py)

cryptography 51.0.1、OpenSSL 4.1.1、bcrypt 5.0.0、argon2-cffi 25.1.0。每组先执行两批预热，使用 perf_counter_ns 记录。口令每组 12 批、每批 1 次，其他每组 40 批、每批 25 次。共 1,276 批，下表为批内单次平均耗时的中位数。

| 口令或签名算法 | 参数 | 中位耗时 |
| --- | --- | ---: |
| PBKDF2-HMAC-SHA256 | 600,000 次、16 B 盐、32 B 输出 | 177.09 ms |
| bcrypt | cost 12，预生成盐 | 180.51 ms |
| Argon2id | t=2，m=102,400 KiB，p=8，16 B 盐、32 B 输出 | 41.55 ms |
| ECDSA P-256 + SHA-256 | 384 B 消息 | 签名 17.218 µs，验签 45.048 µs |
| Ed25519 | 384 B 消息 | 签名 20.346 µs，验签 59.900 µs |

口令为随机 24 B，盐在单次实验中固定。参数及内存开销不同，不能按速度推断安全强度。签名密钥预生成，验签使用已签消息。GCM 加密计入每次生成新 12 B nonce，解密重复读取已有合法密文。

| 正文 | AES-128-GCM 加密 / 解密 µs | AES-256-GCM 加密 / 解密 µs |
| --- | ---: | ---: |
| 1 KiB | 0.604 / 0.496 | 0.616 / 0.512 |
| 16 KiB | 2.540 / 2.120 | 2.744 / 2.218 |
| 64 KiB | 7.210 / 7.042 | 8.052 / 7.626 |

![口令、签名及 AES 对比](crypto.png)

### 纯计算增量

签名基线计算正文 SHA-256 与规范化编码。加密基线编码标题、摘要、正文，信封路径另生成随机 32 B DEK 和 12 B nonce、封装密钥及执行 AES-256-GCM。下表用相同输入的两组中位数相减。

| 正文 | 摘要编码 → 加签 µs | 签名增量 µs | JSON 编码 → 信封加密 µs | 加密增量 µs |
| --- | ---: | ---: | ---: | ---: |
| 1 KiB | 3.252 → 24.922 | 21.670 | 3.086 → 5.062 | 1.976 |
| 16 KiB | 6.882 → 28.252 | 21.370 | 24.966 → 29.788 | 4.822 |
| 64 KiB | 17.924 → 41.686 | 23.762 | 98.338 → 110.748 | 12.410 |

![计算增量对照](overhead.png)

### 带数据库的实际创建步骤

[计时脚本](../../../backend/community/write_measurements.py) · [创建日志](write-test.txt) · [180 条原始记录](writes.csv) · [分组统计](write-summary.csv)

使用 DRF APIClient、真实 Session、CSRF 和 PostgreSQL 事务。两路径交替使用等长随机十六进制正文，每组先预热两次，再执行 30 次。每组预热末次和测量末次均回读核对正文，公开文章同时核对验签。计时包装调用原有函数，未关闭任何保护。总时间包括请求编码、业务处理及事务，不含 HTTP 网络。分步计时包括签名与 SignedVersion 写入，或加密与 PrivateVersion 写入。公开路径后续回填文章签名字段的写入计入总时间。占比是每次分步耗时除以同次请求耗时后取中位数。

| 操作 | 正文 | 请求 P50 / P95 ms | 分步 P50 ms | 分步占比 P50 |
| --- | ---: | ---: | ---: | ---: |
| 公开发布 | 1 KiB | 16.34 / 19.54 | 1.190 | 7.24% |
| 公开发布 | 16 KiB | 18.28 / 21.97 | 1.308 | 7.36% |
| 公开发布 | 64 KiB | 21.50 / 28.01 | 1.457 | 7.08% |
| 私密保存 | 1 KiB | 11.40 / 13.05 | 1.390 | 12.09% |
| 私密保存 | 16 KiB | 12.36 / 15.70 | 1.847 | 15.09% |
| 私密保存 | 64 KiB | 15.77 / 19.89 | 3.622 | 21.64% |

签名输入携带固定长度的正文摘要，本轮纯签名增量约 21–24 µs。私密路径需要加密和保存完整密文，分步占比随正文增大。业务步骤包含 ORM 和数据库操作，不能把整段时间都归因于密码算法。两条路径的校验、表结构和写入次数不同，不能从总耗时差推算算法性能。

![请求、分步与占比](writes.png)

## 6. 复测命令

在仓库根目录使用已有环境，复跑前先保留本目录副本，避免覆盖同名文件。实站检查依赖本地已有公开文章。Matplotlib 3.10.8 与 NumPy 2.4.3 使用本机绘图环境，图表由 [plot_bench.py](../../../scripts/plot_bench.py) 从 CSV 生成。首次处理写入数据时汇总脚本误把单次写入当作并发分组，已按字段区别处理并用同一批原始样本重新绘图。

```powershell
$python='.\.venv\Scripts\python.exe'
$env:HUB_RECHECK='1'
docker compose -p lambnexushub up -d --build --wait
Push-Location frontend
npm run build
foreach ($channel in 'msedge','chrome','webkit','firefox') {
    $env:HUB_BROWSER_CHANNEL=$channel
    node tests/live.mjs
}
Pop-Location
$env:HUB_BROWSER_CHANNEL='msedge'
& $python backend/manage.py test community.tests community.test_profiles community.test_discovery community.test_console community.test_publishing community.test_security community.test_validation community.test_acceptance community.browser_checks --noinput -v 2
$env:HUB_BROWSER_CHANNEL='chrome'
& $python backend/manage.py test community.browser_checks --noinput -v 2
& $python scripts/crypto_bench.py
foreach ($run in 'run1','run2','run3') {
    $env:HUB_BENCH_STAGE=$run
    & $python backend/manage.py test community.performance_checks.HTTPMeasurements --noinput
}
& $python backend/manage.py test community.write_measurements --noinput
python scripts/plot_bench.py
docker compose -p lambnexushub exec -T api python manage.py check --deploy
```
