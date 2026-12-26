# Lamb Nexus Hub V2.0 部署与运维手册

**已启用官方栏目的环境**需要在数据库归档之外单独备份 API 的 `column_keys` 持久卷及外部密钥。升级、轮换和恢复步骤见[栏目运营指南](COLUMN_OPERATIONS.md)。只恢复数据库和旧版环境配置会导致栏目无法继续签名。

适用版本为本仓库的 Django 5.2、PostgreSQL 16、Gunicorn、Vue 生产构建与 Nginx。本文面向单机 Docker Compose。演练记录见 [2026-12-15 实测](operations/REPORT.md)。所有命令从仓库根目录运行。示例域名只作占位。生产主机需使用自己的域名、证书、存储和访问控制。

共享服务器先在授权的 SSH 会话中检查资源、已有服务、监听地址和项目名。可用 `ssh -T <已确认的主机别名> 'sh -s' < scripts/remote-readonly.sh`（Bash）。该脚本不会使用 sudo，输出可能包含内部服务名，仅限受控存储。已有同名项目、卷或端口时先确认归属，不要直接套用默认配置。域名和公网权限待定时保留回环绑定，只通过 SSH 本地转发访问。实际部署应记录所用的所有 Compose 覆盖文件，并在重建、备份恢复和更新中保持一致。

## 1. 环境边界

| 项目 | 本地开发 | 本机 HTTPS 演练 | 生产 |
| --- | --- | --- | --- |
| Compose | compose.yaml | compose.production.yaml | compose.production.yaml |
| 项目名 | lambnexushub | lnh-drill | lnh-production |
| 配置 | .env | .runtime/drill | .runtime/production |
| 入口 | 127.0.0.1:8088 | localhost:18080 → 18443 | 初始只绑定 127.0.0.1 的 80 与 443 |
| HTTPS | 本机 HTTP | 7 天临时证书 | 运维提供有效域名证书及完整证书链 |
| PostgreSQL | 回环 55432 | 仅容器网络 | 仅容器网络 |
| Cookie | 允许开发 HTTP | Secure | Secure |
| HSTS | 关闭 | 300 秒，仅本站 | 初始 3,600 秒，仅本站 |
| 密钥 | 本地 .env | 演练专用 | 专用只读挂载文件 |

三个项目各有独立数据卷。不要把两个 Compose 文件叠加，不要把开发 .env 复制给生产，也不要在生产执行 seed_readings。已有加密数据迁移必须同时保留匹配的密钥材料，见第 6 节。公开部署需要额外的域名和网络授权。本次只在本机演练。

### 前置条件

- Docker Engine 和带 `up --wait` 的 Compose 插件。宿主机运维脚本使用 Python 3.13、cryptography、python-dotenv，演练另用 pyotp，均在 backend/requirements.txt 中。已有项目虚拟环境可直接复用。
- 以下 Linux 示例假设仓库位于 /srv/lamb-hub，当前运维账号有 Docker 权限。宿主机必须限制 Docker 守护进程访问。Windows 下对应的 Python 路径为 `.\.venv\Scripts\python.exe`。
- 确认 DNS、时间同步、磁盘余量、防火墙、证书续期、备份存储和恢复负责人。备份恢复需要同时容纳旧库、新库及解密后的临时归档。
- 仅首次缺少环境时执行以下命令。日常更新使用锁定的依赖版本。

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
docker compose version
```

## 2. 开发和本机演练

开发站点按 [README](../README.md) 启动。开发使用 HTTP 及回环端口，开发配置执行 check --deploy 仍会给出四项 TLS 提醒。正式启动由 HUB_ENV=production 明确选择安全配置，缺少必要文件会中止，不读取开发 .env。

Windows PowerShell 演练命令如下。第一次运行 init 创建新目录，已有目录会拒绝覆盖。证书只供该演练使用，不需要导入系统信任库。浏览器直接打开会提示证书不受系统信任。测试脚本固定连接 localhost 并针对该证书校验主机名与 TLS。

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py scripts/production.py init --drill
$dc = @('compose','--env-file','.runtime/drill/compose.env','-f','compose.production.yaml')
docker @dc config -q
docker @dc up -d --build --wait
docker @dc ps
docker @dc exec -T web nginx -t
docker @dc exec -T api python manage.py check --deploy
& $py scripts/https_drill.py
docker @dc exec -T api python manage.py verify_storage
& $py scripts/database.py backup --drill
$archive = (Get-ChildItem .runtime/drill/backups/*.pgenc | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
& $py scripts/database.py restore --drill --archive $archive --target hub_restore_exercise
```

