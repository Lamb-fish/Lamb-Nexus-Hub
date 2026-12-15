"""Roles use Django's user flags. Ownership is scoped by the authenticated user."""
from django.db.models import Q
from rest_framework.exceptions import NotAuthenticated, PermissionDenied

from .models import Article


def role(user):
    if user.is_superuser:
        return "admin"
    return "moderator" if user.is_staff else "member"


def member(request):
    if not request.user.is_authenticated:
        raise NotAuthenticated("请先登录")
    return request.user


def staff(request):
    if role(member(request)) == "member":
        raise PermissionDenied("需要管理权限")


def administrator(request):
    if not member(request).is_superuser:
        raise PermissionDenied("该操作需要管理员权限")


def visible(user):
    access = Q(visibility="public")
    if user.is_authenticated:
        access |= Q(author=user, visibility="draft")
    return Article.objects.filter(access)
