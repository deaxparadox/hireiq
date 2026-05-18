from utils import db_auth


def _force_reset_globals():
    """Directly reset all cached Supabase client globals (bypass monkeypatch)."""
    db_auth._shared_supabase_client = None
    db_auth._shared_supabase_init_error = None
    db_auth._shared_supabase_service_client = None
    db_auth._shared_supabase_service_init_error = None


class _FakePostgrest:
    def __init__(self):
        self.authed_token = None

    def auth(self, token):
        self.authed_token = token
        return self


class _FakeClient:
    def __init__(self, key):
        self.key = key
        self.postgrest = _FakePostgrest()


def test_shared_supabase_uses_anon_key_when_service_key_exists(monkeypatch):
    created_clients = []

    def _fake_create_client(url, key, options=None):
        created_clients.append((url, key, options))
        return object()

    _force_reset_globals()
    monkeypatch.setattr(db_auth, "create_client", _fake_create_client)
    monkeypatch.setattr(db_auth.settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(db_auth.settings, "supabase_key", "anon-key")
    monkeypatch.setattr(db_auth.settings, "supabase_service_key", "service-key")

    try:
        client, err = db_auth.get_shared_supabase()
        assert client is not None
        assert err is None
        assert created_clients[0][1] == "anon-key"
    finally:
        _force_reset_globals()


def test_shared_supabase_service_role_uses_service_key(monkeypatch):
    created_clients = []

    def _fake_create_client(url, key, options=None):
        created_clients.append((url, key, options))
        return object()

    _force_reset_globals()
    monkeypatch.setattr(db_auth, "create_client", _fake_create_client)
    monkeypatch.setattr(db_auth.settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(db_auth.settings, "supabase_service_key", "service-key")

    try:
        client, err = db_auth.get_shared_supabase_service_role()
        assert client is not None
        assert err is None
        assert created_clients[0][1] == "service-key"
    finally:
        _force_reset_globals()


def test_request_scoped_supabase_uses_anon_key_with_user_jwt(monkeypatch):
    created_clients = []

    def _fake_create_client(url, key, options=None):
        client = _FakeClient(key)
        created_clients.append(client)
        return client

    monkeypatch.setattr(db_auth, "create_client", _fake_create_client)
    monkeypatch.setattr(db_auth.settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(db_auth.settings, "supabase_key", "anon-key")
    monkeypatch.setattr(db_auth, "_request_scoped_supabase_client", db_auth.ContextVar(
        "request_scoped_supabase_client_test",
        default=(None, None),
    ))

    client, err = db_auth.get_request_scoped_supabase("jwt-token")

    assert err is None
    assert client is not None
    assert created_clients[0].key == "anon-key"
    assert created_clients[0].postgrest.authed_token == "jwt-token"


def test_db_auth_manager_uses_service_role_outside_request_context(monkeypatch):
    created_clients = []

    def _fake_create_client(url, key, options=None):
        client = _FakeClient(key)
        created_clients.append(client)
        return client

    _force_reset_globals()
    monkeypatch.setattr(db_auth, "create_client", _fake_create_client)
    monkeypatch.setattr(db_auth.settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(db_auth.settings, "supabase_key", "anon-key")
    monkeypatch.setattr(db_auth.settings, "supabase_service_key", "service-key")
    monkeypatch.setattr(db_auth, "get_request_access_token", lambda: None)
    monkeypatch.setattr(db_auth, "is_request_context_active", lambda: False)

    try:
        manager = db_auth.DatabaseAuthManager()
        assert manager.supabase is not None
        assert manager.supabase.key == "service-key"
    finally:
        _force_reset_globals()
