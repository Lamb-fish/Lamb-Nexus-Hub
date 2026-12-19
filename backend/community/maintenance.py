from django.contrib import admin
from django.shortcuts import redirect

from .common import audit
from .models import Announcement, Audit, SiteTraffic


class MaintenanceSite(admin.AdminSite):
    site_header = "Lamb Nexus Hub · 系统维护"
    site_title = "系统维护"
    index_title = "维护工具"

    def has_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    def login(self, request, extra_context=None):
        # Authentication, login throttling and TOTP belong to the community login flow.
        return redirect("/account" if request.user.is_authenticated else "/auth")


site = MaintenanceSite(name="maintenance")


class ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Audit, site=site)
class AuditView(ReadOnly):
    list_display = ["created", "actor", "operating_as", "event", "subject"]
    search_fields = ["actor__username", "event", "subject"]
    ordering = ["-pk"]


@admin.register(SiteTraffic, site=site)
class TrafficView(ReadOnly):
    list_display = ["started", "views"]


@admin.register(Announcement, site=site)
class AnnouncementView(admin.ModelAdmin):
    list_display = ["title", "published", "updated"]
    search_fields = ["title", "text"]
    actions = None

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        audit(request.user, "announcement.save", obj.pk)

    def delete_model(self, request, obj):
        audit(request.user, "announcement.delete", obj.pk)
        super().delete_model(request, obj)
