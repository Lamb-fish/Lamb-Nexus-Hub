import hashlib
import base64

from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .content import content
from .crypto import canonical, check, document, trusted_keys
from .models import ColumnKey, SignedVersion
from .column_keys import genuine
from .permissions import visible


@api_view(["GET"])
def keys(request):
    return Response(
        [
            {
                "public_key": key,
                "sha256": hashlib.sha256(base64.b64decode(key)).hexdigest(),
                "active": index == 0,
            }
            for index, key in enumerate(trusted_keys())
        ] + [
            {"public_key": item.public_key, "author": item.author_id, "issuer": item.issuer,
             "certificate": item.certificate, "active": item.active,
             "sha256": hashlib.sha256(base64.b64decode(item.public_key)).hexdigest()}
            for item in ColumnKey.objects.order_by("pk") if genuine(item)
        ]
    )


@api_view(["GET"])
def receipt(request, pk, number):
    article = get_object_or_404(visible(request.user), pk=pk)
    records = SignedVersion.objects.filter(article=article)
    if request.user.pk != article.author_id:
        records = records.filter(version=article.version)
    record = get_object_or_404(records, version=number)
    doc = record.document
    valid = check(record.public_key, record.signature, canonical(doc))
    valid = (
        valid
        and doc["version"] == number
        and doc["article"] == pk
        and doc["author"] == article.author_id
    )
    if number == article.version:
        valid = (
            valid
            and doc == document(article, content(article))
            and record.signature == article.signature
            and record.public_key == article.public_key
        )
    else:
        snapshot = get_object_or_404(article.revisions, number=number).snapshot
        valid = valid and all(
            snapshot[k] == doc[k] for k in ("title", "visibility", "category", "tags", "cover")
        )
        valid = valid and hashlib.sha256(snapshot["body"].encode()).hexdigest() == doc["body_sha256"]
    return Response(
        {
            "verified": valid,
            "document": doc,
            "signature": record.signature,
            "public_key": record.public_key,
            "canonical_base64": base64.b64encode(canonical(doc)).decode(),
        }
    )
