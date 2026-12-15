from datetime import timedelta
from math import ceil

from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from rest_framework.exceptions import Throttled

from .models import Attempt


def limit(identity, maximum):
    now = timezone.now()
    key = salted_hmac("hub-attempt", identity, algorithm="sha256").hexdigest()
    with transaction.atomic():
        row, _ = Attempt.objects.select_for_update().get_or_create(key=key, defaults={"window": now})
        if row.window < now - timedelta(minutes=10):
            row.window, row.count = now, 0
        if row.count >= maximum:
            retry = ceil((row.window + timedelta(minutes=10) - now).total_seconds())
            raise Throttled(max(1, retry), "尝试次数过多，请稍后再试")
        row.count += 1
        row.save()