脚本会在演练库中注册随机用户、绑定 TOTP、创建公开与私密文章。再次恢复请换一个空闲库名。演练用完执行 `docker @dc down` 即可保留数据卷。证书过期需在受控环境重新签发并替换 tls 下的文件，再执行 nginx -t 和 reload。不要向现有数据卷配一套新密钥。

## 3. 生产初始化与发布

在具有明确访问权限的 Linux 主机执行。先确认没有遗留 HUB_* shell 变量覆盖 Compose 配置。生成器仅创建本地文件，不访问证书平台、不开放端口。init 拒绝覆盖已有目录。

```bash
cd /srv/lamb-hub
umask 077
.venv/bin/python scripts/production.py init --host community.example.org
install -m 0644 /secure/cert/fullchain.pem .runtime/production/tls/fullchain.pem
install -m 0600 /secure/cert/privkey.pem .runtime/production/tls/privkey.pem
hub_compose() {
  docker compose --env-file .runtime/production/compose.env -f compose.production.yaml "$@"
}
hub_compose config -q
hub_compose up -d --build --wait --wait-timeout 180
hub_compose ps
hub_compose exec -T web nginx -t
hub_compose exec -T api python manage.py check --deploy
hub_compose exec -T api python manage.py migrate --check
hub_compose exec -T api python manage.py verify_storage
```

`hub_compose` 是当前 Bash 会话的辅助函数，后续示例复用。首次初始化为应用创建 hub_app 角色，拥有业务库，可执行迁移，无超级用户或建库权限。数据库管理员密码只挂载到数据库容器。API 以非 root 用户运行，根文件系统只读，临时目录为 tmpfs。Gunicorn 27 使用 `--no-control-socket`，避免尝试在只读文件系统中建立管理套接字。启动顺序为数据库健康、Django 部署检查、迁移、历史签名及私密数据升级、Gunicorn、Nginx。单机升级时只允许一个迁移执行者。多副本发布需要另设一次性迁移任务。

### 配置项

`.runtime/production/compose.env` 存放非秘密参数。密钥不经 Compose 变量插值。脚本使用固定项目名和相对路径隔离演练，勿混用。

| 配置项 | 含义与修改条件 |
| --- | --- |
| HUB_PROJECT、HUB_DIR | 默认 lnh-production、./.runtime/production。备份工具会核对项目名。 |
| HUB_HOST | 单个小写 DNS 主机名，不带协议、端口和路径。Nginx 和 Django 使用相同的主机名。 |
| HUB_BIND | HTTP 监听地址，默认 127.0.0.1。共用服务器保持回环。 |
| HUB_HTTPS_BIND | HTTPS 专用地址，未指定时沿用 HUB_BIND。仅在授权后单独设置此项对外服务。 |
| HUB_ICP_NUMBER | 经主办方和接入商核实的网站备案号。为空时不显示，配置后页脚按文本展示并链接至工信部。 |
| HUB_HTTP_PORT、HUB_HTTPS_PORT | 默认 80、443。若 HTTPS 采用非标准端口，HUB_PORT_SUFFIX 同步设置为冒号加端口。标准 443 保持空字符串。 |
| HUB_DATABASE | 默认 lambhub。恢复切换时改为已验收的新库名。 |
| HUB_HSTS_SECONDS | 取值 1 至 63,072,000 秒。根据证书保障逐步调长。 |
| HUB_HSTS_POLICY | host、subdomains、preload，详见第 4 节。 |

正式打开入口前在服务器本机验证。示例的 --resolve 指向回环，证书须匹配实际域名，不能用跳过验证代替验收。

```bash
curl --noproxy '*' --resolve community.example.org:80:127.0.0.1 -sSI http://community.example.org/explore
curl --noproxy '*' --resolve community.example.org:443:127.0.0.1 -fsSI https://community.example.org/
curl --noproxy '*' --resolve community.example.org:443:127.0.0.1 -fsS -o /dev/null https://community.example.org/api/session/
# 仅首次部署且确认无管理员账号时手动执行，现有部署跳过此步。
# hub_compose exec api python manage.py createsuperuser
```

