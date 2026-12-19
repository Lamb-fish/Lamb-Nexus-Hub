from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from community.column_keys import provision
from community.common import COLUMN_GROUPS, User
from community.models import Audit


class Command(BaseCommand):
    help = "Rotate one official signing key. Historical certificates remain trusted."

    def add_arguments(self, parser):
        parser.add_argument("username")

    @transaction.atomic
    def handle(self, username, **options):
        user = User.objects.select_for_update().filter(
            username=username, groups__name__in=COLUMN_GROUPS, is_staff=False, is_superuser=False
        ).first()
        if not user:
            raise CommandError("Not a column")
        record = provision(user, rotate=True)
        Audit.objects.create(event="column.rotate", operating_as=username, subject=str(record.pk))
        self.stdout.write(f"New public key for {username}: {record.public_key}")
