# backend/utils/pii.py
"""
PII masking for logs. Never log raw emails or full identifiers.
"""


def mask_email(email: str) -> str:
    """
    Mask an email for safe logging (e.g. j***@example.com).
    Returns a fixed string if email is empty or invalid.
    """
    if not email or not isinstance(email, str):
        return "***@***"
    s = email.strip()
    if not s or "@" not in s:
        return "***@***"
    local, _, domain = s.partition("@")
    if not local:
        return "***@" + (domain[:3] + "***" if len(domain) >= 3 else "***")
    return local[0] + "***@" + (domain[:3] + "***" if len(domain) >= 3 else "***")
