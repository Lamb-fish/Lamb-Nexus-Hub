from django.contrib.auth import get_user_model
from django.db.models import Count, Exists, F, OuterRef
from django.urls import reverse
from rest_framework.exceptions import ValidationError
from .permissions import role

from .models import Article, Audit, Profile

User = get_user_model()
OFFICIAL_GROUP = "lnh.official.launch.v1"
GRANTED_GROUP = "lnh.official.granted"
COLUMN_GROUPS = (OFFICIAL_GROUP, GRANTED_GROUP)


def official_flag(field):
    return Exists(User.groups.through.objects.filter(user_id=OuterRef(field), group__name__in=COLUMN_GROUPS))


def is_official(user):
    if hasattr(user, "official"):
        return user.official
    return user.groups.filter(name__in=COLUMN_GROUPS).exists()


def audit(user, event, subject=""):
    actor = user if user and user.is_authenticated else None
    effective = actor.username if actor and is_official(actor) else ""
    Audit.objects.create(actor=getattr(actor, "operator", actor), operating_as=effective,
                         event=event, subject=str(subject)[:140])


def profile(user):
    return Profile.objects.defer("avatar_blob", "background_blob").get_or_create(user=user)[0]


def avatar_url(user_id, digest):
    return reverse("profile-avatar", args=[user_id, digest]) if digest else ""


def public_profile(p, user):
    avatar = avatar_url(user.pk, p.avatar_digest)
    return {"official": p.official if hasattr(p, "official") else is_official(user),
            "name": user.username, "nickname": p.nickname, "bio": p.bio, "theme": p.theme,
            "blog_title": p.blog_title, "accent": p.accent,
            "background_url": reverse("blog-background", args=[user.pk, p.background_digest]) if p.background_digest else "",
            "github_url": p.github_url, "blog_url": p.blog_url, "avatar_url": avatar}


def account(user):
    if not user.is_authenticated:
        return None
    p = profile(user)
    return {**public_profile(p, user), "id": user.pk, "role": role(user),
            "staff": user.is_staff or user.is_superuser, "delegated": hasattr(user, "operator"),
            "two_factor": bool(p.totp) and not hasattr(user, "operator")}


def target_filter(request, rows):
    target = request.query_params.get("id")
    if not target:
        return rows
    if not target.isascii() or not target.isdigit() or len(target) > 19 or int(target) >= 2**63:
        raise ValidationError("无效的目标编号")
    return rows.filter(pk=int(target))


def page(request, queryset, render, size=12, *, prepare=None):
    try:
        number = min(100000, max(1, int(request.query_params.get("page", 1))))
    except ValueError:
        raise ValidationError("页码无效")
    start = (number - 1) * size
    total = queryset.count()
    window = queryset[start:start + size]
    if prepare:
        window = prepare(window)
    return {"count": total, "page": number, "items": [render(row) for row in window]}


def authors(query):
    return query.select_related("author").annotate(author_official=official_flag("author_id"),
                                                   nickname=F("author__profile__nickname"),
                                                   avatar_version=F("author__profile__avatar_digest"))


def byline(item):
    return {"author_official": item.author_official, "author": item.author.username, "author_nickname": item.nickname or "",
            "author_avatar_url": avatar_url(item.author_id, item.avatar_version)}


def summaries(query, user):
    query = authors(query).annotate(
        like_count=Count("likes", distinct=True), comment_count=Count("comments", distinct=True))
    if user.is_authenticated:
        query = query.annotate(
            liked=Exists(Article.likes.through.objects.filter(article_id=OuterRef("pk"), user_id=user.pk)),
            saved=Exists(Article.bookmarks.through.objects.filter(article_id=OuterRef("pk"), user_id=user.pk)))
    return query


def summary(a):
    return {"id": a.pk, "title": a.title, **byline(a),
            "category": a.category, "tags": a.tags, "visibility": a.visibility,
            "cover_url": reverse("article-image", args=[a.cover_id]) if a.cover_id else "",
            "version": a.version, "published_at": a.published_at, "excerpt": a.body[:160].partition("\n")[0] if a.author_official else a.body[:160], "created": a.created, "updated": a.updated,
            "likes": a.like_count, "comments": a.comment_count,
            "liked": getattr(a, "liked", False), "saved": getattr(a, "saved", False)}
