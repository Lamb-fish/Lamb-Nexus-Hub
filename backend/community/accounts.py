import time
import base64
import pyotp
from .security import binding, issue, prove
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoError
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .common import User, account, audit, is_official, profile
from .throttling import limit
from .two_factor import consume
from .crypto import seal, unseal
from .models import Profile


def csrf_failure(request, reason=""):
    return JsonResponse({"detail": "CSRF 校验失败，请刷新页面后重试"}, status=403)


@api_view(["GET"])
def session(request):
    return Response({"user": account(request.user), "csrf": get_token(request), "icp_number": settings.HUB_ICP_NUMBER})


class Credentials(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=512, trim_whitespace=False)
    code = serializers.RegexField(r"^(?:[0-9]{6}|[a-f0-9]{24})$", required=False)

    def validate(self, attrs):
        if self.initial_data.keys() - self.fields.keys():
            raise ValidationError("认证请求含有不支持的字段")
        return attrs


@api_view(["POST"])
@csrf_protect
def auth(request, action):
    if action == "logout":
        audit(request.user, "auth.logout")
        logout(request)
        return Response({"user": None, "csrf": get_token(request)})
    data = Credentials(data=request.data)
    data.is_valid(raise_exception=True)
    name, password = data.validated_data["username"], data.validated_data["password"]
    address = request.META.get("HTTP_X_REAL_IP") if settings.TRUST_FRONT_PROXY else None
    limit(f"{action}:ip:{address or request.META.get('REMOTE_ADDR')}", 100)
    limit(action + ":name:" + name.casefold(), 15)
    codes = []
    factor_ok = False
    if action == "register":
        if name in (".", ".."):
            raise ValidationError("请选择有效的博客用户名")
        user = User(username=name)
        try:
            user.full_clean(exclude=["password"])
            validate_password(password, user)
            with transaction.atomic():
                user.set_password(password)
                user.save()
                profile(user)
                audit(user, "auth.register")
        except (IntegrityError, DjangoError) as exc:
            error = exc.messages if isinstance(exc, DjangoError) else ["用户名已被使用"]
            raise ValidationError(error)
    else:
        user = authenticate(request, username=name, password=password)
        if user is None or is_official(user):
            audit(None, "auth.denied")
            raise ValidationError("用户名或密码错误")
        profile(user)
        with transaction.atomic():
            p = Profile.objects.select_for_update().get(user=user)
            code = data.validated_data.get("code")
            if user.is_superuser and not p.totp:
                pending = request.session.get("enrollment", {})
                if pending.get("user") != user.pk or pending.get("expires", 0) < time.time():
                    secret = pyotp.random_base32()
                    encrypted = seal(secret, f"totp:{user.pk}")
                    request.session["enrollment"] = {
                        "user": user.pk,
                        "expires": time.time() + 300,
                        "blob": base64.b64encode(encrypted).decode(),
                    }
                    return Response({"requires_totp": True, **binding(user, secret)})
                encrypted = base64.b64decode(pending["blob"])
                secret = unseal(encrypted, f"totp:{user.pk}")
                if not code:
                    return Response({"requires_totp": True, **binding(user, secret)})
                step = consume(secret, code, -1)
                if step is None:
                    return Response({"detail": "动态码无效"}, status=400)
                p.totp, p.last_step, p.pending_totp = encrypted, step, b""
                codes = issue(p)
                p.save(update_fields=["totp", "last_step", "pending_totp", "recovery_hashes"])
                request.session.pop("enrollment", None)
                factor_ok = True
            elif p.totp:
                code = data.validated_data.get("code")
                if not code:
                    return Response({"requires_totp": True})
                if not prove(p, code):
                    audit(user, "totp.denied")
                    return Response({"detail": "动态码无效或已使用"}, status=400)
                factor_ok = True
    login(request, user)
    request.session["factor_user"] = user.pk if factor_ok else None
    request.session["confirmed_at"] = time.time()
    audit(user, "auth.login")
    return Response({"user": account(user), "csrf": get_token(request), "recovery_codes": codes})
