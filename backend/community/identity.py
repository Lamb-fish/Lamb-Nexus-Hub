"""Session-bound editorial delegation. Never log in as a target or copy permissions."""
import re

from django.contrib.auth.models import Group
from django.db import transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token, rotate_token
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .column_keys import provision
from .common import COLUMN_GROUPS, GRANTED_GROUP, User, account, audit, avatar_url, is_official
from .models import Audit, Profile
from .permissions import administrator

SESSION = "operating_column"
# Scope mutations narrowly, including for future API endpoints.
WRITE = re.compile(r"/api/(?:identity|auth/logout|account(?:/avatar)?|article-images|"
                   r"articles(?:/[0-9]+(?:/withdraw)?)?|visits)/")
READ = re.compile(r"/api/(?:session|identity|account|overview|announcements|vocabulary|signing-keys|"
                  r"articles(?:/.*)?|article-images/.*|avatars/.*|backgrounds/.*|blogs(?:/.*)?|sites(?:/.*)?)/")


def eligible():
    return User.objects.filter(is_active=True, is_superuser=False, is_staff=False,
                               groups__name__in=COLUMN_GROUPS)


def permitted(actor, session):
    return (actor.is_authenticated and actor.is_active and actor.is_superuser
            and session.get("factor_user") == actor.pk
            and Profile.objects.filter(user=actor).exclude(totp=b"").exists())


def rotate(request):
    request.session.cycle_key()
    rotate_token(request)


def scope(request):
    current = request.session.get(SESSION)
    if not current:
        return None
    actor = request.user
    target = None
    if permitted(actor, request.session):
        target = eligible().filter(pk=current["id"]).first()
        if target and not User.groups.through.objects.filter(
            pk=current["grant"], user=target, group__name__in=COLUMN_GROUPS
        ).exists():
            target = None
    if not target:
        request.session.pop(SESSION, None)
        rotate(request)
        audit(actor, "identity.expired", current["id"])
        return JsonResponse({"detail": "栏目授权已失效，请刷新页面"}, status=403)
    target.operator = actor
    request.user = request._cached_user = target
    policy = READ if request.method in ("GET", "HEAD", "OPTIONS") else WRITE
    if not policy.fullmatch(request.path_info):
        if request.path_info.startswith(("/api/", "/maintenance/")):
            audit(target, "identity.denied", request.method)
            return JsonResponse({"detail": "请先返回个人身份"}, status=403)
    return None


@api_view(["GET", "POST"])
def identity(request):
    from .security import fresh

    actor = getattr(request.user, "operator", request.user)
    if not permitted(actor, request.session):
        raise PermissionDenied("仅完成双因素认证的超级管理员可切换栏目")
    if request.method == "GET":
        rows = eligible().order_by("pk").values_list("pk", "username", "profile__nickname",
                                                     "profile__avatar_digest")
        return Response([{"id": pk, "name": name, "nickname": nickname or name,
                          "avatar_url": avatar_url(pk, digest)} for pk, name, nickname, digest in rows])
    target_id = request.data.get("column")
    if set(request.data) != {"column"} or (target_id is not None and
            (type(target_id) is not int or not 0 < target_id < 2**63)):
        raise ValidationError("请指定栏目编号或返回个人身份")
    if target_id is None:
        if SESSION not in request.session:
            raise ValidationError("已经是个人身份")
        audit(request.user, "identity.return", actor.pk)
        request.session.pop(SESSION)
        target = actor
    else:
        fresh(request)
        target = get_object_or_404(eligible(), pk=target_id)
        grant = get_object_or_404(User.groups.through, user=target, group__name__in=COLUMN_GROUPS)
        request.session[SESSION] = {"id": target.pk, "grant": grant.pk}
        target.operator = actor
        audit(target, "identity.switch", target.pk)
    rotate(request)
    return Response({"user": account(target), "csrf": get_token(request)})


@api_view(["PUT"])
@transaction.atomic
def official(request, pk):
    administrator(request)
    from .security import fresh
    fresh(request)
    if not permitted(request.user, request.session):
        raise PermissionDenied("需要管理员双因素认证")
    if set(request.data) != {"official"} or type(request.data["official"]) is not bool:
        raise ValidationError("请明确指定官方栏目状态")
    user = get_object_or_404(User.objects.select_for_update(), pk=pk)
    grant = request.data["official"]
    if user.is_superuser or user.is_staff or (grant and not user.is_active):
        raise PermissionDenied("仅可授予已启用的普通账号")
    if grant != is_official(user):
        if grant:
            group, _ = Group.objects.get_or_create(name=GRANTED_GROUP)
            provision(user)
            user.groups.add(group)
        else:
            user.groups.remove(*Group.objects.filter(name__in=COLUMN_GROUPS))
            user.column_keys.filter(active=True).update(active=False)
        Audit.objects.create(actor=request.user, operating_as=user.username,
                             event="official.grant" if grant else "official.revoke", subject=str(pk))
    return Response({"official": grant})
