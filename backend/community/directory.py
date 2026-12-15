import hashlib
import time
from collections import Counter

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q, Case, When, Value
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_safe
from rest_framework import serializers
from rest_framework.decorators import api_view, parser_classes
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from .common import User, audit, page, target_filter
from .external import OWNER_URL, external_url
from .media import jpeg_bytes
from .permissions import staff, member, administrator
from .models import Article, BlogLink, Comment, SiteTraffic


class Site(serializers.ModelSerializer):
    cover_url = serializers.SerializerMethodField()
    owner_pick = serializers.SerializerMethodField()

    class Meta:
        model = BlogLink
        fields = ["id", "title", "url", "description", "category", "status", "featured", "recommended", "cover_url", "owner_pick"]
        read_only_fields = ["status", "featured", "recommended"]

    def get_owner_pick(self, obj):
        return obj.url == OWNER_URL

    def get_cover_url(self, obj):
        return reverse("site-cover", args=[obj.pk, obj.screenshot_digest]) if obj.screenshot_digest else ""

    def validate_url(self, value):
        url = external_url(value)
        if len(url) > 200:
            raise ValidationError("网址过长")
        return url


class Review(serializers.Serializer):
    status = serializers.ChoiceField(["approved", "rejected"])
    featured = serializers.BooleanField(default=False)

    def validate(self, attrs):
        if attrs["featured"] and attrs["status"] != "approved":
            raise ValidationError("仅已通过的站点可设为精选")
        return attrs


def save_site(request, site=None, submission=False):
    data = Site(instance=site, data=request.data)
    data.is_valid(raise_exception=True)
    extra = {}
    if submission:
        image = jpeg_bytes(request.FILES.get("screenshot"), 4 * 1024 * 1024, 16_000_000, 1440)
        extra.update(screenshot=image, screenshot_digest=hashlib.sha256(image).hexdigest(),
                     submitter=request.user, status="pending", featured=False)
    try:
        with transaction.atomic():
            site = data.save(**extra)
            audit(request.user, "directory.submit" if submission else "directory.save", site.pk)
    except IntegrityError:
        raise ValidationError("站点地址已存在")
    return Response(Site(site).data, status=201 if submission else 200)


@api_view(["POST"])
@parser_classes([MultiPartParser])
def submit(request):
    member(request)
    return save_site(request, submission=True)


@require_safe
def cover(request, pk, digest):
    sites = BlogLink.objects.only("screenshot")
    if not (request.user.is_staff or request.user.is_superuser):
        sites = sites.filter(status="approved")
    site = get_object_or_404(sites, pk=pk, screenshot_digest=digest)
    response = HttpResponse(bytes(site.screenshot), content_type="image/jpeg")
    response["Cache-Control"] = "private, no-store"
    return response


def directory(request, pk=None):
    if request.method == "GET":
        params = request.query_params
        sites = BlogLink.objects.defer("screenshot")
        if params.get("scope") == "review":
            staff(request)
            sites = target_filter(request, sites).order_by(Case(When(status="pending", then=Value(0)), default=Value(1)), "-pk")
        else:
            sites = sites.filter(status="approved").order_by(
                Case(When(url=OWNER_URL, then=Value(0)), default=Value(1)), "-recommended", "-featured", "-pk")
        if params.get("recommended") == "1":
            sites = sites.filter(recommended=True)
        if params.get("featured") == "1":
            sites = sites.filter(featured=True)
        if params.get("category"):
            sites = sites.filter(category=params["category"])
        q = params.get("q", "").strip()[:100]
        if q:
            sites = sites.filter(Q(title__icontains=q) | Q(description__icontains=q) |
                                 Q(category__icontains=q) | Q(url__icontains=q))
        return Response(page(request, sites, lambda b: Site(b).data))
    staff(request)
    if request.method == "POST":
        return save_site(request)
    with transaction.atomic():
        site = get_object_or_404(BlogLink.objects.select_for_update().defer("screenshot"), pk=pk)
        if site.url == OWNER_URL:
            raise ValidationError("站长推荐为固定外链")
        if site.recommended and request.method in ("PUT", "DELETE"):
            administrator(request)
        if request.method == "DELETE":
            audit(request.user, "directory.delete", site.pk)
            site.delete()
            return Response(status=204)
        if request.method == "PATCH":
            if "recommended" in request.data:
                administrator(request)
                if set(request.data) != {"recommended"} or type(request.data["recommended"]) is not bool:
                    raise ValidationError("请指定站长推荐状态")
                if site.status != "approved":
                    raise ValidationError("仅可推荐已审核站点")
                site.recommended = request.data["recommended"]
                site.save(update_fields=["recommended"])
                audit(request.user, "directory.recommend" if site.recommended else "directory.unrecommend", site.pk)
                return Response(Site(site).data)
            review = Review(data=request.data)
            review.is_valid(raise_exception=True)
            site.status = review.validated_data["status"]
            site.featured = review.validated_data["featured"]
            if site.status != "approved":
                site.recommended = False
            site.save(update_fields=["status", "featured", "recommended"])
            audit(request.user, "directory." + ("featured" if site.featured else site.status), site.pk)
            return Response(Site(site).data)
        return save_site(request, site)


@api_view(["POST"])
@csrf_protect
def visit(request):
    SiteTraffic.objects.get_or_create(pk=1)
    SiteTraffic.objects.filter(pk=1).update(views=F("views") + 1)
    return Response(status=204)


@api_view(["GET"])
def overview(request):
    posts = Article.objects.filter(visibility="public")
    categories = list(posts.values("category").annotate(count=Count("pk")).order_by("-count", "category"))
    tags = Counter(tag for group in posts.order_by().values_list("tags", flat=True).iterator() for tag in group)
    traffic, _ = SiteTraffic.objects.get_or_create(pk=1)
    return Response({"articles": posts.count(), "members": User.objects.filter(is_active=True).count(),
                     "sites": BlogLink.objects.filter(status="approved").count(),
                     "comments": Comment.objects.filter(article__visibility="public").count(),
                     "views": traffic.views, "counting_since": traffic.started,
                     "uptime_seconds": int(time.monotonic() - settings.SERVICE_START),
                     "categories": categories, "tags": tags.most_common()})
