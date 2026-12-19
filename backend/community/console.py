from collections import Counter
from datetime import timedelta

from django.db import transaction, IntegrityError
from django.db.models import Count, Q, F
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .common import User, audit, is_official, official_flag, page, target_filter
from .content import IMAGE_PATH, snapshot, write
from .models import Article, Audit, BlogLink, Comment, Report, SiteTraffic, Term
from .permissions import administrator, staff


def search(request):
    return request.query_params.get("q", "").strip()[:100]


def event_page(request):
    events = Audit.objects.select_related("actor").order_by("-pk")
    q = search(request)
    if q:
        events = events.filter(
            Q(actor__username__icontains=q) | Q(operating_as__icontains=q) | Q(event__icontains=q) | Q(subject__icontains=q)
        )
    return page(
        request,
        events,
        lambda e: {
            "id": e.pk,
            "actor": e.actor.username if e.actor else ("系统" if e.event.startswith(("launch.", "column.")) else "访客"),
            "event": e.event,
            "operating_as": e.operating_as,
            "subject": e.subject,
            "created": e.created,
        },
    )


@api_view(["GET"])
def logs(request):
    staff(request)
    return Response(event_page(request))


@api_view(["GET"])
def dashboard(request):
    staff(request)
    posts = Article.objects.filter(visibility="public")
    comments = Comment.objects.filter(article__visibility="public")
    sites = BlogLink.objects
    today = timezone.localdate()
    days = [today - timedelta(days=i) for i in reversed(range(7))]

    def daily(rows, field):
        counts = (
            rows.annotate(day=TruncDate(field))
            .filter(day__gte=days[0])
            .order_by()
            .values("day")
            .annotate(total=Count("pk"))
        )
        values = {row["day"]: row["total"] for row in counts}
        return [values.get(day, 0) for day in days]

    return Response(
        {
            "stats": {
                "成员": User.objects.filter(is_active=True).count(),
                "文章": posts.count(),
                "评论": comments.count(),
                "站点": sites.filter(status="approved").count(),
                "待审核": sites.filter(status="pending").count(),
                "访问量": SiteTraffic.objects.get_or_create(pk=1)[0].views,
                "待处理举报": Report.objects.filter(status="pending").count(),
            },
            "trend": {
                "days": days,
                "articles": daily(posts, "published_at"),
                "comments": daily(comments, "created"),
            },
            "categories": list(
                posts.values("category").annotate(count=Count("pk")).order_by("-count", "category")
            ),
            "events": event_page(request),
        }
    )


def articles(request, pk=None):
    staff(request)
    posts = Article.objects.filter(visibility="public")
    if pk is None:
        posts = target_filter(request, posts)
        q = search(request)
        if q:
            posts = posts.filter(
                Q(title__icontains=q)
                | Q(author__username__icontains=q)
                | Q(category__icontains=q)
                | Q(tags__icontains=q)
                | Q(body__icontains=q)
            )
        rows = posts.order_by("-updated", "-pk").values(
            "id", "title", "category", "tags", "version", "updated", author_name=F("author__username"),
            author_official=official_flag("author_id")
        )
        return Response(page(request, rows, lambda row: {"author": row.pop("author_name"), **row}))
    with transaction.atomic():
        post = get_object_or_404(posts.select_for_update(), pk=pk)
        if not request.user.is_superuser and is_official(post.author):
            administrator(request)
        if request.method == "DELETE":
            audit(request.user, "moderation.remove", pk)
            post.delete()
            return Response(status=204)
        if request.method == "PUT":
            if set(request.data) != {"title", "body", "tags", "category", "base_version"}:
                raise ValidationError("请提交标题、正文、分类、标签和当前版本号")
            # A moderator must never publish an author's unpublished upload by guessing its URL.
            body = request.data["body"]
            if not isinstance(body, str) or not set(IMAGE_PATH.findall(body)).issubset(
                IMAGE_PATH.findall(post.body)
            ):
                raise ValidationError("审核编辑仅允许保留原文中的站内图片")
            write(post, {**request.data, "visibility": "public"})
            audit(request.user, "moderation.edit", pk)
        return Response({**snapshot(post), "id": pk, "version": post.version})


def comments(request, pk=None):
    staff(request)
    rows = Comment.objects.filter(article__visibility="public").select_related("article", "author")
    if pk is not None:
        with transaction.atomic():
            row = get_object_or_404(rows.select_for_update(of=("self", "article")), pk=pk)
            audit(request.user, "comment.delete", pk)
            row.delete()
        return Response(status=204)
    rows = target_filter(request, rows)
    q = search(request)
    if q:
        rows = rows.filter(
            Q(text__icontains=q) | Q(author__username__icontains=q) | Q(article__title__icontains=q)
        )
    return Response(
        page(
            request,
            rows.order_by("-pk"),
            lambda row: {
                "id": row.pk,
                "article": row.article_id,
                "title": row.article.title,
                "author": row.author.username,
                "text": row.text,
                "created": row.created,
            },
        )
    )


class TermInput(serializers.ModelSerializer):
    class Meta:
        model = Term
        fields = ["id", "kind", "name"]

    def validate(self, data):
        if self.instance and self.instance.kind != data["kind"]:
            raise ValidationError("无法更改词条类型")
        if data["kind"] == "tag" and (len(data["name"]) > 32 or any(c in data["name"] for c in ",，")):
            raise ValidationError("标签最多 32 个字符且不能包含逗号")
        return data


@api_view(["GET"])
def vocabulary(request):
    return Response(
        {
            "categories": list(
                Term.objects.filter(kind="category").order_by("name").values_list("name", flat=True)
            ),
            "tags": list(
                Term.objects.filter(kind="tag").order_by("name").values_list("name", flat=True)
            ),
        }
    )


def terms(request, pk=None):
    staff(request)
    posts = Article.objects.filter(visibility="public")
    if request.method == "GET":
        rows = Term.objects.filter(name__icontains=search(request)).order_by("kind", "name")
        counts = Counter()
        for category, tags in posts.values_list("category", "tags").iterator():
            counts["category", category] += 1
            counts.update(("tag", name) for name in tags)
        return Response(
            page(
                request,
                rows,
                lambda t: {"id": t.pk, "kind": t.kind, "name": t.name, "count": counts[t.kind, t.name]},
            )
        )
    with transaction.atomic():
        term = get_object_or_404(Term.objects.select_for_update(), pk=pk) if pk else None
        previous = term.name if term else None
        if request.method == "DELETE":
            if term.kind == "category" and posts.filter(category=previous).exists():
                raise ValidationError("分类仍有公开文章，请先移动文章或重命名分类")
            term.delete()
            replacement = None
        else:
            data = TermInput(term, data=request.data)
            data.is_valid(raise_exception=True)
            try:
                term = data.save()
            except IntegrityError:
                raise ValidationError("词条已存在")
            replacement = term.name
        if previous and previous != replacement:
            affected = (
                posts.filter(category=previous)
                if term.kind == "category"
                else posts.filter(tags__contains=[previous])
            )
            for article in affected.annotate(official=official_flag("author_id")).select_for_update().order_by("pk"):
                if article.official:
                    administrator(request)
                fields = snapshot(article)
                if term.kind == "category":
                    fields["category"] = replacement
                else:
                    fields["tags"] = [
                        replacement if t == previous else t
                        for t in article.tags
                        if t != previous or replacement
                    ]
                write(article, fields)
                audit(request.user, "moderation.reclassify", article.pk)
        audit(request.user, "term." + request.method.lower(), pk or term.pk)
        return Response(status=204) if not replacement else Response(TermInput(term).data)
