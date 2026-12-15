from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Exists, OuterRef
from community.crypto import check, legacy_payload, sign
from community.content import content
from community.models import Article, SignedVersion


class Command(BaseCommand):
    help = "Verify legacy records before issuing their first version-bound platform receipt."

    @transaction.atomic
    def handle(self, **options):
        registered = SignedVersion.objects.filter(article_id=OuterRef("pk"), version=OuterRef("version"))
        pending = (
            Article.objects.select_for_update()
            .filter(visibility__in=["public", "draft"])
            .filter(~Exists(registered))
        )
        for article in pending.order_by("pk"):
            body = content(article)
            if not check(article.public_key, article.signature, legacy_payload(article, body)):
                raise CommandError(f"Legacy signature rejected for article {article.pk}")
            sign(article, body)
            article.save(update_fields=["signature", "public_key"])
