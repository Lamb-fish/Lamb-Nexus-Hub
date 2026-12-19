# Lamb Nexus Hub 首发栏目验收 · 2026-12-18

以下为首发当天的历史记录。后续版本的独立登录及签名升级见[栏目运营指南](COLUMN_OPERATIONS.md)。启用后密码、签名或资料已发生变化，原始批次回滚会拒绝删除这些账号。

[社区首页](https://lambnexus.cn:8443/) · [博客广场](https://lambnexus.cn:8443/blogs) · [管理员工作台](https://lambnexus.cn:8443/admin)

本次发布基于站主提供的 24 篇初稿，逐篇补写摘要、示例与参考资料，删去原编辑备注和笼统结语。正文使用 UTF-8 Markdown，第一段兼作摘要。原版 Logo 保持不变，六个栏目分别用轨道、钥匙、盾牌、脑图、代码和望远镜识别。主题和主色由站内现有设置提供。

## 验收记录

| 项目 | 实测结果 |
|---|---|
| 原有数据 | 6 个用户、6 份资料、9 篇文章、11 份签名、1 条评论及原文章图片集合，发布前后的分组 SHA-256 一致。管理员和 TOTP 保留 |
| 上线结果 | 12 个用户、33 篇文章、35 份签名、99 个分类及标签。文章 13–36 公开，全部逐篇验签通过。未导入阅读量、点赞或评论 |
| 登录与权限 | 六个账号均无可用密码、无后台权限、无登录记录。用户组决定官方标识。同名昵称测试、登录拒绝、角色限制、管理编辑重新签名和版主间接改标签拦截通过 |
| 自动化 | 本地 PostgreSQL 的 Django 测试首轮 43/44，增加管理接口新字段的白名单和普通用户断言后通过。最终 44/44，28.927 秒。前端类型检查、Vite 和生产镜像构建通过。4 个 Python 示例独立运行成功 |
| 本地 HTTPS | 隔离生产配置执行预览、导入、重放、回滚、再发布。Edge 实际打开全部 24 个阅读页，检查了 7 篇 Mermaid 图及 11 篇独立公式的渲染 |
| 公网 HTTPS | 直连域名，保留证书校验。逐条比对 24 篇正文、摘要、分类、标签和签名状态，解码 24 张封面、6 张头像。检查首页、博客广场、六个专栏、代表性阅读页，含 1440 像素桌面与 375、390 像素深色移动视口。验收浏览器阻止访问计数上报 |
| 备份和回滚 | 导入前后分别生成加密备份并恢复至独立临时库，两个副本都通过存储验证。仅对发布后副本执行回滚，精确回到 6 个用户、9 篇文章、16 个分类及标签和 11 份签名。临时库已清理 |
| 部署 | 仅重建本站 API 和 Web，PostgreSQL 容器未更换。没有改表、重新初始化账号、轮换密钥、修改防火墙或推送 GitHub |
| 已知限制 | HSTS 保留仅当前主机策略，Django W005 / W021 与发布前一致。Vite 对部分大于 500 kB 的分块有提示。服务端 Git 基线和已构建镜像分开管理，下次更新需包含本次源码 |

## 运维说明

源文件在 `backend/community/launch/`，栏目及文章索引为 `manifest.json`。重绘素材可在已有依赖的 `frontend` 下运行 `node tests/launch-art.mjs`，需有原版 `图片/logo.png`。素材重绘不改动已发布记录。管理员在后台通过用户名查询和维护文章，使用本人权限编辑，栏目账号无需登录。

从部署仓库根目录执行。下列函数复用现有共享服务器配置。备份文件与业务密钥需分别保护。

```sh
cd "$HOME/lamb-nexus-hub/repo"
hub_compose() {
  sudo -n docker compose --env-file .runtime/production/compose.env \
    -f compose.production.yaml -f .runtime/production/shared.yaml "$@"
}
hub_manage() { hub_compose exec -T api python manage.py "$@"; }
hub_compose ps
hub_manage seed_launch --preview
hub_manage verify_storage
```

首次执行前用 `.runtime/production/ops/database backup` 创建备份，再执行 `hub_manage seed_launch --apply`。线上已执行过，重放返回 NOOP。命令不随启动或迁移运行，也不根据标题更新已有文章。后续手动修改或删除文章后，重复初始化不会自动修复或补齐文章。

### 需要撤销本批时

先创建新的加密备份。在恢复副本确认影响后，可显式调用 `hub_manage seed_launch --rollback`。如有内容或账号变动、评论、关注、收藏、点赞、举报等依赖，命令会拒绝删除。若正在写入导致无法立即取得锁，也会整体退出。保留其他文章仍在使用的词条及审计记录。禁止清除审计标记或用历史库直接覆盖线上库解决冲突。

### 实现与信任范围

使用 Django Group 和 Audit 记录发布批次、状态摘要和新增词条 ID，PostgreSQL 事务锁串行化初始化。用户、资料、封面、文章、签名和审计同事务写入。正文沿用平台 Ed25519 签名机制，签名只验证平台签署的版本数据，不能证明文章观点、图片内容或作者个人身份。参考资料在各篇文末，教学估算与演练示例不作为实测数据。

## 六个栏目与文章清单

链接及编号以本次生产发布为准。字数统计从摘要到正文末尾的汉字，不含参考资料、数字、英文和标点。

### [Lamb Nexus 官方](https://lambnexus.cn:8443/blogs/lamb_official) · @lamb_official · Classic

社区公告与写作指南。带你认识平台，记录产品更新，也欢迎在文章下留下使用反馈。

| 文章 | 分类 | 标签 | 汉字 |
|---|---|---|---:|
| [Lamb Nexus Hub：一个面向技术探索者的开放社区](https://lambnexus.cn:8443/articles/36) | 官方公告 | 平台公告、社区介绍、技术学习 | 1498 |
| [从知识分享到知识共建：我们的社区理念](https://lambnexus.cn:8443/articles/30) | 官方公告 | 社区理念、知识管理、技术写作 | 1459 |
| [技术社区发文规范与 Markdown 写作指南](https://lambnexus.cn:8443/articles/24) | 官方公告 | Markdown、技术写作、数学公式 | 1399 |
| [Lamb Nexus Hub 功能介绍与未来路线图](https://lambnexus.cn:8443/articles/18) | 官方公告 | 平台建设、产品路线图、社区运营 | 1493 |

### [Lamb Crypto Lab](https://lambnexus.cn:8443/blogs/lamb_crypto) · @lamb_crypto · Academic

从模运算到密码协议，用纸笔推导和可核对的小例子解释密码学的假设与边界。

| 文章 | 分类 | 标签 | 汉字 |
|---|---|---|---:|
| [从 RSA 到格密码：公钥密码体系的演进](https://lambnexus.cn:8443/articles/35) | 密码学 | 公钥密码、RSA、ECC、后量子密码 | 1520 |
| [ECDSA 的安全性为何依赖随机数？](https://lambnexus.cn:8443/articles/29) | 密码学 | ECDSA、数字签名、随机数 | 1396 |
| [LWE 问题与后量子密码的数学基础](https://lambnexus.cn:8443/articles/23) | 密码学 | LWE、格密码、线性代数 | 1396 |
| [零知识证明：如何证明而不泄露秘密](https://lambnexus.cn:8443/articles/17) | 密码学 | 零知识证明、交互式证明、隐私 | 1522 |

### [Lamb Security Lab](https://lambnexus.cn:8443/blogs/lamb_security) · @lamb_security · Cyber

关注软件、车联网与航天系统的防御设计，讨论代码审阅、权限与安全验证。

| 文章 | 分类 | 标签 | 汉字 |
|---|---|---|---:|
| [AI Agent 如何帮助安全团队审阅代码](https://lambnexus.cn:8443/articles/34) | 网络安全 | 安全智能体、漏洞研究、程序分析 | 1430 |
| [从源代码审计到权限回归测试](https://lambnexus.cn:8443/articles/28) | 网络安全 | 源代码审计、软件测试、安全工程 | 1401 |
| [车联网安全：从 CAN 总线到车载 HSM](https://lambnexus.cn:8443/articles/22) | 网络安全 | 车联网、CAN、HSM、车载安全 | 1432 |
| [天地一体化网络中的卫星安全挑战](https://lambnexus.cn:8443/articles/16) | 网络安全 | 卫星安全、天地一体化、系统仿真 | 1460 |

### [Lamb Intelligence](https://lambnexus.cn:8443/blogs/lamb_ai) · @lamb_ai · Classic

拆解智能体、模型隐私与计算架构，关心一项智能系统如何被设计、测量和约束。

| 文章 | 分类 | 标签 | 汉字 |
|---|---|---|---:|
| [从 LLM 到 Agent：大模型的能力边界与扩展](https://lambnexus.cn:8443/articles/33) | 人工智能 | LLM、AI Agent、智能系统 | 1436 |
| [AI Agent 的记忆、规划与工具调用机制](https://lambnexus.cn:8443/articles/27) | 人工智能 | AI Agent、任务规划、工具调用、记忆 | 1423 |
| [GPU 与 NPU：人工智能计算架构的差异](https://lambnexus.cn:8443/articles/21) | 人工智能 | GPU、NPU、算子开发、异构计算 | 1422 |
| [大模型时代的安全与隐私问题](https://lambnexus.cn:8443/articles/15) | 人工智能 | 大模型安全、隐私、提示注入、权限控制 | 1411 |

### [Lamb Dev Studio](https://lambnexus.cn:8443/blogs/lamb_dev) · @lamb_dev · Garden

记录从编辑器到生产环境的工程实践，涵盖全栈开发、身份认证、部署与开源协作。

| 文章 | 分类 | 标签 | 汉字 |
|---|---|---|---:|
| [Vue 3 与 Django 的全栈工程实践](https://lambnexus.cn:8443/articles/32) | 开发实践 | Vue、Django、全栈开发、架构设计 | 1425 |
| [Docker 容器化部署的核心原理](https://lambnexus.cn:8443/articles/26) | 开发实践 | Docker、容器化、部署、软件工程 | 1406 |
| [如何构建一个高质量的开源项目](https://lambnexus.cn:8443/articles/20) | 开发实践 | 开源、Git、持续集成、工程文档 | 1417 |
| [从密码认证到 TOTP 双因素认证](https://lambnexus.cn:8443/articles/14) | 开发实践 | TOTP、身份认证、账户安全、密码学 | 1462 |

### [Nexus Frontier](https://lambnexus.cn:8443/blogs/lamb_frontier) · @lamb_frontier · Academic

从技术标准与基础原理出发，追踪量子信息、下一代通信和跨学科研究。

| 文章 | 分类 | 标签 | 汉字 |
|---|---|---|---:|
| [后量子密码迁移，应该先换哪一把钥匙？](https://lambnexus.cn:8443/articles/31) | 前沿科技 | 后量子密码、PQC、密码迁移、技术趋势 | 1395 |
| [量子计算与经典计算的本质区别](https://lambnexus.cn:8443/articles/25) | 前沿科技 | 量子计算、量子信息、算法复杂度 | 1409 |
| [AI 与密码学的交叉研究方向](https://lambnexus.cn:8443/articles/19) | 前沿科技 | AI、密码学、隐私计算、可信推理 | 1453 |
| [从低轨卫星到天地一体化通信网络](https://lambnexus.cn:8443/articles/13) | 前沿科技 | 低轨卫星、卫星互联网、NTN、网络架构 | 1510 |
