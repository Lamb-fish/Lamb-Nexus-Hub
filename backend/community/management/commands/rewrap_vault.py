from cryptography.hazmat.primitives.keywrap import aes_key_wrap, aes_key_unwrap
from django.core.management.base import BaseCommand
from django.db import transaction
from community.crypto import key
from community.models import PrivateVersion
from community.vault import key_id, wrapping_key, decrypt


class Command(BaseCommand):
    help = "Authenticate each version and rewrap its DEK with the active KEK."

    @transaction.atomic
    def handle(self, **options):
        active = key("HUB_VAULT_KEK")
        for row in (
            PrivateVersion.objects.select_for_update()
            .select_related("article")
            .order_by("pk")
            .iterator()
        ):
            decrypt(row.article, row)
            if row.key_id != key_id(active):
                dek = aes_key_unwrap(wrapping_key(row.key_id), bytes(row.wrapped_key))
                row.wrapped_key = aes_key_wrap(active, dek)
                row.key_id = key_id(active)
                row.save(update_fields=["wrapped_key", "key_id"])
