import re

from django.db import transaction
from django.utils import timezone
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.response import Response

from .common import audit, authors, byline, page, summaries, summary
from .permissions import member, role, visible
from .crypto import sign, unseal, verified
from .models import Article, ArticleImage, ArticleRevision, Comment, Term


class ArticleInput(serializers.Serializer):
    def validate(self, attrs):
        if self.initial_data.keys() & {"author", "author_id", "operator", "official", "operating_as"}:
            raise ValidationError("文章身份由当前登录会话决定")
        return attrs

    title = serializers.CharField(max_length=140)
    category = serializers.CharField(max_length=48)
    tags = serializers.ListField(child=serializers.CharField(max_length=32), max_length=10)
    body = serializers.CharField(max_length=100000, trim_whitespace=False)
    visibility = serializers.ChoiceField(["public", "draft"])
    cover = serializers.UUIDField(allow_null=True, required=False)
    base_version = serializers.IntegerField(min_value=1, required=False)


class VersionConflict(APIException):
    status_code = 409
    default_detail = "文章已有更新，请先另存当前 Markdown，再重新载入最新版本"


def owned(request, pk, lock=False):
    query = Article.objects.filter(author=member(request), visibility__in=["draft", "public"])
    return get_object_or_404(query.select_for_update() if lock else query, pk=pk)


def content(article):
    # Drafts from the previous schema may still hold encrypted text.
    if article.visibility == "draft" and article.ciphertext:
        return unseal(article.ciphertext, f"article:{article.pk}:{article.author_id}")
    return article.body


def snapshot(article):
    return {"title": article.title, "body": content(article), "category": article.category,
            "tags": article.tags, "visibility": article.visibility,
            "cover": str(article.cover_id) if article.cover_id else None}


IMAGE_PATH = re.compile(r"/api/article-images/([a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12})/")


@transaction.atomic
def write(article, raw):
    data = ArticleInput(data=raw)
    data.is_valid(raise_exception=True)
    fields = data.validated_data.copy()
    base_version = fields.pop("base_version", None)
    if article.pk and base_version is not None and base_version != article.version:
        raise VersionConflict()
    cover = fields.pop("cover", article.cover_id)
    fields["cover"] = str(cover) if cover else None
    fields["tags"] = list(dict.fromkeys(fields["tags"]))
    image_ids = {value.lower() for value in IMAGE_PATH.findall(fields["body"])}
    if cover:
        image_ids.add(str(cover))
    owned_ids = set(ArticleImage.objects.filter(owner_id=article.author_id, pk__in=image_ids)
                    .values_list("pk", flat=True))
    if len(owned_ids) != len(image_ids):
        raise ValidationError("文章只能使用本人上传的站内图片")

    old_visibility = article.visibility if article.pk else None
    if article.pk:
        previous = snapshot(article)
        if previous == fields:
            return
        ArticleRevision.objects.create(article=article, number=article.version, snapshot=previous,
                                       saved=article.updated)
        article.version += 1
    if fields["visibility"] == "draft":
        article.published_at = None
    elif old_visibility != "public":
        article.published_at = timezone.now()
    article.cover_id = fields.pop("cover")
    for name, value in fields.items():
        setattr(article, name, value)
    article.ciphertext = b""
    article.save()
    sign(article, article.body)
    article.save(update_fields=["signature", "public_key"])
    article.images.set(owned_ids)
    if article.visibility == "public":
        terms = [Term(kind="category", name=article.category)]
        terms.extend(Term(kind="tag", name=name) for name in article.tags)
        Term.objects.bulk_create(terms, ignore_conflicts=True)


@api_view(["POST"])
@transaction.atomic
def withdraw(request, pk):
    article = owned(request, pk, lock=True)
    data = snapshot(article)
    data["visibility"] = "draft"
    if "base_version" in request.data:
        data["base_version"] = request.data["base_version"]
    write(article, data)
    audit(request.user, "article.withdraw", pk)
    return Response({"id": pk, "version": article.version})


@api_view(["GET"])
def versions(request, pk):
    article = owned(request, pk)
    revisions = article.revisions.values("number", "saved", "snapshot__title", "snapshot__visibility")
    return Response(page(request, revisions, lambda r: {
        "number": r["number"], "saved": r["saved"], "title": r["snapshot__title"],
        "visibility": r["snapshot__visibility"]}))


@api_view(["GET"])
def revision(request, pk, number):
    record = get_object_or_404(owned(request, pk).revisions, number=number)
    return Response({**record.snapshot, "number": record.number, "saved": record.saved})


