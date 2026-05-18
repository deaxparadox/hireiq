# backend/tests/unit/test_auth_middleware.py
"""
Tests for JWT authentication middleware
- DEBUG=true: unverified decode accepts valid-structure tokens; invalid/expired/missing claims return None.
- DEBUG=false: no SUPABASE_URL or invalid token returns None (401 at middleware).
- Protected route without valid token returns 401.
- AuthenticatedUser and helper functions behave as expected.

How to run:
  pytest tests/unit/test_auth_middleware.py -v
  pytest tests/unit/test_auth_middleware.py -v -k "debug_mode"  # only DEBUG-mode tests
"""

import time
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock

import jwt
import pytest
from starlette.requests import Request

from fastapi import HTTPException

from middleware.auth import (
    AuthenticatedUser,
    SupabaseJWTValidator,
    AuthenticationMiddleware,
    get_current_user,
    require_auth,
    is_authenticated,
)


# -----------------------------------------------------------------------------
# Helpers: build tokens for DEBUG-mode tests (structure only, no real signature)
# -----------------------------------------------------------------------------

def _make_future_exp():
    return int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())


def _make_payload(sub="user-123", email="test@example.com", exp=None):
    exp = exp or _make_future_exp()
    return {"sub": sub, "email": email, "exp": exp, "role": "authenticated"}


def _encode_debug_token(payload=None):
    """Encode a token that passes structure checks in DEBUG mode (any algorithm)."""
    payload = payload or _make_payload()
    return jwt.encode(payload, "dummy-secret", algorithm="HS256")


# -----------------------------------------------------------------------------
# AuthenticatedUser
# -----------------------------------------------------------------------------

def test_authenticated_user_valid():
    p = _make_payload()
    u = AuthenticatedUser(p)
    assert u.id == "user-123"
    assert u.email == "test@example.com"
    assert u.is_valid() is True


def test_authenticated_user_expired():
    exp = int((datetime.now(timezone.utc) - timedelta(minutes=1)).timestamp())
    u = AuthenticatedUser(_make_payload(exp=exp))
    assert u.is_valid() is False


def test_authenticated_user_missing_sub():
    u = AuthenticatedUser({"email": "a@b.com", "exp": _make_future_exp()})
    assert u.is_valid() is False


def test_authenticated_user_missing_email():
    u = AuthenticatedUser({"sub": "id", "exp": _make_future_exp()})
    assert u.is_valid() is False


# -----------------------------------------------------------------------------
# SupabaseJWTValidator — DEBUG=true (unverified decode)
# -----------------------------------------------------------------------------

@pytest.mark.asyncio
@patch("middleware.auth.settings")
async def test_validate_token_debug_mode_accepts_valid_structure(mock_settings):
    mock_settings.debug = True
    validator = SupabaseJWTValidator()
    token = _encode_debug_token()
    user = await validator.validate_token(token)
    assert user is not None
    assert user.id == "user-123"
    assert user.email == "test@example.com"


@pytest.mark.asyncio
@patch("middleware.auth.settings")
async def test_validate_token_debug_mode_rejects_expired(mock_settings):
    mock_settings.debug = True
    validator = SupabaseJWTValidator()
    exp = int((datetime.now(timezone.utc) - timedelta(minutes=1)).timestamp())
    token = _encode_debug_token(_make_payload(exp=exp))
    user = await validator.validate_token(token)
    assert user is None


@pytest.mark.asyncio
@patch("middleware.auth.settings")
async def test_validate_token_debug_mode_rejects_missing_claims(mock_settings):
    mock_settings.debug = True
    validator = SupabaseJWTValidator()
    payload = {"sub": "id"}  # no email
    token = jwt.encode(payload, "secret", algorithm="HS256")
    user = await validator.validate_token(token)
    assert user is None