首次管理员登录须完成 TOTP 绑定并离线保存一次性恢复码。维护入口为 /maintenance/，管理后台为 /admin。建议在外围网络限制维护入口的来源。实际更改绑定或域名后重新运行 `hub_compose up -d --wait`，然后再次核对证书、跳转、登录和资源加载。单独 restart 不会应用 Compose 环境变更。

## 4. TLS、HSTS 和反向代理

Nginx 在本机终止 TLS 1.2/1.3。合法域名的 HTTP 请求以 308 跳到配置的 HTTPS 主机，保留路径和查询。未知主机被拒绝。Nginx 覆盖 Host、X-Real-IP、X-Forwarded-For 和 X-Forwarded-Proto。Django 只在隔离的生产网络信任入口提供的协议，启用 SECURE_SSL_REDIRECT、Secure Session 和 CSRF Cookie。不要给 api 直接映射端口或接入不受信任的代理网络。若增加 CDN、负载均衡或改变 TLS 终止位置，先重新核验协议、Host、CSRF 同源及来源地址处理。参见 [Django 5.2 代理设置](https://docs.djangoproject.com/en/5.2/ref/settings/#secure-proxy-ssl-header)。

仅公开独立 HTTPS 端口时，保留 `HUB_BIND=127.0.0.1`，例如 `HUB_HTTP_PORT=18080`、`HUB_HTTPS_PORT=8443`、`HUB_PORT_SUFFIX=:8443`。先以回环方式测试配置和证书。使用 `curl --resolve "$host:8443:127.0.0.1" "https://$host:8443/api/session/" -fsS -o /dev/null` 进行本机验证。经授权配置安全组和宿主机过滤后，设置 `HUB_HTTPS_BIND` 为指定网卡的实际地址。使用 Compose 的 `config` 核对最终映射，确认 18080 仍为回环，后端未映射端口。重建 web 后从外网复核。切回回环并重建 web 即可撤回监听。升级前备份，保留原项目名、数据卷、TLS 文件和密钥集。

Nginx 对 Host 与实际域名及端口不匹配的 HTTPS 请求返回 421。生产会话和 CSRF Cookie 使用 `__Host-lnh-session`、`__Host-lnh-csrf`，均开启 Secure、HttpOnly、SameSite=Lax、Path=/，不设置 Domain。浏览器按照主机隔离 Cookie，同域不同端口仍共享，勿将不受信任站点放在同一主机名下。变更名称后需要重新登录。前端从同源会话响应获取 CSRF 掩码，Django 校验含端口的同源 Origin，不额外信任其他域名。

同源前后端无需配置跨域白名单。生产头部由 Nginx 统一输出，Django 同样校验 HTTPS 并设置 HSTS。HSTS 在浏览器缓存期间无法依靠 HTTP 降级恢复，证书更新失败应优先修复 HTTPS。[Django 部署检查清单](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)说明了上线前应核对的环境设置。

| 策略 | 使用条件 | Django 部署检查预期 |
| --- | --- | --- |
| host | 初次发布、仅确认当前域名 | W005、W021 提醒。W004、W008、W012、W016 已消除。 |
| subdomains | 确认当前域名下全部子域均支持 HTTPS | 仅 W021。 |
| preload | 已确认子域范围与长期维护责任，时长至少 31,536,000 秒 | 本次隔离演练为 0 项，0 项静默。 |

生产预检会输出检查结果，根据选定策略允许上述范围提醒，其他告警和错误会中止启动。没有设置 SILENCED_SYSTEM_CHECKS。preload 仅设置响应头，本项目不会自动向浏览器厂商提交域名。不要为了让检查显示为零就扩大覆盖范围。

证书由运维的 CA 或 ACME 流程签发。推荐在主机自动续期，将证书链与私钥同步到已经挂载的 tls 目录中。若原证书使用符号链接，复制实际内容，避免容器引用挂载目录以外的文件。检查新证书有效期、域名、链和私钥配对，保留上一份可用文件，执行下列命令并从入口复查。检查失败时保留旧进程并还原证书文件。

```bash
openssl x509 -in .runtime/production/tls/fullchain.pem -noout -dates -subject -checkend 1209600
hub_compose exec -T web nginx -t && hub_compose exec -T web nginx -s reload
```

### 4.1 单机 Certbot 自动续期

当前生产环境由宿主机 Certbot 管理证书，使用 [HTTP-01](https://letsencrypt.org/docs/challenge-types/) 验证。域名应持续指向该主机，公网 TCP 80 和 443 需要可达。仅符合令牌格式的 HTTP 验证路径从 `/tls/acme-webroot` 返回文件，其余普通 HTTP 请求继续 308 跳转。容器以只读方式挂载 TLS 目录。宿主机生产目录为 0700，TLS 目录为 0711，验证目录各层为 0755，证书版本目录为 0700，私钥为 root 持有的 0600 文件。不要将整个 TLS 目录设为静态站点根目录。

本机约定项目位于 `/srv/lamb-hub`，`./hub-compose` 封装实际生产 Compose 文件和镜像覆盖配置。Certbot 默认目录为 `/etc/letsencrypt`，证书名与 `compose.env` 中的裸域名 `HUB_HOST` 一致。先确认 `certbot certificates`、生产证书链及对应私钥。跨机迁移时加密保管账户、renewal 配置、live 相对链接和 archive 目录，修正原路径。原手动验证钩子不应继续执行。使用 `certbot reconfigure --cert-name "$host" --webroot -w "$PWD/.runtime/production/tls/acme-webroot" --preferred-challenges http-01` 时，先确保 Webroot 存在且新版 Nginx 模板已生效。

首次接管时，Certbot 管理的证书和站点正在使用的证书必须一致。安装前保留原文件副本。下面的初始化只执行一次，已接管的主机更新脚本时跳过 `--init`。

```bash
cd /srv/lamb-hub
hook=/etc/letsencrypt/renewal-hooks/deploy/50-lamb-hub
install -D -m 0700 deploy/certbot-deploy.sh "$hook"
"$hook" --init
install -D -m 0644 deploy/certbot-reconcile.conf /etc/systemd/system/certbot.service.d/lamb-hub.conf
systemctl daemon-reload
systemctl enable --now certbot.timer
```

续期成功后，钩子核对证书链、主机名、有效期和密钥配对，将证书和私钥放入同一版本目录，原子切换 `tls/current` 链接。通过 `nginx -t` 后平滑重载，再验证回环 HTTPS 指纹和会话接口。失败时恢复上一个版本并重载。系统定时服务在 Certbot 成功退出后还会核对部署状态，并重试未生效的部署。版本目录保留供回退。不要单独覆盖 `tls/fullchain.pem` 或 `tls/privkey.pem` 链接。

日常检查和演练在宿主机执行，`host` 取实际证书名。

```bash
cd /srv/lamb-hub
host=$(sed -n 's/^HUB_HOST=//p' .runtime/production/compose.env)
systemctl list-timers certbot.timer
systemctl show certbot.service -p Result -p ExecMainStatus
journalctl -u certbot.service -n 30 --no-pager
certbot renew --cert-name "$host" --dry-run --run-deploy-hooks --no-random-sleep-on-renew
/etc/letsencrypt/renewal-hooks/deploy/50-lamb-hub --reconcile
curl --noproxy '*' --resolve "$host:443:127.0.0.1" -fsS -o /dev/null "https://$host/api/session/"
```

[Certbot 演练](https://eff-certbot.readthedocs.io/en/stable/using.html)使用测试 CA 验证续签，部署钩子使用现有正式证书。演练通过后证书到期日保持不变。定时检查每天两次，实际执行时间有随机延迟。若失败，先检查 DNS、端口 80、验证目录权限、系统时间和 Certbot 日志，再检查容器状态与当前证书链。排除故障后可运行 `systemctl start certbot.service`。单独测试回退逻辑可在 Linux 运行 `python3 scripts/test_certbot_deploy.py`，使用临时证书和模拟入口，不连接生产站点。

## 5. 密钥管理与轮换

生成器在 Linux 上创建仅属主可进入的目录。Compose 文件型 secret 通过只读挂载交给指定服务，为适配非 root 的容器用户，个别文件在目录内设置为可读，宿主机必须保持上级目录为 0700，不能把其中的文件复制到共享路径。Windows 演练需使用 NTFS 权限限制访问。文件挂载不能抵御宿主机管理员或 Docker 权限失陷。长期运营建议由独立密钥服务向受控目录提供文件。

| 文件 | 用途 |
| --- | --- |
| api.env | DJANGO_SECRET_KEY、HUB_SIGNING_KEY、HUB_ENCRYPTION_KEY、HUB_VAULT_KEK 及轮换历史。仅挂载到 API。 |
| db_admin | PostgreSQL 初始化管理员口令，仅挂载到 db。 |
| db_app | hub_app 登录口令，db 初始化和 api 运行使用。 |
| backup.key | 32 字节随机备份密钥的 Base64 编码，仅宿主机脚本使用，不进入业务容器。 |
| tls/privkey.pem | 当前域名的 TLS 私钥，仅挂载到 web。 |

不要把上述文件复制到 Git、工单、聊天、日志或数据库。密钥和数据库备份分开加密保管，至少一份保存在独立故障域。生成后的 backup.key 与备份目录同处主机，不能抵御主机及其磁盘一起失陷。生产建议将备份密钥另存独立的受限密钥挂载，在备份与恢复命令同时传入 `--key-file /secure/backup.key`，按归档日期登记密钥版本。确认外部副本和恢复可用后再按组织流程处理本地副本。

### 轮换顺序

先备份数据库与完整旧密钥集，安排维护窗口，暂停写入，确保只有一个操作者修改密钥文件。使用以下命令按需轮换其中一类。文件原子替换后必须重建 api 容器，旧文件挂载可能仍指向旧内容。应用将短暂不可用。

```bash
hub_compose stop web
.venv/bin/python scripts/production.py rotate-signing
hub_compose up -d --force-recreate --no-deps --wait api
hub_compose exec -T api python manage.py verify_storage
hub_compose start web
```

签名轮换在历史列表中追加旧公钥，旧私钥不会保存在新配置中。单独记录可信公钥指纹并核对历史文章。私密文章的 KEK 轮换需要重封全部 DEK。

```bash
hub_compose stop web
.venv/bin/python scripts/production.py rotate-vault
hub_compose up -d --force-recreate --no-deps --wait api
hub_compose exec -T api python manage.py rewrap_vault
hub_compose exec -T api python manage.py verify_storage
hub_compose start web
```

重封命令持有数据库事务并逐条检查密文，按数据量安排窗口。轮换后再做一次全库备份和异库恢复。旧备份可能仍依赖历史 KEK，先确认所有保留归档都具备配套密钥。不要直接重新生成 HUB_ENCRYPTION_KEY，它用于 TOTP 种子和旧格式数据，当前没有自动重加密迁移工具。DJANGO_SECRET_KEY 变化会影响会话及恢复码校验。现有数据库账号修改密码需要同时更新 PostgreSQL 角色口令与挂载文件，单改初始化文件不会变更已有数据卷中的密码。使用 psql 的交互式口令命令，避免口令落入 shell 历史。

## 6. 完整数据库备份与异库恢复

`scripts/database.py` 通过容器中的 PostgreSQL 16 工具执行 pg_dump 自定义格式全业务库导出。含用户、文章版本、私密密文、评论、站点、媒体、审计、会话等数据，不包含集群角色、外部配置和密钥。脚本使用 cryptography 的 AES-256-GCM 流式加密，文件头 LNH-PG-1 作为关联数据，每次生成 12 字节随机 nonce，末尾保存 16 字节认证标签。成功后才把临时文件改名为 .pgenc。

```bash
.venv/bin/python scripts/database.py backup
```

命令输出归档路径。生产可按业务容许的数据损失窗口调度。例如在运维账号的 crontab 每天 02:15 执行一次，使用 flock 防止同机重复启动。以下仅为配置示例，本次未写入系统计划任务。

```cron
15 2 * * * cd /srv/lamb-hub && /usr/bin/flock -n .runtime/production/backup.lock .venv/bin/python scripts/database.py backup
```

每次检查退出状态、文件大小和创建时间，向异地加密存储复制并核对文件摘要。建议保留 7 份日备、4 份周备、6 份月备，按法规及成本调整。脚本不自动删除旧文件。设置备份过期和磁盘不足告警，每月进行恢复演练。每天一次逻辑备份无法保证小于一天的数据损失窗口，要求更高时另行配置 WAL 归档和时间点恢复。

### 恢复与切换

1. 选择可信归档，核对文件摘要和密钥版本。使用与归档兼容的应用版本、PostgreSQL 及配套应用密钥。新机器先按原项目名恢复配置和密钥，执行 `hub_compose up -d --wait db` 和 `hub_compose build api`。数据库引导脚本会新建业务角色和初始库。避免让服务接受流量。
2. 执行恢复到新库。目标必须以 hub_restore_ 开头且尚不存在。脚本先将数据解密到宿主机受限临时文件，GCM 认证标签验证通过后才创建新库，生产应使用加密磁盘。pg_restore 使用单事务和 hub_app 角色。脚本清空新库的 Django 会话，检查迁移状态并验证当前文章、签名凭据、私密版本和 TOTP。该过程不会切换现有业务库。参考 [PostgreSQL 16 pg_restore 文档](https://www.postgresql.org/docs/16/app-pgrestore.html)。

```bash
.venv/bin/python scripts/database.py restore \
  --archive .runtime/production/backups/REPLACE_WITH_ARCHIVE.pgenc \
  --target hub_restore_20261215
```

3. 恢复失败时检查空间、权限、应用版本和配套密钥。已有库名会直接失败。创建以后失败的待检库保留供排查，重新恢复请用新名字。不要对原库执行清空、覆盖或删除卷操作。
4. 正式切换前进入维护窗口，停止 web 和 api，记录原 HUB_DATABASE 并确认归档时间至停写点的差异。如需无遗漏迁移，应在停写后另行生成最终归档再恢复。将 compose.env 中 HUB_DATABASE 改为通过检查的新库名，然后重新创建应用。

```bash
hub_compose stop web api
# 在受控编辑器中更新 .runtime/production/compose.env 的 HUB_DATABASE
hub_compose up -d --wait api web
hub_compose exec -T api python manage.py verify_storage
hub_compose ps
```

5. 在恢复对外服务前检查登录、TOTP、站点统计、抽样文章验签、私密文章所有者回读和图片。若验证失败，停止入口和 API，将 HUB_DATABASE 改回原值，并用与原库兼容的镜像和密钥启动。切换期间避免两边并行写入。保留旧库至验收完成。恢复后如涉及账户泄露事件，还需审查历史权限、口令和恢复码是否应撤销。

## 7. 日志、健康检查与故障处理

```bash
hub_compose ps
hub_compose logs --since 30m --tail 200 web api db
hub_compose exec -T web nginx -t
hub_compose exec -T api python manage.py check --deploy
hub_compose exec -T api python manage.py migrate --check
hub_compose exec -T api python manage.py verify_storage
```

- Docker local 日志驱动按服务轮转，每文件 10 MiB、最多 5 个。容器重建可能丢失本地日志。长期留存应送往受权限与保留期控制的独立系统。数据库中的业务审计单独随数据库备份。不要把容器日志直接公开。
- Nginx 访问日志记录时间、请求 ID、区域、状态、耗时和字节数，不记录查询串、正文、Cookie、来源 IP 或完整路径。错误日志仅保留严重级别。Django 日志格式化器只输出结构化诊断字段。PostgreSQL 关闭常规 SQL 记录，限制报错回显。以上措施仍需配合访问控制，不能保证任意第三方崩溃日志都不含敏感信息。
- 数据库探针确认服务和默认业务库可访问，API 探针检查内部可信代理协议与会话响应，Web 探针检查 Nginx 配置。另从入口持续检查证书有效期、HTTPS 状态、访问延迟、5xx 比例和可用磁盘。仅容器 healthy 不足以证明外部链路正常。
- 502 时检查 API 健康状态、容器网络及 DNS 更新，403 时核对访问域名、Origin、反代协议及 CSRF Cookie。部署检查失败应按编号处理。数据库首次启动失败时检查 init-db.sh 为 LF、容器文件权限和初始化日志。非空卷不会自动重跑初始化脚本，先核对已有库再决定修复方式。
- 更新前保留可回退的代码版本、镜像、密钥和备份。更新时先在演练环境跑迁移与验证，再在维护窗口构建并启动，确认应用状态后恢复入口。涉及不可逆迁移时优先切换到版本匹配的恢复库，避免对已有生产库盲目反向迁移。

## 8. 小型主机迁移与回退

专用 2 核、2 GiB 主机可在生产文件后追加 `-f deploy/compose.small.yaml`，再应用本机固定镜像版本的覆盖文件。该配置给 PostgreSQL、API、Nginx 分别设置 448、640、96 MiB 内存上限。数据库采用 96 MiB 共享缓冲、32 个连接和 2 MiB 工作内存。保留两个 Gunicorn 工作进程和原日志策略。用 `docker compose config` 在受控终端核对最终设置，按实际并发观察延迟、内存和 OOM 事件。在构建机生成镜像，核对镜像 ID 后在小主机使用 `up -d --no-build --pull never --wait`。

1. 记录原站镜像 ID、数据库名、挂载清单、域名解析和 TTL。用线上实际运行的版本做迁移。核对上传图片、头像、博客背景和站点截图的存储位置。若有外部媒体目录或独立栏目签名卷，一并归档。将当前 TLS 文件、应用密钥集、数据库口令和备份密钥与数据库分开加密传输。中转服务只接收密文，解密私钥留在目标机。保留原始密钥文件权限。
2. 在目标机回环地址恢复演练库。核对数据库迁移、签名、私密版本和 TOTP。只对演练库做注册、发文、二次登录等写测试。将演练库的加密备份还原到独立库，复验数据。通过独立静态入口预检公网 80 和 443，避免演练数据公开。
3. 获得停写授权后，只暂停旧站 web、api 及其他写入者，保留 db 和数据卷。重新做最终全量导出，恢复到全新的业务库。使用 `pg_restore --single-transaction --no-owner --no-acl --role=hub_app`。需要完整保留会话时跳过第 6 节恢复脚本的会话清理流程。两边数据库和应用版本须匹配。
4. 对两端执行下面的只读核对。先用各自正确的 Compose 参数定义 `hub_compose` 并将 `db` 设为对应库名。仅在两边命令都成功、摘要一致且表和序列数量符合预期时继续。脚本针对小库，汇总 public 模式下各表的 JSON 行摘要及序列状态。另行核对表结构迁移和文件，摘要无法覆盖这些对象。

```bash
set -eo pipefail
hub_compose exec -T db psql -XqAt -U postgres -d "$db" < scripts/compare_database.psql | sha256sum
hub_compose exec -T -e POSTGRES_DB="$db" api python manage.py migrate --check
hub_compose exec -T -e POSTGRES_DB="$db" api python manage.py verify_storage
```

停写后的旧机可只做第一项摘要检查，后两项在新机运行。保留演练库，修改新机 `HUB_DATABASE` 并重建 API，先从回环验证。停止临时入口，再将正式入口映射至对外网卡的 80 和 443，清空 `HUB_PORT_SUFFIX`。通过外部网络用 `curl --resolve` 校验证书、跳转路径和站点内容。获得 DNS 授权后更新根域名 A 记录，复核权威解析、递归解析和浏览器访问。不要同时开放两个可写站点。

**回退时先判断新站是否接收过写入。** 若尚无新写入，暂停新站入口及 API，使用原配置启动旧机 API 和 web，验证旧地址及存储。已切换解析时，经授权将 A 记录恢复为原值，告知用户旧入口带端口，并观察至少一个 TTL。若新站已有写入，先暂停写入并加密备份新库，将它还原到旧机的新库名，验证完整性后再切换旧机的数据库与入口。若两端均有写入，保留双方副本，先核对差异并合并。全程保留原库、卷、密钥及归档，避免直接覆盖或清空。

## 9. 共享主机退出前的审查

1. 用迁移后新生成的备份恢复到独立库，保留会话进行全表与序列比对，运行迁移和存储校验。另存一份不依赖任一云主机的加密副本，分别检查归档认证、密钥配对和镜像摘要。记录恢复密钥对本地账户的依赖。旧历史快照另核留存要求。
2. 记录项目和非项目容器的状态、启动时间及服务检查方法。对照全部运行和退出容器核查镜像标签、卷引用、父目录绑定、网络、跨容器依赖和已有 Compose 文件。对数据库核实其他库、角色、连接和复制依赖。镜像标签和目录名只能作为归属线索。
3. 检查挂载边界、链接、权限、计划任务、反向代理包含文件、端口规则和外部调度。标记无法确认的共享依赖，保留共享账号、系统日志、公共代理、云安全组和其他项目资源。迁移时沿用的正式证书不可因旧副本退役而吊销。
4. 将逐项清单、完整资源标识和影响范围保存在受限位置，由双方分别确认版本、编号、保留项和实施窗口。仅处理双方同时批准的范围。实施前复核，发现变化就暂停相关操作。全程不用全局清理命令，不直接处理 Docker 数据目录。每阶段复核其他业务的可用性，最后逐项验收。
