import uuid

from django.conf import settings
from django.db import models

USER = settings.AUTH_USER_MODEL
THEMES = ["Classic", "Cyber", "Garden", "Academic"]


class Profile(models.Model):
    user = models.OneToOneField(USER, on_delete=models.CASCADE, related_name="profile")
    nickname = models.CharField(max_length=60, blank=True)
    github_url = models.URLField(max_length=300, blank=True)
    blog_url = models.URLField(max_length=500, blank=True)
    avatar_digest = models.CharField(max_length=64, blank=True)
    avatar_blob = models.BinaryField(default=bytes)
    bio = models.CharField(max_length=240, blank=True)
    theme = models.CharField(max_length=16, default="Classic")
    blog_title = models.CharField(max_length=80, blank=True)
    accent = models.CharField(max_length=7, blank=True)
    background_digest = models.CharField(max_length=64, blank=True)
    background_blob = models.BinaryField(default=bytes)
    totp = models.BinaryField(default=bytes)
    pending_totp = models.BinaryField(default=bytes)
    recovery_hashes = models.JSONField(default=list)
    last_step = models.BigIntegerField(default=-1)


class ArticleImage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(USER, on_delete=models.CASCADE)
    digest = models.CharField(max_length=64)
    data = models.BinaryField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["owner", "digest"], name="unique_author_image")]


class Article(models.Model):
    version = models.PositiveIntegerField(default=1)
    cover = models.ForeignKey(ArticleImage, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    images = models.ManyToManyField(ArticleImage, blank=True, related_name="articles")
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)
    author = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="articles")
    title = models.CharField(max_length=140)
    category = models.CharField(max_length=48)
    tags = models.JSONField(default=list)
    visibility = models.CharField(max_length=8, default="draft", db_index=True)
    body = models.TextField(blank=True)
    ciphertext = models.BinaryField(default=bytes)
    signature = models.TextField(blank=True)
    public_key = models.TextField(blank=True)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    likes = models.ManyToManyField(USER, related_name="liked_articles", blank=True)
    bookmarks = models.ManyToManyField(USER, related_name="saved_articles", blank=True)

    class Meta:
        ordering = ["-created", "-pk"]


class ArticleRevision(models.Model):
    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="revisions")
    number = models.PositiveIntegerField()
    snapshot = models.JSONField()
    saved = models.DateTimeField()

    class Meta:
        ordering = ["-number"]
        constraints = [models.UniqueConstraint(fields=["article", "number"], name="unique_article_revision")]


class ColumnKey(models.Model):
    """Public record only. The independent private file lives outside PostgreSQL."""
    author = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="column_keys")
    public_key = models.CharField(max_length=44, unique=True)
    issuer = models.CharField(max_length=44)
    certificate = models.CharField(max_length=88)
    active = models.BooleanField(default=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["author"], condition=models.Q(active=True),
                                               name="one_active_column_key")]


class SignedVersion(models.Model):
    article = models.ForeignKey(Article, on_delete=models.CASCADE)
    version = models.PositiveIntegerField()
    document = models.JSONField()
    public_key = models.TextField()
    signature = models.TextField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["article", "version"], name="signed_version")]


class PrivateArticle(models.Model):
    owner = models.ForeignKey(USER, on_delete=models.CASCADE)
    version = models.PositiveIntegerField(default=1)
    updated = models.DateTimeField(auto_now=True)


class PrivateVersion(models.Model):
    article = models.ForeignKey(PrivateArticle, related_name="versions", on_delete=models.CASCADE)
    number = models.PositiveIntegerField()
    nonce = models.BinaryField(unique=True)
    ciphertext = models.BinaryField()
    wrapped_key = models.BinaryField()
    key_id = models.CharField(max_length=64)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["article", "number"], name="private_version")]


class Comment(models.Model):
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="replies")
    author = models.ForeignKey(USER, on_delete=models.CASCADE)
    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="comments")
    text = models.CharField(max_length=2000)
    created = models.DateTimeField(auto_now_add=True)


class Follow(models.Model):
    user = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="subscriptions")
    target = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="followers")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "target"], name="unique_follow")]


class BlogLink(models.Model):
    submitter = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL)
    status = models.CharField(max_length=12, default="approved", db_index=True)
    featured = models.BooleanField(default=False)
    recommended = models.BooleanField(default=False)
    screenshot = models.BinaryField(default=bytes)
    screenshot_digest = models.CharField(max_length=64, blank=True)
    title = models.CharField(max_length=100)
    url = models.URLField(unique=True)
    description = models.CharField(max_length=300)
    category = models.CharField(max_length=48)


class Announcement(models.Model):
    title = models.CharField("标题", max_length=100)
    text = models.TextField("正文", max_length=2000)
    published = models.BooleanField("发布", default=False)
    updated = models.DateTimeField("更新时间", auto_now=True)

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = verbose_name_plural = "公告"


class Term(models.Model):
    kind = models.CharField(max_length=8, choices=[("category", "分类"), ("tag", "标签")])
    name = models.CharField(max_length=48)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["kind", "name"], name="unique_term")]


class Report(models.Model):
    reporter = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="reports")
    kind = models.CharField(max_length=8, choices=[("article", "文章"), ("comment", "评论"), ("site", "站点")])
    target = models.PositiveBigIntegerField()
    reason = models.CharField(max_length=500)
    created = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=12, default="pending", db_index=True)
    handler = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="handled_reports")
    note = models.CharField(max_length=500, blank=True)
    handled = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["reporter", "kind", "target"],
                       condition=models.Q(status="pending"), name="unique_pending_report")]


class SiteTraffic(models.Model):
    views = models.PositiveBigIntegerField(default=0)
    started = models.DateTimeField(auto_now_add=True)


class Audit(models.Model):
    operating_as = models.CharField(max_length=150, blank=True)
    actor = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL)
    event = models.CharField(max_length=64)
    subject = models.CharField(max_length=140, blank=True)
    created = models.DateTimeField(auto_now_add=True)


class Attempt(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    window = models.DateTimeField()
    count = models.PositiveIntegerField(default=0)
