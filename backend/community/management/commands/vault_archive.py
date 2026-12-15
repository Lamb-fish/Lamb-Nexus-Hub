import os
from pathlib import Path
from django.core import serializers, signing
from django.core.management.base import BaseCommand, CommandError
from django.core.management.color import no_style
from django.db import connection, transaction
from community.common import User
from community.models import PrivateArticle, PrivateVersion
from community.vault import decrypt


class Command(BaseCommand):
    help = "Export an authenticated ciphertext archive or restore into empty vault tables with matching users."

    def add_arguments(self, parser):
        parser.add_argument("action", choices=["backup", "restore"])
        parser.add_argument("file", type=Path)

    @transaction.atomic
    def handle(self, action, file, **options):
        # Exclude concurrent writes while taking or installing an archive.
        with connection.cursor() as cursor:
            cursor.execute(
                "LOCK TABLE community_privatearticle, community_privateversion IN SHARE ROW EXCLUSIVE MODE"
            )
        if action == "backup":
            articles = PrivateArticle.objects.select_related("owner").order_by("pk")
            users = {str(a.owner_id): a.owner.username for a in articles}
            objects = serializers.serialize("json", [*articles, *PrivateVersion.objects.order_by("pk")])
            data = signing.dumps({"users": users, "objects": objects}, salt="vault-archive-v1")
            with os.fdopen(
                os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="ascii"
            ) as output:
                output.write(data)
            return
        if PrivateArticle.objects.exists():
            raise CommandError("Restore requires empty private article tables")
        data = signing.loads(file.read_text(encoding="ascii"), salt="vault-archive-v1")
        for pk, name in data["users"].items():
            if not User.objects.filter(pk=pk, username=name).exists():
                raise CommandError("Restore the matching owner accounts first")
        for item in serializers.deserialize("json", data["objects"]):
            if type(item.object) not in (PrivateArticle, PrivateVersion):
                raise CommandError("Unexpected archive table")
            item.save()
        for article in PrivateArticle.objects.all():
            numbers = []
            for row in article.versions.order_by("number"):
                decrypt(article, row)
                numbers.append(row.number)
            if numbers != list(range(1, article.version + 1)):
                raise CommandError("Incomplete version history")
        with connection.cursor() as cursor:
            for sql in connection.ops.sequence_reset_sql(no_style(), [PrivateArticle, PrivateVersion]):
                cursor.execute(sql)
