from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .common import User, audit, is_official, official_flag, page
from .permissions import administrator, role


def entry(user):
    return {
        "id": user.pk,
        "name": user.username,
        "official": is_official(user),
        "role": role(user),
        "active": user.is_active,
        "joined": user.date_joined,
        "last_login": user.last_login,
    }


@api_view(["GET"])
def members(request):
    administrator(request)
    q = request.query_params.get("q", "").strip()[:100]
    rows = User.objects.filter(Q(username__icontains=q) | Q(profile__nickname__icontains=q))
    return Response(page(request, rows.annotate(official=official_flag("pk")).order_by("-pk"), entry))


@api_view(["PUT"])
@transaction.atomic
def active(request, pk):
    administrator(request)
    if set(request.data) != {"active"} or type(request.data["active"]) is not bool:
        raise ValidationError("请指定账号启用状态")
    target = get_object_or_404(User.objects.select_for_update(), pk=pk)
    if target.is_superuser or target.pk == request.user.pk:
        raise PermissionDenied("受保护的管理员账号")
    target.is_active = request.data["active"]
    target.save(update_fields=["is_active"])
    if not target.is_active:
        # Retire existing sessions permanently, including after account reactivation.
        from django.contrib.sessions.models import Session
        from django.contrib.auth import SESSION_KEY
        from django.utils import timezone

        active_sessions = Session.objects.filter(expire_date__gt=timezone.now())
        keys = [s.pk for s in active_sessions.iterator() if s.get_decoded().get(SESSION_KEY) == str(pk)]
        Session.objects.filter(pk__in=keys).delete()
    audit(request.user, "member.enable" if target.is_active else "member.disable", pk)
    return Response(entry(target))


@api_view(["PUT"])
def change_role(request, pk):
    administrator(request)
    target_role = request.data.get("role")
    if set(request.data) != {"role"} or target_role not in ("member", "moderator"):
        raise ValidationError("可设置的角色为 member 或 moderator")
    with transaction.atomic():
        target = get_object_or_404(User.objects.select_for_update(), pk=pk)
        if is_official(target):
            raise PermissionDenied("官方栏目不能授予管理权限")
        if target.is_superuser:
            raise PermissionDenied("管理员账号只能由运维人员通过服务器管理")
        target.is_staff = target_role == "moderator"
        target.save(update_fields=["is_staff"])
        audit(request.user, "role." + target_role, pk)
    return Response(entry(target))
