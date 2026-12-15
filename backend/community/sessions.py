from django.contrib.sessions.backends.db import SessionStore as DatabaseStore
from django.utils import timezone
from django.utils.crypto import salted_hmac
from asgiref.sync import sync_to_async


def lookup(token):
    return salted_hmac("lnh-session-index", token or "", algorithm="sha256").hexdigest()[:40]


class SessionStore(DatabaseStore):
    """Keep the browser bearer token outside a database snapshot."""

    def _get_session_from_db(self):
        row = self.model.objects.filter(
            pk=lookup(self.session_key), expire_date__gt=timezone.now()
        ).first()
        if row is None:
            self._session_key = None
        return row

    def create_model_instance(self, data):
        row = super().create_model_instance(data)
        row.pk = lookup(row.pk)
        return row

    def exists(self, session_key):
        return super().exists(lookup(session_key))

    def delete(self, session_key=None):
        return super().delete(lookup(session_key or self.session_key))

    _aget_session_from_db = sync_to_async(_get_session_from_db)
    acreate_model_instance = sync_to_async(create_model_instance)
    aexists = sync_to_async(exists)
    adelete = sync_to_async(delete)
