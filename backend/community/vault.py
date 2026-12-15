import base64
import hashlib
import json
import os
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.keywrap import aes_key_wrap, aes_key_unwrap, InvalidUnwrap
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response

from .common import audit, page
from .crypto import canonical, key
from .models import PrivateArticle, PrivateVersion
from .permissions import member
from .security import fresh


def key_id(kek):
    return hashlib.sha256(kek).hexdigest()


def wrapping_key(identifier):
    keys = [
        key("HUB_VAULT_KEK"),
        *(
            base64.b64decode(value, validate=True)
            for value in os.getenv("HUB_PAST_VAULT_KEKS", "").split(",")
            if value
        ),
    ]
    for kek in keys:
        if key_id(kek) == identifier:
            return kek
    raise InvalidUnwrap()


def aad(article, number):
    return canonical(["LNH-private-v1", article.pk, article.owner_id, number])


def decrypt(article, row):
    try:
        dek = aes_key_unwrap(wrapping_key(row.key_id), bytes(row.wrapped_key))
        return json.loads(
            AESGCM(dek).decrypt(bytes(row.nonce), bytes(row.ciphertext), aad(article, row.number))
        )
    except (InvalidUnwrap, InvalidTag, ValueError):
        raise APIException("私密版本完整性校验失败")


def encrypt_version(article, number, fields):
    dek = AESGCM.generate_key(bit_length=256)
    kek = key("HUB_VAULT_KEK")
    nonce = secrets.token_bytes(12)
    PrivateVersion.objects.create(
        article=article,
        number=number,
        nonce=nonce,
        key_id=key_id(kek),
        wrapped_key=aes_key_wrap(kek, dek),
        ciphertext=AESGCM(dek).encrypt(nonce, canonical(fields), aad(article, number)),
    )


class PrivateInput(serializers.Serializer):
    title = serializers.CharField(max_length=140)
    summary = serializers.CharField(max_length=500, allow_blank=True)
    body = serializers.CharField(max_length=100000, trim_whitespace=False)
    base_version = serializers.IntegerField(min_value=0)

    def validate(self, attrs):
        if set(self.initial_data) != set(self.fields):
            raise ValidationError("仅接受标题、摘要、正文与版本号")
        return attrs


def vault(request, pk=None, number=None):
    owner = member(request)
    fresh(request)
    rows = PrivateArticle.objects.filter(owner=owner)
    if request.method == "GET":
        if pk is None:
            return Response(
                page(
                    request,
                    rows.order_by("-updated"),
                    lambda a: {"id": a.pk, "version": a.version, "updated": a.updated},
                )
            )
        article = get_object_or_404(rows, pk=pk)
        row = get_object_or_404(article.versions, number=article.version if number is None else number)
        return Response({**decrypt(article, row), "id": pk, "version": row.number})
    with transaction.atomic():
        article = (
            get_object_or_404(rows.select_for_update(), pk=pk)
            if pk is not None
            else PrivateArticle(owner=owner, version=0)
        )
        if request.method == "DELETE":
            audit(owner, "private.delete", pk)
            article.delete()
            return Response(status=204)
        data = PrivateInput(data=request.data)
        data.is_valid(raise_exception=True)
        fields = dict(data.validated_data)
        if fields.pop("base_version") != article.version:
            return Response({"detail": "私密文章版本已更新"}, status=409)
        article.version += 1
        article.save()
        encrypt_version(article, article.version, fields)
        audit(owner, "private.save", article.pk)
        return Response({"id": article.pk, "version": article.version}, status=200 if pk else 201)
