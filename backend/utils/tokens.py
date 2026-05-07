"""
Token utilities for signed unsubscribe links.
"""

from typing import Optional

from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

from config.settings import settings


def _serializer() -> URLSafeTimedSerializer:
    """Create serializer lazily so runtime settings are used."""
    return URLSafeTimedSerializer(settings.secret_key)


def generate_unsubscribe_token(email: str) -> str:
    """Generate a signed token for one-click unsubscribe URLs."""
    return _serializer().dumps((email or "").strip().lower(), salt="unsubscribe")


def decode_unsubscribe_token(token: str, max_age_days: int = 365) -> Optional[str]:
    """Decode and validate unsubscribe token; returns email or None."""
    try:
        value = _serializer().loads(
            token,
            salt="unsubscribe",
            max_age=max_age_days * 86400,
        )
        if not isinstance(value, str):
            return None
        email = value.strip().lower()
        return email or None
    except (BadSignature, SignatureExpired, ValueError, TypeError):
        # TD1-2: Avoid blind exception handling; token decode should fail closed for expected signature/shape errors.
        return None


def generate_digest_token(user_id: str) -> str:
    """Generate a signed token for one-click digest unsubscribe URLs."""
    return _serializer().dumps(user_id, salt="digest-unsubscribe")


def decode_digest_token(token: str, max_age_days: int = 365) -> Optional[str]:
    """Decode and validate digest unsubscribe token; returns user_id or None."""
    try:
        value = _serializer().loads(
            token,
            salt="digest-unsubscribe",
            max_age=max_age_days * 86400,
        )
        return value if isinstance(value, str) and value else None
    except (BadSignature, SignatureExpired, ValueError, TypeError):
        return None

