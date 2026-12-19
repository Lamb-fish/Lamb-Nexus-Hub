"""Read-only consistency checks for migrated or restored data."""

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from community.content import content
from community.column_keys import genuine, load_key
from community.models import ColumnKey
from community.crypto import canonical, check, verified, unseal, document
from community.models import Article, PrivateArticle, Profile, SignedVersion
from community.vault import decrypt


class Command(BaseCommand):
    help = "Validate current signatures, registered receipts, vault records and TOTP key compatibility."

    @transaction.atomic
    def handle(self, **options):
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        for key in ColumnKey.objects.all():
            if not genuine(key):
                raise CommandError("Invalid column certificate")
            if key.active:
                load_key(key)
        articles = signatures = versions = factors = 0
        for post in Article.objects.iterator():
            if post.visibility not in ("public", "draft"):
                raise CommandError("Complete legacy private migration first")
            body = content(post)
            if (
                not verified(post, body)
                or not SignedVersion.objects.filter(
                    article=post,
                    version=post.version,
                    signature=post.signature,
                    public_key=post.public_key,
                    document=document(post, body),
                ).exists()
            ):
                raise CommandError(f"Invalid current article signature: {post.pk}")
            articles += 1
        for record in SignedVersion.objects.select_related("article").iterator():
            doc = record.document
            if (
                not check(record.public_key, record.signature, canonical(doc))
                or doc["article"] != record.article_id
                or doc["version"] != record.version
                or doc["author"] != record.article.author_id
            ):
                raise CommandError(f"Invalid signed receipt: {record.pk}")
            signatures += 1
        for article in PrivateArticle.objects.iterator():
            count = 0
            for row in article.versions.order_by("number").iterator():
                count += 1
                if row.number != count:
                    raise CommandError("Non-contiguous vault history")
                decrypt(article, row)
                versions += 1
            if count != article.version:
                raise CommandError("Incomplete vault history")
        for profile in Profile.objects.only("user_id", "totp", "pending_totp").iterator():
            for value in [profile.totp, profile.pending_totp]:
                if value:
                    unseal(value, f"totp:{profile.user_id}")
                    factors += 1
        self.stdout.write(
            f"Verified articles={articles} receipts={signatures} private_versions={versions} totp_fields={factors}"
        )
