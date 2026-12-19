# Lamb Nexus Hub V2.0 开发依据

仓库：https://github.com/Lamb-fish/Lamb-Nexus-Hub

正式开发 Lamb Nexus Hub V2.0，一个综合技术社区、网络安全特色、多用户博客及独立博客导航平台，用于安全软件开发课程设计和长期公网运营。

## 技术栈

Vue 3、TypeScript、Vite、Tailwind CSS、shadcn-vue 前台、Element Plus 后台、md-editor-v3、Django 5.2 LTS、DRF、PostgreSQL、cryptography、Docker Compose、Nginx。

## 品牌与页面

Linear 现代科技风与开发者社区结合，以用户提供的 `图片/品牌图.jpg` 为唯一吉祥物标准。采用星海雾蓝、奶油暖白、学术科技与治愈手绘风格。

品牌配色：#3F548D、#49609C、#5C75B5、#818DC0、#97A1D5、#CABED5、#F4D2C4、#FBEAE0。浅色背景 #F6F5F9，深色背景 #182238。

三栏社区首页、横向图文文章列表、正文加右侧目录、网站封面式博客导航、Vben 风格管理员后台。支持深浅色、粒子连线、渐变光晕、数学符号、动漫插画、页面过渡、滚动入场和打字机效果。

## 核心功能

注册登录、个人博客、文章管理、评论、分类标签、Markdown、LaTeX、Mermaid、点赞收藏关注、全局搜索、独立博客导航、Classic/Cyber/Garden/Academic 四套主题、管理员后台、网站统计、Ed25519 数字签名、Argon2id 密码哈希、TOTP 双因素认证、AES-256-GCM 私密文章加密、安全审计。

原有个人博客仅通过外部链接跳转至 https://lamb-fish.github.io/ ，不迁移、不修改。

## 开发原则

- 从当前仓库实际状态开始，核心业务自主实现，成熟开源组件直接复用。
- 不大量搜索开源项目，不制作多套候选原型，不重复安装环境，不重复输出完整代码。
- 不得擅自修改品牌吉祥物，不自行实现底层密码算法，不硬编码密钥。
- 每阶段实际编码、运行、测试，更新 PROGRESS.md 和 CHANGELOG.md，记录第三方许可证、已知问题和真实测试结果。
- 用户已要求每次修改完成测试后提交并推送到 GitHub。不得提交凭据、私钥、备份或运行时数据。公网部署仍需用户授权。
