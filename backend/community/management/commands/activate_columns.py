"""Enable the existing launch accounts once, without ever printing a password."""
import json
import re
import sys

from django.contrib.auth.password_validation import validate_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from community.column_keys import provision
from community.common import OFFICIAL_GROUP, User
from community.content import snapshot
from community.crypto import sign, trusted_keys, verified
from community.models import Article, ArticleRevision, Audit
from .seed_launch import APPLIED, REMOVED, ROOT


class Command(BaseCommand):
    help = "Initialize disabled launch passwords from protected stdin and migrate platform signatures."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")

    @transaction.atomic
    def handle(self, **options):
        names = {row["username"] for row in json.loads(
            (ROOT / "manifest.json").read_text(encoding="utf8"))["columns"]}
        marker = Audit.objects.filter(event__in=[APPLIED, REMOVED]).order_by("-pk").first()
        if not marker or marker.event != APPLIED:
            raise CommandError("Install the launch issue first")
        users = list(User.objects.select_for_update().filter(
            groups__name=OFFICIAL_GROUP, groups__pk=int(marker.subject.split(":")[0]),
            username__in=names, is_staff=False, is_superuser=False, is_active=True).order_by("pk"))
        if len(users) != 6:
            raise CommandError("Expected the six active, non-staff launch accounts")
        pending = [u for u in users if not u.has_usable_password()]
        if not options["apply"]:
            self.stdout.write(f"PREVIEW: {len(pending)} passwords to initialize")
            return
        if pending:
            if sys.stdin.isatty():
                raise CommandError("Use the credential helper and protected stdin")
            try:
                values = json.loads(sys.stdin.read(4096))
                if (not isinstance(values, dict) or set(values) != names or
                        any(not isinstance(v, str) or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", v)
                            for v in values.values()) or len(set(values.values())) != 6):
                    raise ValueError
            except (ValueError, TypeError):
                raise CommandError("Expected six distinct generated secrets on stdin") from None
            for user in pending:
                if user.last_login or user.profile.totp:
                    raise CommandError("Refusing to reactivate an existing credential")
                validate_password(values[user.username], user)
                user.set_password(values[user.username])
                user.save(update_fields=["password"])
                Audit.objects.create(event="column.initialize", operating_as=user.username, subject=str(user.pk))
        count = 0
        for user in users:
            provision(user)
            for post in Article.objects.select_for_update().filter(author=user, public_key__in=trusted_keys()):
                if not verified(post, post.body) or post.ciphertext:
                    raise CommandError(f"Cannot verify article {post.pk}")
                ArticleRevision.objects.create(article=post, number=post.version,
                                               snapshot=snapshot(post), saved=post.updated)
                post.version += 1
                post.updated = timezone.now()
                sign(post, post.body)
                if not verified(post, post.body):
                    raise CommandError("New receipt did not verify")
                post.save(update_fields=["version", "signature", "public_key", "updated"])
                Audit.objects.create(event="column.resign", operating_as=user.username,
                                     subject=f"{post.pk} v{post.version}")
                count += 1
        self.stdout.write(f"Initialized {len(pending)} passwords, versioned {count} articles")
