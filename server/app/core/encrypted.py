import json
from datetime import date

from sqlalchemy.types import Text, TypeDecorator

from app.core.security import decrypt_sensitive, encrypt_sensitive


class EncryptedJSON(TypeDecorator):
    """JSON serialized then authenticated/encrypted with AES-GCM at rest."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return encrypt_sensitive(json.dumps(value, separators=(",", ":"), ensure_ascii=False))

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        # Legacy rows from before encryption remain readable during migration rollout.
        if not value.startswith("v1:"):
            return json.loads(value)
        return json.loads(decrypt_sensitive(value))


class EncryptedString(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return encrypt_sensitive(value) if value is not None else None

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return decrypt_sensitive(value) if value.startswith("v1:") else value


class EncryptedDate(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return encrypt_sensitive(value.isoformat()) if value is not None else None

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        plain = decrypt_sensitive(value) if value.startswith("v1:") else value
        return date.fromisoformat(plain)