@api_view(["GET", "POST"])
def feed(request):
    if request.method == "POST":
        with transaction.atomic():
            a = Article(author=member(request))
            write(a, request.data)
            audit(request.user, "article.create", f"{a.pk} v{a.version} {a.visibility}")
        return Response({"id": a.pk, "version": a.version}, status=201)
    query = visible(request.user)
    p = request.query_params
    if p.get("scope") == "mine":
        query = query.filter(author=member(request))
        if p.get("visibility"):
            query = query.filter(visibility=p["visibility"])
    elif p.get("scope") == "saved":
        query = query.filter(bookmarks=member(request), visibility="public")
    elif p.get("scope") == "following":
        query = query.filter(author__followers__user=member(request), visibility="public")
    else:
        query = query.filter(visibility="public")
    if p.get("q"):
        term = p["q"][:100]
        query = query.filter(Q(title__icontains=term) | Q(body__icontains=term) |
                             Q(author__username__icontains=term) | Q(author__profile__nickname__icontains=term) |
                             Q(category__icontains=term) | Q(tags__icontains=term))
    if p.get("author"):
        query = query.filter(author__username=p["author"])
    if p.get("category"):
        query = query.filter(category=p["category"])
    if p.get("tag"):
        query = query.filter(tags__contains=[p["tag"]])
    if p.get("sort") == "popular":
        ranked = summaries(query, request.user).order_by("-like_count", "-comment_count", "-published_at", "-pk")
        return Response(page(request, ranked, summary))
    order = "-updated" if p.get("scope") in ("mine", "saved") else "-published_at"

    def prepare(window):
        # Limit the expensive like/comment joins to this page, in the same SQL statement.
        selected = Article.objects.filter(pk__in=window.values("pk"))
        return summaries(selected, request.user).order_by(order, "-pk")

    return Response(page(request, query.order_by(order, "-pk"), summary, prepare=prepare))


@api_view(["GET", "PUT", "DELETE"])
def detail(request, pk):
    if request.method == "GET":
        a = get_object_or_404(summaries(visible(request.user), request.user), pk=pk)
        body = content(a)
        return Response({**summary(a), "body": body, "verified": verified(a, body),
                         "signature": a.signature, "public_key": a.public_key, "author_id": a.author_id, "cover": a.cover_id})
    with transaction.atomic():
        a = owned(request, pk, lock=True)
        if request.method == "DELETE":
            audit(request.user, "article.delete", pk)
            a.delete()
            return Response(status=204)
        write(a, request.data)
        audit(request.user, "article.update", f"{a.pk} v{a.version} {a.visibility}")
    return Response({"id": pk, "version": a.version})


@api_view(["PUT", "DELETE"])
@transaction.atomic
def reaction(request, pk, kind):
    user = member(request)
    a = get_object_or_404(Article.objects.select_for_update(), pk=pk, visibility="public")
    relation = a.likes if kind == "like" else a.bookmarks
    if request.method == "PUT":
        relation.add(user)
    else:
        relation.remove(user)
    return Response({"active": request.method == "PUT", "count": relation.count()})


@transaction.atomic
def comments(request, pk, cid=None):
    query = visible(request.user)
    if request.method in ("POST", "DELETE"):
        query = query.select_for_update()
    if request.method == "POST":
        query = query.filter(visibility="public")
    a = get_object_or_404(query, pk=pk)
    if request.method == "DELETE":
        user = member(request)
        c = get_object_or_404(a.comments, pk=cid)
        if c.author_id != user.pk:
            if role(user) == "member":
                raise PermissionDenied()
            from .security import fresh
            fresh(request)
        with transaction.atomic():
            audit(user, "comment.delete", c.pk)
            c.delete()
        return Response(status=204)
    if request.method == "POST":
        user = member(request)
        text = request.data.get("text")
        if not isinstance(text, str) or not 0 < len(text.strip()) <= 2000:
            raise ValidationError("评论长度应为 1 至 2000 字")
        parent_id = request.data.get("parent")
        parent = None
        if parent_id is not None:
            if type(parent_id) is not int or not 0 < parent_id < 2**63:
                raise ValidationError("无效的回复对象")
            parent = get_object_or_404(a.comments, pk=parent_id)
        c = Comment.objects.create(article=a, author=user, text=text.strip(), parent=parent)
        return Response({"id": c.pk}, status=201)
    return Response(page(request, authors(a.comments).select_related("parent__author").order_by("-pk"),
                         lambda c: {"id": c.pk, **byline(c), "text": c.text, "created": c.created,
                                    "parent": c.parent_id, "reply_to": c.parent.author.username if c.parent_id else None}))
