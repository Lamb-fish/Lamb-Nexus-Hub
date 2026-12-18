import hashlib
import re
from .external import external_url
from .parsers import ObjectJSONParser

from django.db import transaction
from django.db.models import Count, Q, Exists, OuterRef
from django.http import HttpResponse
from django.views.decorators.http import require_safe
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from .common import User, account, audit, official_flag, page, profile, public_profile
from .media import jpeg_bytes
from .models import Follow, Profile, THEMES
from .permissions import member


class Settings(serializers.Serializer):
    blog_title = serializers.CharField(max_length=80, allow_blank=True, required=False)
    accent = serializers.RegexField(r"^#[0-9A-Fa-f]{6}\Z", allow_blank=True, required=False)
    background = serializers.FileField(required=False)
    clear_background = serializers.BooleanField(required=False)
    nickname = serializers.CharField(max_length=60, allow_blank=True, required=False)
    bio = serializers.CharField(max_length=240, allow_blank=True)
    theme = serializers.ChoiceField(THEMES)
    github_url = serializers.URLField(max_length=300, allow_blank=True, required=False)
    blog_url = serializers.URLField(max_length=500, allow_blank=True, required=False)

    def validate_github_url(self, value):
        if value and not re.fullmatch(r"https://github\.com/[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?/?", value):
            raise serializers.ValidationError("请输入 https://github.com/用户名 格式的个人主页")
        return value.rstrip("/")

    def validate_blog_url(self, value):
        normalized = external_url(value)
        if len(normalized) > 500:
            raise serializers.ValidationError("网址过长")
        return normalized

    def validate(self, attrs):
        extra = self.initial_data.keys() - self.fields.keys()
        if extra:
            raise serializers.ValidationError({k: "此字段不可设置" for k in extra})
        return attrs


@api_view(["GET", "PUT", "PATCH"])
@parser_classes([ObjectJSONParser, MultiPartParser])
def settings_view(request):
    user = member(request)
    if request.method != "GET":
        data = Settings(data=request.data, partial=request.method == "PATCH")
        data.is_valid(raise_exception=True)
        upload = data.validated_data.pop("background", None)
        clear = data.validated_data.pop("clear_background", False)
        if upload or clear:
            image = jpeg_bytes(upload, 4 * 1024 * 1024, 16_000_000, 1920) if upload else b""
            data.validated_data["background_blob"] = image
            data.validated_data["background_digest"] = hashlib.sha256(image).hexdigest() if image else ""
        if data.validated_data:
            with transaction.atomic():
                p = profile(user)
                for field, value in data.validated_data.items():
                    setattr(p, field, value)
                p.save(update_fields=list(data.validated_data))
                audit(user, "profile.update", user.pk)
    return Response(account(user))


@api_view(["PUT", "DELETE"])
@parser_classes([MultiPartParser])
def avatar(request):
    user = member(request)
    blob = jpeg_bytes(request.FILES.get("avatar"), 768 * 1024, 8_000_000, 256) if request.method == "PUT" else b""
    with transaction.atomic():
        p = profile(user)
        p.avatar_blob = blob
        p.avatar_digest = hashlib.sha256(blob).hexdigest() if blob else ""
        p.save(update_fields=["avatar_blob", "avatar_digest"])
        audit(user, "profile.avatar", user.pk)
    return Response(account(user))


@require_safe
def avatar_image(request, pk, digest):
    p = get_object_or_404(Profile.objects.only("avatar_blob"), user_id=pk, avatar_digest=digest, user__is_active=True)
    return HttpResponse(bytes(p.avatar_blob), content_type="image/jpeg")


@require_safe
def background(request, pk, digest):
    p = get_object_or_404(Profile.objects.only("background_blob"), user_id=pk,
                          background_digest=digest, user__is_active=True)
    return HttpResponse(bytes(p.background_blob), content_type="image/jpeg")


@api_view(["GET", "PUT", "DELETE"])
def blog(request, name):
    target = get_object_or_404(User, username=name, is_active=True)
    if request.method != "GET":
        actor = member(request)
        if actor == target:
            raise serializers.ValidationError("无法关注自己")
        if request.method == "PUT":
            Follow.objects.get_or_create(user=actor, target=target)
        else:
            Follow.objects.filter(user=actor, target=target).delete()
    return Response({**public_profile(profile(target), target), "followers": target.followers.count(),
                     "following": request.user.is_authenticated and target.followers.filter(user=request.user).exists()})


@api_view(["GET"])
def plaza(request):
    q = request.query_params.get("q", "")[:100]
    profiles = Profile.objects.select_related("user").defer("avatar_blob", "background_blob", "totp", "pending_totp").filter(
        user__is_active=True).filter(Q(user__username__icontains=q) | Q(nickname__icontains=q) |
                                    Q(bio__icontains=q) | Q(blog_title__icontains=q)).annotate(
        official=official_flag("user_id"),
        posts=Count("user__articles", filter=Q(user__articles__visibility="public"), distinct=True),
        followers=Count("user__followers", distinct=True)).filter(posts__gt=0).order_by("-posts", "user_id")
    if request.user.is_authenticated:
        profiles = profiles.annotate(following=Exists(Follow.objects.filter(
            user=request.user, target_id=OuterRef("user_id"))))
    return Response(page(request, profiles, lambda p: {**public_profile(p, p.user),
                                                      "posts": p.posts, "followers": p.followers,
                                                      "following": getattr(p, "following", False)}))
