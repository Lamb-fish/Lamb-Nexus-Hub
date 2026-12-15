"""Optional local editorial starter content. Does not fetch any external articles."""
from django.core.management.base import BaseCommand
from django.db import transaction

from community.common import User, profile
from community.content import write
from community.models import Article

READINGS = [
    ("一篇技术笔记的签名之旅", "安全研究", ["密码学", "Ed25519"],
     "当一篇笔记从编辑器走到读者屏幕，哪些内容可以被独立验证？从一个发布动作开始，拆解社区文章的数字签名。", """
## 签名覆盖了什么

标题、分类、标签、作者编号、可见性与 Markdown 原文共同构成签名输入。发布时，服务器按固定顺序序列化这些字段，再交给 Ed25519 签名。

## 在阅读页验证

签名详情包含公钥和签名。对同一份规范化数据进行验签，可以发现签发后发生的内容变更。信任来自公钥的可信分发，签名本身并不说明文章观点正确。

## 动手记录

修改自己文章的一处标点再保存，比较两次签名。记录哪些输入变化了，再观察阅读页的验证结果。"""),
    ("从一条请求读懂 Vue 与 Django 的协作", "开发手记", ["Vue", "Django"],
     "沿着浏览器、同源代理与数据库之间的一次往返，画出发布第一篇文章的请求路径。", """
## 请求路径

编辑器负责整理 Markdown 和元数据。浏览器携带会话与 CSRF 令牌，把内容提交到同源 API。

```mermaid
flowchart LR
  Vue --> Nginx --> Django --> PostgreSQL
```

## 写入边界

服务端在事务中保存文章并生成签名。一次失败的签名不会留下只写了一半的文章。"""),
    ("给算法笔记加一行漂亮的公式", "学术札记", ["LaTeX", "Markdown"],
     "用一组平方和说明行内公式、独立公式与文字解释如何配合，让推导更容易阅读。", """
## 从小例子开始

设 $S_n$ 表示前 $n$ 个正整数的平方和。先写出几项，再把规律整理成公式。

$$
S_n = \\frac{n(n+1)(2n+1)}{6}
$$

## 写下检验过程

把 $n=2$ 代入，可以得到 $1+4=5$。在公式下面保留一个具体例子，读者能更快发现符号或边界条件的误写。"""),
    ("把独立博客放进自己的阅读地图", "独立博客", ["博客", "知识管理"],
     "为长期阅读留下稳定的入口，也让每一篇文章保有自己的原始地址。", """
## 从一个站点开始

打开社区的博客导航，点进站点封面即可在新标签页阅读原站。为感兴趣的主题记下关键词，下一次从搜索继续。

## 保留来源

写阅读笔记时注明作者、标题和原文链接。独立站点的排版、归档和上下文也是阅读体验的一部分。"""),
]


class Command(BaseCommand):
    help = "Add original introductory readings for local preview"

    @transaction.atomic
    def handle(self, *args, **options):
        user, new = User.objects.get_or_create(username="Nexus编辑部")
        if new:
            user.set_unusable_password()
            user.save()
        elif user.has_usable_password():
            raise RuntimeError("Editorial username already belongs to a member")
        profile(user)
        for title, category, tags, intro, body in READINGS:
            if not Article.objects.filter(author=user, title=title).exists():
                write(Article(author=user), dict(title=title, category=category, tags=tags,
                                                 body=intro + "\n\n" + body.strip(), visibility="public"))
        # Public examples use password-disabled accounts and are opt-in with this command.
        examples = [
            ("栈边手记", "Cyber", "示例博客 · 记录 Web 请求、缓存与服务端开发。", "开发手记",
             "为一次页面加载画出时间线", ["Web", "性能"],
             "把网络请求、脚本执行和页面绘制放在同一条时间线上，定位读者等待的那一步。",
             "## 先定义场景\n\n区分首次访问和重复访问。记录设备、窗口大小与缓存状态，再打开浏览器的性能面板。\n\n## 比较观测\n\n从导航开始到主标题可见，依次标记 HTML 返回、样式就绪和首屏绘制。一次只调整一个变量，保留前后两份时间线。"),
            ("纸上推导", "Academic", "示例博客 · 用短小的例子整理数学和计算笔记。", "学术札记",
             "用点积描述两段文本的相似程度", ["数学", "LaTeX"],
             "从两组词频出发，把直觉中的相近转换成一个可以计算的量。",
             "## 建立表示\n\n固定词表后，按照相同顺序记录每个词的出现次数。两个向量的每个坐标便有了相同含义。\n\n## 比较方向\n\n对于非零向量，可以用 $s=(u \\cdot v)/(\\|u\\|\\|v\\|)$ 比较方向。先从二维向量出发画图，会更容易理解归一化的作用。"),
            ("星海安全笔记", "Garden", "示例博客 · 写给开发者的账号安全与隐私笔记。", "安全研究",
             "六位动态码背后的时间窗口", ["TOTP", "账号安全"],
             "认证器与服务端共享时间基准。除了核对六位数字，还需要记住哪些时间步已经使用。",
             "## 从绑定开始\n\n身份验证器保存共享密钥。用户输入第一组动态码，可以确认两端配置一致；绑定期间应避免把密钥写进日志。\n\n## 记录已用时间步\n\n服务端在事务中核对并记录时间步。并发登录请求需要互斥更新，同一组动态码才不会被接受两次。"),
        ]
        for name, theme, bio, category, title, tags, intro, body in examples:
            author, created = User.objects.get_or_create(username=name)
            if created:
                author.set_unusable_password()
                author.save()
            elif author.has_usable_password():
                raise RuntimeError(f"Example username already belongs to a member: {name}")
            p = profile(author)
            if created:
                p.theme, p.bio = theme, bio
                p.save(update_fields=["theme", "bio"])
            if not Article.objects.filter(author=author, title=title).exists():
                write(Article(author=author), dict(title=title, category=category, tags=tags,
                      body=intro + "\n\n" + body, visibility="public"))
        self.stdout.write("Editorial readings ready.")
