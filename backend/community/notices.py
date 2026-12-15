from django.db import IntegrityError, transaction
from django.db.models import F, Q, Exists, OuterRef
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .common import audit, page
from .console import search
from .models import Announcement, Article, BlogLink, Comment, Report
from .permissions import administrator, member, staff


class Notice(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = ["id", "title", "text", "published", "updated"]


@api_view(["GET"])
def published(request):
    rows = Announcement.objects.filter(published=True).order_by("-updated", "-pk")
    return Response(page(request, rows, lambda row: Notice(row).data))


def announcements(request, pk=None):
    administrator(request)
    if request.method == "GET":
        q = search(request)
        rows = Announcement.objects.filter(Q(title__icontains=q) | Q(text__icontains=q))
        return Response(page(request, rows.order_by("-updated", "-pk"), lambda row: Notice(row).data))
    with transaction.atomic():
        item = get_object_or_404(Announcement.objects.select_for_update(), pk=pk) if pk else None
        if request.method == "DELETE":
            audit(request.user, "announcement.delete", pk)
            item.delete()
            return Response(status=204)
        data = Notice(item, data=request.data)
        data.is_valid(raise_exception=True)
        item = data.save()
        audit(request.user, "announcement.publish" if item.published else "announcement.save", item.pk)
        return Response(data.data, status=200 if pk else 201)


class Complaint(serializers.ModelSerializer):
    class Meta:
        model = Report
        fields = ["kind", "target", "reason"]
        validators = []


def targets():
    return {
        "article": Article.objects.filter(visibility="public"),
        "comment": Comment.objects.filter(article__visibility="public"),
        "site": BlogLink.objects.filter(status="approved"),
    }


@api_view(["POST"])
def report(request):
    user = member(request)
    data = Complaint(data=request.data)
    data.is_valid(raise_exception=True)
    try:
        with transaction.atomic():
            kind = data.validated_data["kind"]
            get_object_or_404(targets()[kind].select_for_update(), pk=data.validated_data["target"])
            entry = data.save(reporter=user)
            audit(user, "report.submit", entry.pk)
    except IntegrityError:
        raise ValidationError("你已提交过举报，请等待处理")
    return Response({"id": entry.pk}, status=201)


class Decision(serializers.Serializer):
    status = serializers.ChoiceField(["resolved", "dismissed"])
    note = serializers.CharField(max_length=500)


def reports(request, pk=None):
    staff(request)
    if request.method == "PATCH":
        data = Decision(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            row = get_object_or_404(Report.objects.select_for_update(), pk=pk)
            if row.status != "pending":
                raise ValidationError("该举报已处理")
            row.handler = request.user
            row.handled = timezone.now()
            row.status = data.validated_data["status"]
            row.note = data.validated_data["note"]
            row.save()
            audit(request.user, "report." + row.status, pk)
        return Response(status=204)
    q = search(request)
    rows = Report.objects.select_related("reporter", "handler").filter(
        Q(reason__icontains=q) | Q(note__icontains=q) | Q(reporter__username__icontains=q)
    )
    if request.query_params.get("status"):
        rows = rows.filter(status=request.query_params["status"])
    for kind, queryset in targets().items():
        rows = rows.annotate(**{kind: Exists(queryset.filter(pk=OuterRef("target")))})
    return Response(
        page(
            request,
            rows.order_by(F("handled").desc(nulls_first=True), "-pk"),
            lambda r: {
                "id": r.pk,
                "kind": r.kind,
                "target": r.target,
                "available": getattr(r, r.kind),
                "reason": r.reason,
                "status": r.status,
                "reporter": r.reporter.username if r.reporter else "已注销",
                "note": r.note,
                "handler": r.handler.username if r.handler else "",
                "created": r.created,
                "handled": r.handled,
            },
        )
    )
