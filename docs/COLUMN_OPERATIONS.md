# 官方栏目登录与运营

## 使用方式

六个首发用户名为 `lamb_official`、`lamb_crypto`、`lamb_security`、`lamb_ai`、`lamb_dev`、`lamb_frontier`。每个账号使用独立密码在 `/auth` 登录。首次登录后建议在账号安全中心修改密码，并在账号设置绑定 TOTP，离线保管恢复码。改密需要当前密码，已绑定时还需动态码或一次性恢复码，其他会话将失效。凭据文件只记录初始值，改密后不会同步。

超级管理员完成密码和 TOTP 认证后，在社区或工作台右上角打开头像，选择栏目。使用创作中心发布或编辑该栏目的文章，用栏目设置管理头像、简介、主题、背景和主页链接。头像菜单中的「返回个人身份」可直接退出代运营。进入栏目需要十分钟内的认证，超时后可先返回个人身份重新认证。切换前保存其他标签页中的草稿，身份变更对同一浏览器会话生效。

只有超级管理员能在用户管理中授予或撤销官方身份。**授予前确认账号归属**，该操作允许超级管理员代管其普通草稿、公开文章和主页。不能授予管理员或版主。撤销不会删除文章或重置登录密码。普通用户不能通过改昵称、提交作者字段或请求切换接口取得官方标识。

## 首次启用

先备份现有库、密钥及已有栏目卷，应用迁移 `community.0008_column_identity`。已有首发栏目无需重建。新环境需先运行 `seed_launch --preview` 和 `seed_launch --apply`。该命令保留安全的未激活状态，密码只能通过独立初始化操作交付。

Windows 本地开发使用仓库根目录的已有虚拟环境。Windows 凭据文件通过 DPAPI 绑定当前操作系统用户及计算机，保存在仓库外的 `%LOCALAPPDATA%\LambNexusHub`。生成使用系统安全随机源，每个密码独立抽取 30 字节，编码为 40 个字符。脚本拒绝覆盖已有凭据文件。

```powershell
.\.venv\Scripts\python.exe backend/manage.py activate_columns
.\scripts\column-access.ps1 -Action Create -EnvironmentName local
.\scripts\column-access.ps1 -Action Local -EnvironmentName local
.\scripts\column-access.ps1 -Action Show -EnvironmentName local -Column lamb_crypto
```

已有文件可直接使用最后一条命令查看指定账号。仅在可信桌面操作，勿共享屏幕。保存在密码管理器后按本机策略处理初始凭据。演练用独立的 `drill` 凭据和 `-Action Drill`，不能与生产混用。

### 已授权的生产发布

核实当前 Compose 项目、站主许可和备份恢复结果。部署新 API 与 Web 镜像，保留数据库和现有独立密钥。共享主机还须在实际生效的 Compose 配置中保留 `column_keys:/home/hub/column-keys` 挂载和顶层卷声明。确认 API 在该目录拥有写权限，根文件系统仍为只读。运行 `python manage.py activate_columns` 预览。首次初始化使用独立的 production 凭据和已核实主机指纹的 SSH 复用连接。

```powershell
.\scripts\column-access.ps1 -Action Create -EnvironmentName production
.\scripts\column-access.ps1 -Action Remote -EnvironmentName production -Socket $ControlPath -Destination $SshDestination
```

脚本匹配项目现有 WSL OpenSSH 复用方式，目标为 `用户名@主机`，套接字为 `/tmp/lnh-临时目录/hub`。Windows 管道经 SSH 标准输入送入 `activate_columns --apply`。其他运维平台可从密码管理器通过受保护标准输入提供六个用户名到独立随机密码的 JSON 映射。严禁用命令行参数、日志、环境模板或 Git 保存密码。

命令只初始化首发批次中尚无可用密码且从未登录、未绑定验证器的账号。发现冲突则取消事务。已设置的密码不变。对使用旧平台签名的现行文章先验签，再保留旧版并用栏目密钥增加一版，正文和原发布时间保持不变。重复执行没有新写入。新授予身份的普通用户沿用原密码和验证器。

## 审计与访问控制

服务端保存管理员登录会话及当前栏目授权记录编号，切换时更换会话标识及 CSRF 令牌。每次请求核对超级管理员身份、TOTP 状态、栏目启用状态和授权记录。使用受限的栏目用户执行请求，不将管理员权限传给栏目。代运营只开放站内阅读、文章和媒体编辑、主页设置、退出及切换。私密文章、后台、认证凭据和双因素配置均不可访问。运营者不会取得栏目密码。管理员工作台的操作日志显示实际操作人、运营身份、动作、对象及时间，正文、口令和动态码不写入审计。

## 备份、恢复与轮换

开发环境与本机 Docker 共享 `.runtime/column-keys`。生产与隔离演练分别使用各自项目的 `column_keys` 卷。先暂停栏目写入，备份数据库，并从**同一部署版本**保存栏目密钥目录和服务端密钥。以下命令在服务器的 POSIX shell 运行，`hub_compose` 使用[共享服务器的 Compose 配置](LAUNCH.md)。目标目录须为已创建、仅运维用户可访问的受保护备份目录。数据库、密钥卷和解封密钥应分开保管。

```sh
umask 077
hub_compose exec -T api python manage.py verify_storage
hub_compose exec -T api tar -C /home/hub/column-keys -cf - . > "$BACKUP_DIR/columns.tar"
sha256sum "$BACKUP_DIR/columns.tar"
```

恢复到新的隔离项目时，先核对可信归档的摘要与内容，准备原解封密钥和受信任公钥列表，再把密钥目录还原到空卷，最后恢复数据库并执行存储验证。不要覆盖生产目录或直接用新密钥替代丢失的旧密钥。

```sh
hub_compose run --rm --no-deps -T api tar -C /home/hub/column-keys -xf - < "$BACKUP_DIR/columns.tar"
hub_compose exec -T api python manage.py verify_storage
```

单栏目轮换使用 `hub_compose exec -T api python manage.py rotate_column_key lamb_crypto`，仅之后的签名使用新密钥，旧公钥和证书留存。轮换后重新备份。终止的数据库事务可能留下未登记的加密文件，这类文件不会自动成为受信任密钥。恢复时切勿用 `down -v` 删除持久卷。
