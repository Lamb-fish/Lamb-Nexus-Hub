# 文章密码学协议与账号认证

本页中的根目录 `.env` 和 `scripts/rotate_keys.py` 命令只用于开发环境。生产密钥文件、重建顺序和完整数据库恢复使用[部署及运维手册](DEPLOYMENT.md)中的生产脚本。

## 平台签名 LNH-Ed25519-1

普通账号使用平台 Ed25519 私钥，官方栏目使用各自独立的 Ed25519 私钥。签名资料同时包含协议名、文章 ID、作者账号 ID、版本、标题、正文 SHA-256、发布时间、可见性、分类、按顺序保存的标签和封面编号。正文取存储的 Unicode 字符串按 UTF-8 编码后的原始字节，保留换行和组合字符。摘要为小写十六进制。ID 和版本为 JSON 整数，时间统一为 UTC、六位微秒及 `+00:00` 偏移，草稿时间及空封面为 JSON null。

规范字节使用 Python JSON 的 `sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False` 及 UTF-8，无 BOM。Ed25519 直接签这些字节。签名、规范字节和 32 字节原始公钥以标准 Base64 导出。文章写入、修订快照和唯一版本凭据在同一 PostgreSQL 事务内提交。新版本覆盖撤回、再次发布及版主校订。旧协议的当前版本先通过原协议验签，再在升级时签发新凭据。升级之前没有保存凭据的历史版本无法补证当时的发布时间或版本号。

可信登记来自数据库外的活动签名密钥及 `HUB_PAST_SIGNING_PUBLIC_KEYS` 历史公钥列表。`GET /api/signing-keys/` 提供公钥和 SHA-256 指纹。阅读页可以核对和下载当前凭据，作者可选择历史版本。在线验签同时核对内容与登记的版本。文章删除会级联删除站内凭据，先前导出的凭据仍可离线验证。离线核验需要通过可信渠道取得公钥并比对指纹。

```powershell
.\.venv\Scripts\python.exe scripts/verify_receipt.py receipt.json article.md --public-key <已核对的Base64公钥>
```

该签名证明持有平台密钥的一方对这些字节作出签署。作者 ID 是平台记录的账号归属。平台可以代编、重新签署，签名也没有第三方可信时间戳，不能证明作者本人签署或提供作者个人不可否认性。数据库删除、整库回滚、签名私钥失陷需要依靠独立的备份、监控和信任管理处理。

## 栏目密钥与运营身份

栏目签名沿用上面的文章文档。每次授予官方身份时使用 cryptography 生成独立 Ed25519 密钥对，按账号 ID 和公钥指纹分别存放。私钥在专用卷内以随机 nonce 的 AES-GCM 封装，使用现有外部 HUB_ENCRYPTION_KEY，AAD 为下述公钥证书正文。PostgreSQL 只保留公钥、签发方公钥、证书签名与状态。不同栏目不共享文章签名私钥，平台仍是共同的托管与信任边界。

平台签名密钥对 `{"author":账号ID,"public_key":"Base64公钥","purpose":"LNH-column-Ed25519-1"}` 的规范化 UTF-8 字节签名，序列化规则与文章相同。`/api/signing-keys/` 的栏目行提供 author、public_key、issuer、certificate、active 与指纹。离线验证先用独立受信任的平台公钥验证该证书，再核对证书中的账号 ID 和文章作者，最后用栏目公钥验证版本。平台旧公钥需要保留在外部可信列表中。旧文章的平台签名仍按原规则校验，启用时如需更换签名则生成新版本并保存旧凭据。

后台编辑和管理员代运营均使用文章所有者的签名身份。密钥文件缺失、解封失败或证书无效时拒绝写入。服务端可以代表栏目签署，无法据此证明具体自然人曾亲自签字。轮换或迁移见[栏目运营指南](COLUMN_OPERATIONS.md)。

## 身份认证与授权

账号口令使用 Django Argon2id。TOTP 种子以账号 ID 为关联数据，经 AES-GCM 加密后保存。绑定二维码在服务器本地生成。django-otp OATH 按 SHA-1、六位十进制、30 秒时间步校验，允许前后一个时间步。事务中锁定账号资料并严格递增最后使用的时间步。登录、绑定与重新认证分别限流。首次管理员绑定挑战绑定到浏览器匿名 Session，五分钟过期。确认首个动态码后才建立管理员会话。普通成员可以选择启用或关闭，管理员必须启用。