@pytest.mark.asyncio
@patch("middleware.auth.settings")
async def test_validate_token_debug_mode_rejects_invalid_jwt(mock_settings):
    mock_settings.debug = True
    validator = SupabaseJWTValidator()
    user = await validator.validate_token("not.a.valid.jwt")
    assert user is None


@pytest.mark.asyncio
@patch("middleware.auth.settings")
async def test_validate_token_debug_mode_rejects_empty_token(mock_settings):
    mock_settings.debug = True
    validator = SupabaseJWTValidator()
    assert await validator.validate_token("") is None
    assert await validator.validate_token("   ") is None


# -----------------------------------------------------------------------------
# SupabaseJWTValidator — DEBUG=false (production path)
# -----------------------------------------------------------------------------

@pytest.mark.asyncio
@patch("middleware.auth.settings")
async def test_validate_token_production_mode_no_supabase_url_returns_none(mock_settings):
    mock_settings.debug = False
    validator = SupabaseJWTValidator()
    validator.supabase_url = ""
    validator.jwt_secret = ""
    token = _encode_debug_token()
    user = await validator.validate_token(token)
    assert user is None


@pytest.mark.asyncio
@patch("middleware.auth.settings")
async def test_validate_token_production_mode_invalid_token_returns_none(mock_settings):
    mock_settings.debug = False
    validator = SupabaseJWTValidator()
    validator.supabase_url = "https://example.supabase.co"
    # Mock JWKS client to avoid real network calls; InvalidTokenError is caught → None
    mock_client = MagicMock()
    mock_client.get_signing_key_from_jwt.side_effect = jwt.InvalidTokenError("test")
    validator._jwks_client = mock_client
    validator._jwks_client_created_at = time.monotonic()
    user = await validator.validate_token("eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJ4In0.fake")
    assert user is None


# -----------------------------------------------------------------------------
# JWKS cache invalidation
# -----------------------------------------------------------------------------

def test_invalidate_jwks_cache_clears_client():
    with patch("middleware.auth.settings") as mock_settings:
        mock_settings.debug = False
        mock_settings.supabase_url = "https://example.supabase.co"
        validator = SupabaseJWTValidator()
        validator._jwks_client = MagicMock()
        validator._jwks_client_created_at = time.monotonic()
        validator._invalidate_jwks_cache()
        assert validator._jwks_client is None
        assert validator._jwks_client_created_at == 0.0


# -----------------------------------------------------------------------------
# Middleware: protected route returns 401 without valid token
# -----------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_protected_route_returns_401_without_token():
    import httpx
    from httpx import ASGITransport
    from main import app

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.get("/user/profile")
        assert r.status_code == 401


@pytest.mark.asyncio
async def test_protected_route_returns_401_with_invalid_token():
    import httpx
    from httpx import ASGITransport
    from main import app

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.get(
            "/user/profile",
            headers={"Authorization": "Bearer invalid-token"},
        )
        assert r.status_code == 401


# -----------------------------------------------------------------------------
# Request helpers
# -----------------------------------------------------------------------------

def test_get_current_user_none_when_no_user():
    req = MagicMock(spec=Request)
    req.state = MagicMock()
    req.state.user = None
    assert get_current_user(req) is None


def test_get_current_user_returns_user():
    req = MagicMock(spec=Request)
    req.state.user = AuthenticatedUser(_make_payload())
    assert get_current_user(req) is not None
    assert get_current_user(req).email == "test@example.com"


def test_is_authenticated_false():
    req = MagicMock(spec=Request)
    req.state.authenticated = False
    assert is_authenticated(req) is False


def test_is_authenticated_true():
    req = MagicMock(spec=Request)
    req.state.authenticated = True
    assert is_authenticated(req) is True


def test_require_auth_raises_when_no_user():
    req = MagicMock(spec=Request)
    req.state.user = None
    with pytest.raises(HTTPException) as exc_info:
        require_auth(req)
    assert exc_info.value.status_code == 401
