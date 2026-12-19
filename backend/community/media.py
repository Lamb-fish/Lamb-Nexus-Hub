import hashlib
from io import BytesIO

from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_safe
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework.decorators import api_view, parser_classes
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from .models import ArticleImage
from .common import audit
from .permissions import member


def jpeg_bytes(upload, max_bytes, max_pixels, longest_side):
    if upload is None or not 0 < upload.size <= max_bytes:
        raise ValidationError(f"请选择不超过 {max_bytes // 1024} KiB 的 PNG、JPEG 或 WebP 图片")
    try:
        with Image.open(upload, formats=("PNG", "JPEG", "WEBP")) as picture:
            if picture.width * picture.height > max_pixels:
                raise ValidationError(f"图片最多支持 {max_pixels // 10000} 万像素")
            picture.thumbnail((longest_side, longest_side), Image.Resampling.LANCZOS)
            pixels = ImageOps.exif_transpose(picture).convert("RGBA")
            canvas = Image.new("RGB", pixels.size, "white")
            canvas.paste(pixels, mask=pixels.getchannel("A"))
            output = BytesIO()
            canvas.save(output, "JPEG", quality=85)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise ValidationError("无法读取图片，请上传有效的 PNG、JPEG 或 WebP 文件")


@api_view(["POST"])
@parser_classes([MultiPartParser])
def upload(request):
    owner = member(request)
    data = jpeg_bytes(request.FILES.get("image"), 4 * 1024 * 1024, 16_000_000, 1920)
    asset, created = ArticleImage.objects.defer("data").get_or_create(
        owner=owner, digest=hashlib.sha256(data).hexdigest(), defaults={"data": data})
    audit(owner, "article.image", asset.pk)
    return Response({"id": asset.pk, "url": reverse("article-image", args=[asset.pk])},
                    status=201 if created else 200)


@require_safe
def image(request, image_id):
    access = Q(articles__visibility="public")
    if request.user.is_authenticated:
        access |= Q(owner=request.user)
    asset = get_object_or_404(ArticleImage.objects.filter(access).distinct(), pk=image_id)
    response = HttpResponse(bytes(asset.data), content_type="image/jpeg")
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
