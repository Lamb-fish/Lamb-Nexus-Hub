from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from community.common import audit
from community.crypto import unseal
from community.models import Article, PrivateArticle
from community.vault import encrypt_version


class Command(BaseCommand):
    help = "Move legacy private text articles and their history to the encrypted vault."

    @transaction.atomic
    def handle(self, **options):
        for legacy in Article.objects.select_for_update().filter(visibility="private").order_by("pk"):
            if legacy.images.exists() or legacy.cover_id:
                raise CommandError(f"Legacy private attachments need owner review: {legacy.pk}")
            article = PrivateArticle.objects.create(owner_id=legacy.author_id, version=legacy.version)
            revisions = list(legacy.revisions.order_by("number"))
            if [r.number for r in revisions] != list(range(1, legacy.version)):
                raise CommandError(f"Incomplete legacy private history: {legacy.pk}")
            for r in revisions:
                if r.snapshot.get("cover"):
                    raise CommandError(f"Legacy snapshot has a cover: {legacy.pk}")
                encrypt_version(article, r.number, {"title":r.snapshot["title"], "body":r.snapshot["body"],
                                                    "summary":r.snapshot.get("summary", "")})
            body = unseal(legacy.ciphertext, f"article:{legacy.pk}:{legacy.author_id}") if legacy.ciphertext else legacy.body
            encrypt_version(article, article.version, {"title":legacy.title, "summary":"", "body":body})
            audit(None, "private.migrate", f"{legacy.pk}/{article.pk}")
            legacy.delete()
