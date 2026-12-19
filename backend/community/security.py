import base64
import io
import secrets
import time

import pyotp
import qrcode
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as InvalidPassword
from django.middleware.csrf import get_token, rotate_token
from .identity import scope
from django.db import transaction
from django.http import JsonResponse
from django.utils.crypto import salted_hmac, constant_time_compare
from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .common import User, audit
from .models import Audit, Profile
from .permissions import member
from .throttling import limit


def binding(user, secret):
    uri = pyotp.TOTP(secret).provisioning_uri(user.username, issuer_name="Lamb Nexus Hub")
    output = io.BytesIO()
    qrcode.make(uri).save(output, format="PNG")
    return {
        "secret": secret,
        "uri": uri,
        "qr": "data:image/png;base64," + base64.b64encode(output.getvalue()).decode(),
    }


def recovery_hash(user_id, code):
    return salted_hmac("lnh-recovery", f"{user_id}/{code}", algorithm="sha256").hexdigest()


def issue(profile):
    codes = [secrets.token_hex(12) for _ in range(8)]
    profile.recovery_hashes = [recovery_hash(profile.user_id, code) for code in codes]
    return codes


def prove(profile, code):
    from .two_factor import consume
    from .crypto import unseal

    if not isinstance(code, str):
        return False
    if len(code) == 24:
        digest = recovery_hash(profile.user_id, code)
        for stored in profile.recovery_hashes:
            if constant_time_compare(digest, stored):
                profile.recovery_hashes.remove(stored)
                profile.save(update_fields=["recovery_hashes"])
                return True
        return False
    step = consume(unseal(profile.totp, f"totp:{profile.user_id}"), code, profile.last_step)
    if step is None:
        return False
    profile.last_step = step
    profile.save(update_fields=["last_step"])
    return True


def recent(request):
    return 0 <= time.time() - request.session.get("confirmed_at", 0) < 600


def fresh(request):
    if not recent(request):
        raise PermissionDenied("请先在账号安全中心重新认证（有效期十分钟）")


class SecurityMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated and (
            user.is_superuser or Profile.objects.filter(user=user).exclude(totp=b"").exists()
        ):
            if request.session.get("factor_user") != user.pk:
                logout(request)
        denied = scope(request)
        admin_write = request.path.startswith(
            ("/api/admin/", "/maintenance/", "/api/sites/")
        ) and request.method not in ("GET", "HEAD", "OPTIONS")
        if denied is not None:
            response = denied
        elif (
            admin_write
            and (request.user.is_staff or request.user.is_superuser)
            and not recent(request)
            and request.path != "/api/sites/submit/"
        ):
            response = JsonResponse({"detail": "请在账号安全中心重新认证"}, status=403)
        else:
            response = self.get_response(request)
        if request.path.startswith(("/api/", "/maintenance/")):
            response["Cache-Control"] = "private, no-store"
        return response


@api_view(["GET", "POST"])
def center(request):
    user = member(request)
    if request.method == "GET":
        rows = Audit.objects.filter(
            actor=user,
            event__in=[
                "auth.login",
                "auth.logout",
                "totp.denied",
                "security.revoke",
                "security.confirm",
                "security.password",
            ],
        ).order_by("-pk")
        return Response(
            {"recent": recent(request), "events": list(rows.values("created", "event")[:30])}
        )
    limit(f"security:{user.pk}", 15)
    password = request.data.get("password")
    if not isinstance(password, str) or len(password) > 512 or not user.check_password(password):
        raise ValidationError("认证失败")
    action = request.data.get("action")
    new_password = request.data.get("new_password")
    if action == "password":
        if not isinstance(new_password, str) or not new_password.strip() or len(new_password) > 512:
            raise ValidationError("请提供有效的新密码")
        if new_password == password:
            raise ValidationError("新密码不能与当前密码相同")
        try:
            validate_password(new_password, user)
        except InvalidPassword as exc:
            raise ValidationError(exc.messages)
    if action not in ("confirm", "revoke", "recovery", "password"):
        raise ValidationError("未知操作")
    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk)
        if locked.password != user.password or not locked.is_active:
            raise PermissionDenied("账号状态已变更，请重新登录")
        profile = Profile.objects.select_for_update().get(user=user)
        if profile.totp and not prove(profile, request.data.get("code")):
            raise ValidationError("动态码或恢复码无效")
        codes = []
        if action == "recovery":
            if not profile.totp:
                raise ValidationError("请先启用双因素认证")
            codes = issue(profile)
            profile.save(update_fields=["recovery_hashes"])
        if action in ("revoke", "password"):
            user.set_password(new_password if action == "password" else password)
            user.save(update_fields=["password"])
            update_session_auth_hash(request, user)
        audit(user, "security." + action)
        request.session["confirmed_at"] = time.time()
        if action == "password":
            rotate_token(request)
            return Response({"recovery_codes": [], "csrf": get_token(request)})
        return Response({"recovery_codes": codes})