每组八个恢复码，每个含 96 位随机数。服务器只保存带服务端密钥及账号上下文的 HMAC-SHA-256。恢复码与口令配合使用，并在资料行锁内消费。重新生成会使旧组失效。已绑定账号的重新认证需要密码及动态码或恢复码。私密文章和管理写操作需要十分钟内的登录或重新认证。安全中心可查看最近三十条本人登录及认证事件，撤销其他会话会轮换密码哈希并保留当前会话。普通退出删除当前会话。数据库只保存浏览器令牌的 HMAC 索引，切换至本阶段后原有会话需要重新登录。

## 私密文章 LNH-private-v1

私密文章使用独立表，每版以新的 256 位随机 DEK 加密 `{title,summary,body}` 的规范 JSON。AES-256-GCM 的 96 位随机 nonce 在版本表具有唯一约束，碰撞导致事务失败。AAD 为规范 JSON 数组 `["LNH-private-v1",文章ID,所有者ID,版本号]`。独立 256 位 KEK 使用 RFC 3394 AES Key Wrap 封装 DEK，封装算法本身无需 nonce。KEK 指纹、封装后的 DEK、nonce 和带认证标签的密文一起入库。用户接口仅为通过近期认证的所有者解密。受信任的运维命令在重封和恢复时也会解密，以校验完整性。接口以 `private, no-store` 返回，审计仅记录动作与编号。编辑器接收纯文本，历史版本始终采用同一加密格式。私密文章列表仅展示编号和版本。

这是服务端静态数据加密。只持有数据库副本的人仍可看到作者关系、编号、版本数、更新时间和密文长度。拥有服务器执行权限或同时取得 KEK 与数据库的一方能够解密，因此不具备端到端加密属性。所有者已下载或复制的明文由其自行管理。

升级时，旧私密文本记录及连续的历史快照在单一事务中转换为信封密文，日志仅保留旧编号与新编号。存在旧封面、附件或版本序列缺口时，升级命令回滚并报告受影响的编号。既有磁盘页和早期备份仍需按原保密级别保管。

## 密钥轮换与灾备

在受控维护窗口进行轮换。先将数据库与独立保管的密钥配置分别备份，并保留对应版本。以下命令从仓库根目录执行。平台签名私钥、TOTP 加密密钥和私密文章 KEK 都通过服务端环境注入，栏目私钥另存于专用卷，本机配置位于被 Git 忽略的 `.env`。不同应用进程须使用同一版本配置。

```powershell
.\.venv\Scripts\python.exe scripts/rotate_keys.py signing
.\.venv\Scripts\python.exe scripts/rotate_keys.py vault
docker compose -p lambnexushub up -d --force-recreate api web
docker compose -p lambnexushub exec -T api python manage.py rewrap_vault
```

签名轮换只保留旧公钥。KEK 轮换暂保留历史 KEK 供解封，重封命令在单一事务内验证所有版本并替换封装的 DEK，正文密文保持不变。确认在线版本已重封、旧备份能恢复后，可从在线 `HUB_PAST_VAULT_KEKS` 移走退休 KEK，并单独离线保留。此脚本操作本机 dotenv，生产密钥托管系统需实施同等的轮换和权限控制。

下列维护命令需在连接目标数据库的 Django 环境中执行。备份写入新文件，内容为带 Django 签名的密文归档，包含所有者 ID 和用户名。恢复在已有匹配账号的空私密文章表内执行，使用原归档签名密钥及相应 KEK。恢复会逐版验证完整性、检查历史连续性并重置序列，失败时事务回滚。全站灾备另需 PostgreSQL 全库备份和独立保管的密钥。单个归档的完整性验证不提供对旧归档回滚的检测。

```powershell
.\.venv\Scripts\python.exe backend/manage.py vault_archive backup <新归档路径>
.\.venv\Scripts\python.exe backend/manage.py vault_archive restore <归档路径>
```

协议实现复用 [cryptography AEAD](https://cryptography.io/en/latest/hazmat/primitives/aead/) 和 [django-otp OATH](https://django-otp-official.readthedocs.io/en/stable/extend.html)。
