"""
Token utilities for signed unsubscribe links.
"""

from typing import Optional

from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

from config.settings import settings


# NIST SP 800-107 considers >=128-bit (16-byte) keys safe for HMAC-SHA256;
# we hold at 24 bytes (192 bits) to catch hand-typed or trivially weak
# secrets (e.g. "password", short passphrases) while leaving headroom for
# keys generated as `secrets.token_urlsafe(20)` (which yields 30 bytes).
# RFC 7518 §3.2 recommends 32 bytes — anything ≥24 is fine for our threat
# model (token forgery requires brute-forcing the HMAC key offline).
# The startup validator in settings.py enforces this same minimum;
# duplicating the check here is defense in depth in case
# SKIP_CONFIG_VALIDATION=1 leaks to a real environment.
_MIN_SECRET_KEY_BYTES = 24


def _serializer() -> URLSafeTimedSerializer:
    """Create serializer lazily so runtime settings are used.

    Raises RuntimeError if SECRET_KEY is empty or too short. Never silently
    falls back to a default — predictable signing is worse than a 5xx that
    surfaces the misconfiguration immediately.
    """
    key = settings.secret_key or ""
    if len(key.encode("utf-8")) < _MIN_SECRET_KEY_BYTES:
        raise RuntimeError(
            f"SECRET_KEY is missing or shorter than {_MIN_SECRET_KEY_BYTES} bytes. "
            "Set a strong random value (e.g. `openssl rand -base64 32`) in the "
            "environment before issuing or decoding signed tokens."
        )
    return URLSafeTimedSerializer(key)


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

