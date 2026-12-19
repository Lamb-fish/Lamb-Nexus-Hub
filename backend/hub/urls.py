from django.urls import path, re_path
from django.contrib import admin
from django.views.static import serve
from community import console, maintenance, notices, signatures, vault, security, identity
from pathlib import Path
from django.http import FileResponse
from django.views.decorators.http import require_safe
from django.views.generic import RedirectView
from rest_framework.decorators import api_view
from community import accounts, content, directory, profiles, roles, two_factor, media

@require_safe
def schema(request):
    path = Path(__file__).with_name("openapi.json")
    return FileResponse(path.open("rb"), content_type="application/json")


urlpatterns = [
    path("maintenance/static/admin/<path:path>", serve,
         {"document_root": Path(admin.__file__).parent / "static" / "admin"}),
    path("maintenance/", maintenance.site.urls),
    path("api/openapi.json", schema),
    path("api/docs/", RedirectView.as_view(url="/docs/")),
    path("api/signing-keys/", signatures.keys),
    path("api/articles/<int:pk>/signature/<int:number>/", signatures.receipt),
    path("api/security/", security.center),
    path("api/identity/", identity.identity),
    path("api/admin/members/<int:pk>/official/", identity.official),
    path("api/private/", api_view(["GET", "POST"])(vault.vault)),
    path("api/private/<int:pk>/", api_view(["GET", "PUT", "DELETE"])(vault.vault)),
    path("api/private/<int:pk>/versions/<int:number>/", api_view(["GET"])(vault.vault)),
    path("api/session/", accounts.session),
    re_path(r"^api/auth/(?P<action>register|login|logout)/$", accounts.auth),
    path("api/account/", profiles.settings_view),
    path("api/account/avatar/", profiles.avatar),
    path("api/avatars/<int:pk>/<str:digest>/", profiles.avatar_image, name="profile-avatar"),
    path("api/admin/members/", roles.members),
    path("api/admin/members/<int:pk>/role/", roles.change_role),
    path("api/account/totp/", two_factor.configure),
    path("api/backgrounds/<int:pk>/<str:digest>/", profiles.background, name="blog-background"),
    path("api/blogs/", profiles.plaza),
    path("api/blogs/<str:name>/", profiles.blog),
    path("api/article-images/", media.upload),
    path("api/article-images/<uuid:image_id>/", media.image, name="article-image"),
    path("api/articles/<int:pk>/withdraw/", content.withdraw),
    path("api/articles/<int:pk>/versions/", content.versions),
    path("api/articles/<int:pk>/versions/<int:number>/", content.revision),
    path("api/articles/", content.feed),
    path("api/articles/<int:pk>/", content.detail),
    re_path(r"^api/articles/(?P<pk>[0-9]+)/(?P<kind>like|bookmark)/$", content.reaction),
    path("api/articles/<int:pk>/comments/", api_view(["GET", "POST"])(content.comments)),
    path("api/articles/<int:pk>/comments/<int:cid>/", api_view(["DELETE"])(content.comments)),
    path("api/sites/", api_view(["GET", "POST"])(directory.directory)),
    path("api/sites/<int:pk>/", api_view(["PUT", "DELETE", "PATCH"])(directory.directory)),
    path("api/sites/submit/", directory.submit),
    path("api/sites/<int:pk>/cover/<str:digest>/", directory.cover, name="site-cover"),
    path("api/visits/", directory.visit),
    path("api/overview/", directory.overview),
    path("api/announcements/", notices.published),
    path("api/reports/", notices.report),
    path("api/vocabulary/", console.vocabulary),
    path("api/admin/", console.dashboard),
    path("api/admin/logs/", console.logs),
    path("api/admin/members/<int:pk>/active/", roles.active),
    path("api/admin/articles/", api_view(["GET"])(console.articles)),
    path("api/admin/articles/<int:pk>/", api_view(["GET", "PUT", "DELETE"])(console.articles)),
    path("api/admin/comments/", api_view(["GET"])(console.comments)),
    path("api/admin/comments/<int:pk>/", api_view(["DELETE"])(console.comments)),
    path("api/admin/terms/", api_view(["GET", "POST"])(console.terms)),
    path("api/admin/terms/<int:pk>/", api_view(["PUT", "DELETE"])(console.terms)),
    path("api/admin/reports/", api_view(["GET"])(notices.reports)),
    path("api/admin/reports/<int:pk>/", api_view(["PATCH"])(notices.reports)),
    path("api/admin/announcements/", api_view(["GET", "POST"])(notices.announcements)),
    path("api/admin/announcements/<int:pk>/", api_view(["PUT", "DELETE"])(notices.announcements)),
]
