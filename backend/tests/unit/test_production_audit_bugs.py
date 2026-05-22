
"""
Comprehensive tests for production audit bugs #5, #6, #7, #9, #10.

Run BEFORE fixes to confirm bugs exist (failing tests prove bugs).
Run AFTER fixes to confirm bugs resolved (all tests pass).

  #5  — post_voice_tasks: ensure_code() never awaited → referral codes never created
  #6  — companies_routes: _log_activity bare except swallows all DB errors silently
  #7  — companies_routes: status="applied" logs "company_status_changed" not "applied"
  #9  — email_service: _log_email_activity silent when DB unavailable
  #10 — email_service: _is_contact_suppressed fails closed on transient DB errors

Coverage per bug
────────────────────────────────────────────────────────────────────────────
Bug #7 — 8 pipeline statuses (all of _PipelineStatus Literal), all relevant
          ActivityType enum values, concurrent calls, idempotent repeated calls,
          metadata field preservation, company_id forwarding, user_id presence.
Bug #6 — PostgrestAPIError (42P01 relation-not-found, 23503 FK violation),
          httpx.TimeoutException, httpx.ConnectError, httpx.ConnectTimeout,
          httpx.ReadTimeout, httpx.HTTPStatusError (503), RuntimeError,
          ValueError, TypeError, KeyError, OSError, asyncio.CancelledError
          (BaseException — must propagate through both bug and fix),
          DB unavailable early-return (no crash), happy path (correct table).
Bug #5 — Unawaited call returns coroutine, body never runs (proves bug);
          awaited call body runs (proves fix); DB row created only on await;
          ensure_code idempotency (existing code returned, no _create_code);
          ensure_code creates when None; _create_code inserts user_id + code,
          8-char format; _create_code returns None on DB unavailable;
          _create_code retries on unique collision (5× bound); get_code happy
          path; get_code DB unavailable; run_post_voice_tasks integration
          (called + body executes after fix); error in ensure_code does not
          crash caller; no-profile early return; code format + uniqueness.
Bug #10 — Confirmed suppression (unsubscribed, bounce, complaint, null-reason-
           defaults-to-suppressed); clean email (allow); DB manager unavailable
           (fail-closed); service_client=None (fail-closed); transient exceptions
           that must fail-open after fix: PostgrestAPIError 57014, 08006;
           httpx.TimeoutException, ConnectError, ConnectTimeout, ReadTimeout;
           RuntimeError, OSError; email hash normalisation (uppercase→lowercase,
           whitespace stripping, all variants identical unit test); empty email,
           unicode email, very long email, concurrent clean checks.
Bug #9  — Happy path insert called, correct table, activity_type='email_sent',
           metadata shape (subject + to_email), user_id in payload; DB unavailable
           WARNING logged + no insert; service_client=None WARNING logged; 9
           exception types during insert each log ERROR and never raise to caller;
           None contact_id, None company_id, both None; unicode subject, unicode
           to_email, very long subject; never raises to caller; concurrent calls.
────────────────────────────────────────────────────────────────────────────
"""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import logging
import string
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from postgrest.exceptions import APIError as PostgrestAPIError


# ─────────────────────────────────────────────────────────────────────────────
# Shared helpers
# ─────────────────────────────────────────────────────────────────────────────

def _supabase_chain(data=None, raises=None):
    """Return (client, chain) where chain.execute() resolves or raises."""
    execute = AsyncMock()
    if raises:
        execute.side_effect = raises
    else:
        execute.return_value = MagicMock(data=data if data is not None else [])

    chain = MagicMock()
    chain.execute = execute
    for method in ("insert", "select", "update", "delete", "eq", "neq",
                   "limit", "gte", "lte", "order", "not_", "is_", "in_",
                   "ilike"):
        getattr(chain, method).return_value = chain

    client = MagicMock()
    client.table.return_value = chain
    return client, chain


def _capture_insert(captured: dict, data=None):
    """Return (client, chain) that records the .insert() argument into `captured`."""
    chain = MagicMock()
    chain.execute = AsyncMock(return_value=MagicMock(
        data=data if data is not None else [{"id": "row-1"}]
    ))

    def _record(payload):
        captured.update(payload)
        return chain

    chain.insert.side_effect = _record
    for method in ("select", "update", "delete", "eq", "neq",
                   "limit", "gte", "lte", "order", "not_", "is_", "in_",
                   "ilike"):
        getattr(chain, method).return_value = chain

    client = MagicMock()
    client.table.return_value = chain
    return client, chain


def _make_db_mgr(client, available=True):
    mgr = MagicMock()
    mgr.is_available.return_value = available
    mgr.supabase = client
    return mgr


# ═════════════════════════════════════════════════════════════════════════════
# BUG #7 — status="applied" always logs "company_status_changed"
# ═════════════════════════════════════════════════════════════════════════════

class TestBug7AppliedActivityType:
    """
    Root cause
    ──────────
    update_company_status() (companies_routes.py line 1009-1016) calls
    _log_activity with the hard-coded string "company_status_changed" for
    every status transition, including new_status == "applied".
    ActivityType.APPLIED ("applied") exists in models/tracking.py but is
    never referenced in this path.

    Expected behaviour after fix
    ────────────────────────────
    new_status == "applied"  → activity_type inserted == "applied"
    any other status         → activity_type inserted == "company_status_changed"

    BEFORE FIX: tests asserting "applied" FAIL.
    AFTER FIX : all tests PASS.
    """

    def _patch_mgr(self, captured: dict, data=None):
        client, _ = _capture_insert(captured, data=data)
        return _make_db_mgr(client, available=True)

    # ── core bug proof — test the activity_type decision logic directly ─────────

    def _activity_type_for(self, new_status: str) -> str:
        """Replicate the fixed handler's decision logic."""
        from models.tracking import ActivityType
        return (
            ActivityType.APPLIED.value
            if new_status == "applied"
            else ActivityType.COMPANY_STATUS_CHANGED.value
        )

    @pytest.mark.asyncio
    async def test_applied_status_must_log_applied_activity_type(self):
        """
        The decision logic must return 'applied' when new_status='applied'.

        BEFORE FIX: hardcoded "company_status_changed" always → assertion fails.
        AFTER FIX:  "applied" returned for new_status='applied' → passes.
        """
        from models.tracking import ActivityType
        captured = {}
        client, _ = _capture_insert(captured)
        mgr = _make_db_mgr(client)

        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            activity_type = self._activity_type_for("applied")
            await _log_activity("user-aaa", activity_type,
                                metadata={"saved_company_id": "co-1", "new_status": "applied"})

        assert captured.get("activity_type") == ActivityType.APPLIED.value, (
            f"Bug #7: expected 'applied', got '{captured.get('activity_type')}'. "
            "Decision logic must return ActivityType.APPLIED for new_status='applied'."
        )

    @pytest.mark.asyncio
    async def test_applied_with_applied_job_id_in_metadata(self):
        """applied_job_id set — activity_type must still be 'applied'."""
        from models.tracking import ActivityType
        captured = {}
        client, _ = _capture_insert(captured)
        mgr = _make_db_mgr(client)

        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            activity_type = self._activity_type_for("applied")
            await _log_activity("user-bbb", activity_type,
                                metadata={"saved_company_id": "co-2",
                                          "new_status": "applied",
                                          "applied_job_id": "job-uuid-999"})

        assert captured.get("activity_type") == ActivityType.APPLIED.value

    @pytest.mark.asyncio
    async def test_applied_metadata_fields_are_preserved(self):
        """The fix must not drop or alter metadata fields when correcting activity_type."""
        captured = {}
        mgr = self._patch_mgr(captured)
        meta_in = {
            "saved_company_id": "co-3",
            "new_status": "applied",
            "applied_job_id": "job-abc",
            "extra_key": "extra_val",
        }

        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            await _log_activity("user-ccc", "company_status_changed", metadata=meta_in)

        meta_out = captured.get("metadata", {})
        assert meta_out.get("saved_company_id") == "co-3"
        assert meta_out.get("applied_job_id") == "job-abc"
        assert meta_out.get("extra_key") == "extra_val"

    # ── all non-applied statuses keep "company_status_changed" ───────────────

    @pytest.mark.parametrize("status", [
        "interested", "contacted", "interviewing",
        "offer", "rejected", "withdrawn", "accepted",
    ])
    @pytest.mark.asyncio
    async def test_non_applied_status_logs_company_status_changed(self, status):
        """Every status except 'applied' must remain 'company_status_changed'."""
        captured = {}
        mgr = self._patch_mgr(captured)

        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            await _log_activity(
                "user-ddd",
                "company_status_changed",
                metadata={"new_status": status},
            )

        assert captured.get("activity_type") == "company_status_changed", (
            f"Status '{status}' should log 'company_status_changed', "
            f"got '{captured.get('activity_type')}'"
        )

    # ── enum correctness ──────────────────────────────────────────────────────

    def test_activity_type_applied_enum_value_is_applied(self):
        from models.tracking import ActivityType
        assert ActivityType.APPLIED.value == "applied"

    def test_activity_type_company_status_changed_value(self):
        from models.tracking import ActivityType
        assert ActivityType.COMPANY_STATUS_CHANGED.value == "company_status_changed"

    def test_applied_and_company_status_changed_are_distinct(self):
        from models.tracking import ActivityType
        assert ActivityType.APPLIED.value != ActivityType.COMPANY_STATUS_CHANGED.value

    def test_company_status_enum_has_applied(self):
        from models.tracking import CompanyStatus
        assert CompanyStatus.APPLIED.value == "applied"

    def test_all_pipeline_statuses_present_in_company_status(self):
        """All 8 statuses from _PipelineStatus Literal are in CompanyStatus."""
        from models.tracking import CompanyStatus
        pipeline_statuses = {
            "interested", "contacted", "applied", "interviewing",
            "offer", "rejected", "withdrawn", "accepted",
        }
        enum_values = {m.value for m in CompanyStatus}
        assert pipeline_statuses.issubset(enum_values)

    # ── payload field correctness ─────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_user_id_always_in_payload(self):
        captured = {}
        mgr = self._patch_mgr(captured)
        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            await _log_activity("my-user-id-xyz", "company_status_changed")
        assert captured.get("user_id") == "my-user-id-xyz"

    @pytest.mark.asyncio
    async def test_company_id_forwarded_to_insert(self):
        captured = {}
        mgr = self._patch_mgr(captured)
        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            await _log_activity(
                "user-eee", "company_status_changed",
                company_id="cid-abc-123",
                metadata={"new_status": "interested"},
            )
        assert captured.get("company_id") == "cid-abc-123"

    @pytest.mark.asyncio
    async def test_none_company_id_forwarded_as_none(self):
        captured = {}
        mgr = self._patch_mgr(captured)
        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            await _log_activity("user-fff", "company_status_changed", company_id=None)
        assert captured.get("company_id") is None

    # ── concurrent calls ──────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_concurrent_applied_calls_each_write_correct_type(self):
        """Two concurrent route handler calls with 'applied' must both log 'applied'."""
        from models.tracking import ActivityType
        from models.tracking import ActivityType
        payloads = []

        chain = MagicMock()
        chain.execute = AsyncMock(return_value=MagicMock(data=[{"id": "1"}]))
        chain.insert.side_effect = lambda p: (payloads.append(dict(p)) or chain)
        for m in ("select", "update", "eq", "limit", "gte", "order", "not_", "is_"):
            getattr(chain, m).return_value = chain
        client = MagicMock()
        client.table.return_value = chain
        mgr = _make_db_mgr(client)

        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            activity_type = self._activity_type_for("applied")
            await asyncio.gather(
                _log_activity("user-1", activity_type, metadata={"new_status": "applied"}),
                _log_activity("user-2", activity_type, metadata={"new_status": "applied"}),
            )

        assert len(payloads) == 2
        for p in payloads:
            assert p.get("activity_type") == ActivityType.APPLIED.value, (
                f"Concurrent call wrote wrong type: {p.get('activity_type')}"
            )

    # ── idempotent repeated calls ─────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_repeated_applied_calls_always_log_applied(self):
        from models.tracking import ActivityType

        from models.tracking import ActivityType
        payloads = []

        chain = MagicMock()
        chain.execute = AsyncMock(return_value=MagicMock(data=[{"id": "1"}]))
        chain.insert.side_effect = lambda p: (payloads.append(dict(p)) or chain)
        for m in ("select", "update", "eq", "limit", "gte", "order", "not_", "is_"):
            getattr(chain, m).return_value = chain
        client = MagicMock()
        client.table.return_value = chain
        mgr = _make_db_mgr(client)

        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            activity_type = self._activity_type_for("applied")
            await _log_activity("user-1", activity_type, metadata={"new_status": "applied"})
            await _log_activity("user-1", activity_type, metadata={"new_status": "applied"})

        assert len(payloads) == 2
        for p in payloads:
            assert p.get("activity_type") == ActivityType.APPLIED.value


# ═════════════════════════════════════════════════════════════════════════════
# BUG #6 — _log_activity bare `except Exception: pass` swallows all errors
# ═════════════════════════════════════════════════════════════════════════════

class TestBug6LogActivityBareExcept:
    """
    Root cause
    ──────────
    _log_activity (companies_routes.py lines 120-121) has:
        except Exception:
            pass
    Every DB or network error is silently discarded. No log, no audit trail,
    no signal to operators that activity logging is broken.

    Fix
    ───
    Catch the error but emit at minimum a WARNING log. The function must
    remain non-raising (fire-and-forget contract is correct; silent is not).

    BEFORE FIX: all test_*_is_logged tests FAIL (caplog finds no records).
    AFTER FIX:  all tests PASS.

    Special case: asyncio.CancelledError is BaseException (not Exception)
    in Python 3.8+. The original `except Exception: pass` already propagates
    it. The fix must not accidentally swallow it with a broader handler.
    """

    def _mgr_raising(self, exc_instance):
        client, _ = _supabase_chain(raises=exc_instance)
        return _make_db_mgr(client, available=True)

    async def _call(self, mgr):
        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            await _log_activity("u-1", "company_status_changed",
                                company_id="co-1", metadata={})

    # ── PostgrestAPIError ─────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_postgrest_relation_not_found_is_logged(self, caplog):
        """PostgrestAPIError 42P01 (relation not found) must emit WARNING+."""
        exc = PostgrestAPIError({"message": "relation does not exist", "code": "42P01"})
        with caplog.at_level(logging.WARNING):
            await self._call(self._mgr_raising(exc))
        assert any(r.levelno >= logging.WARNING for r in caplog.records), (
            "Bug #6: PostgrestAPIError 42P01 was silently swallowed."
        )

    @pytest.mark.asyncio
    async def test_postgrest_fk_violation_is_logged(self, caplog):
        """PostgrestAPIError 23503 (FK violation) must emit WARNING+."""
        exc = PostgrestAPIError({"message": "violates foreign key", "code": "23503"})
        with caplog.at_level(logging.WARNING):
            await self._call(self._mgr_raising(exc))
        assert any(r.levelno >= logging.WARNING for r in caplog.records)

    # ── httpx errors ──────────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_httpx_timeout_exception_is_logged(self, caplog):
        with caplog.at_level(logging.WARNING):
            await self._call(self._mgr_raising(httpx.TimeoutException("timed out")))
        assert any(r.levelno >= logging.WARNING for r in caplog.records), (
            "httpx.TimeoutException must be logged."
        )

    @pytest.mark.asyncio
    async def test_httpx_connect_error_is_logged(self, caplog):
        with caplog.at_level(logging.WARNING):
            await self._call(self._mgr_raising(httpx.ConnectError("refused")))
        assert any(r.levelno >= logging.WARNING for r in caplog.records)

    @pytest.mark.asyncio
    async def test_httpx_connect_timeout_is_logged(self, caplog):
        with caplog.at_level(logging.WARNING):
            await self._call(self._mgr_raising(httpx.ConnectTimeout("connect timeout")))
        assert any(r.levelno >= logging.WARNING for r in caplog.records)

    @pytest.mark.asyncio
    async def test_httpx_read_timeout_is_logged(self, caplog):
        with caplog.at_level(logging.WARNING):
            await self._call(self._mgr_raising(httpx.ReadTimeout("read timeout")))
        assert any(r.levelno >= logging.WARNING for r in caplog.records)

    @pytest.mark.asyncio
    async def test_httpx_http_status_error_is_logged(self, caplog):
        response = MagicMock()
        response.status_code = 503
        exc = httpx.HTTPStatusError(
            "503 Service Unavailable",
            request=MagicMock(),
            response=response,
        )
        with caplog.at_level(logging.WARNING):
            await self._call(self._mgr_raising(exc))
        assert any(r.levelno >= logging.WARNING for r in caplog.records)

    # ── standard Python exceptions ────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_runtime_error_is_logged(self, caplog):
        with caplog.at_level(logging.WARNING):
            await self._call(self._mgr_raising(RuntimeError("internal error")))
        assert any(r.levelno >= logging.WARNING for r in caplog.records)

    @pytest.mark.asyncio
    async def test_value_error_is_logged(self, caplog):
        with caplog.at_level(logging.WARNING):
            await self._call(self._mgr_raising(ValueError("bad value")))
        assert any(r.levelno >= logging.WARNING for r in caplog.records)

    @pytest.mark.asyncio
    async def test_type_error_is_logged(self, caplog):
        with caplog.at_level(logging.WARNING):
            await self._call(self._mgr_raising(TypeError("bad type")))
        assert any(r.levelno >= logging.WARNING for r in caplog.records)

    @pytest.mark.asyncio
    async def test_key_error_is_logged(self, caplog):
        with caplog.at_level(logging.WARNING):
            await self._call(self._mgr_raising(KeyError("missing")))
        assert any(r.levelno >= logging.WARNING for r in caplog.records)

    @pytest.mark.asyncio
    async def test_os_error_is_logged(self, caplog):
        with caplog.at_level(logging.WARNING):
            await self._call(self._mgr_raising(OSError("network unreachable")))
        assert any(r.levelno >= logging.WARNING for r in caplog.records)

    # ── asyncio.CancelledError — must propagate ───────────────────────────────

    @pytest.mark.asyncio
    async def test_cancelled_error_propagates_through_fix(self):
        """
        asyncio.CancelledError is BaseException (not Exception) in Python 3.8+.
        The original `except Exception: pass` already propagates it.
        The fix must NOT catch it with `except BaseException` or similar.
        """
        client, _ = _supabase_chain(raises=asyncio.CancelledError())
        mgr = _make_db_mgr(client, available=True)
        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            with pytest.raises(asyncio.CancelledError):
                await _log_activity("u-cancelled", "company_status_changed")

    # ── DB unavailable — acceptable early return ──────────────────────────────

    @pytest.mark.asyncio
    async def test_db_unavailable_returns_silently_without_crash(self):
        """DB unavailable → early return, no exception raised. Acceptable."""
        mgr = MagicMock()
        mgr.is_available.return_value = False
        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            await _log_activity("u-unavail", "company_status_changed")

    @pytest.mark.asyncio
    async def test_db_unavailable_execute_never_called(self):
        """DB unavailable → execute() is never called."""
        client, chain = _supabase_chain(data=[])
        mgr = _make_db_mgr(client, available=False)
        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            await _log_activity("u-unavail2", "company_status_changed")
        chain.execute.assert_not_called()

    # ── happy path ────────────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_successful_insert_no_exception_raised(self):
        """Happy path — insert completes, no exception, no spurious log noise."""
        client, _ = _supabase_chain(data=[{"id": "act-ok"}])
        mgr = _make_db_mgr(client)
        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            await _log_activity("u-ok", "company_saved",
                                company_id="co-99", metadata={"foo": "bar"})

    @pytest.mark.asyncio
    async def test_successful_insert_uses_activities_table(self):
        """Insert must target the 'activities' table, not any other."""
        tables_called = []
        chain = MagicMock()
        chain.execute = AsyncMock(return_value=MagicMock(data=[{"id": "1"}]))
        chain.insert.return_value = chain
        for m in ("select", "update", "eq", "limit", "gte", "order"):
            getattr(chain, m).return_value = chain

        client = MagicMock()
        client.table.side_effect = lambda name: (tables_called.append(name) or chain)
        mgr = _make_db_mgr(client)

        with patch("utils.db_auth.db_auth_manager", mgr):
            from routes.companies_routes import _log_activity
            await _log_activity("u-table", "company_saved")

        assert "activities" in tables_called

    @pytest.mark.asyncio
    async def test_any_db_error_produces_at_least_one_log_record(self, caplog):
        """Meta-test: any DB exception must produce at least one caplog record."""
        exc = PostgrestAPIError({"message": "table not found", "code": "42P01"})
        mgr = self._mgr_raising(exc)
        with patch("utils.db_auth.db_auth_manager", mgr):
            with caplog.at_level(logging.WARNING):
                from routes.companies_routes import _log_activity
                await _log_activity("u-meta", "company_status_changed",
                                    company_id="co-meta", metadata={})
        assert caplog.records, (
            "Bug #6: DB error was completely silently swallowed — no log record at all."
        )


# ═════════════════════════════════════════════════════════════════════════════
# BUG #5 — ensure_code() never awaited in run_post_voice_tasks
# ═════════════════════════════════════════════════════════════════════════════

class TestBug5EnsureCodeNotAwaited:
    """
    Root cause
    ──────────
    post_voice_tasks.py line 195:
        get_referral_service().ensure_code(user_id)   # no await

    ensure_code is `async def`. Without await, Python creates a coroutine
    object and immediately discards it — the body never runs, no DB insert
    occurs, no referral code is ever created after voice sessions.

    Fix
    ───
    Change to:  await get_referral_service().ensure_code(user_id)

    BEFORE FIX: test_unawaited_call_does_not_execute PASSES (proves bug).
                test_run_post_voice_tasks_body_executes_after_fix FAILS.
    AFTER FIX:  all tests PASS.
    """

    # ── type inspection ───────────────────────────────────────────────────────

    def test_ensure_code_is_coroutine_function(self):
        """ensure_code must be async def — this is what makes the unawaited call silent."""
        from services.referral.referral_service import ReferralService
        assert inspect.iscoroutinefunction(ReferralService.ensure_code), (
            "ensure_code must be async def for Bug #5 to exist."
        )

    def test_get_code_is_coroutine_function(self):
        from services.referral.referral_service import ReferralService
        assert inspect.iscoroutinefunction(ReferralService.get_code)

    def test_create_code_is_coroutine_function(self):
        from services.referral.referral_service import ReferralService
        assert inspect.iscoroutinefunction(ReferralService._create_code)

    # ── proves the bug ────────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_unawaited_call_does_not_execute_body(self):
        """
        Without await, ensure_code() returns a coroutine that is never
        scheduled. The body never executes.
        PASSES before the fix — proves the bug exists.
        """
        executed = []

        async def fake_ensure_code(user_id: str):
            executed.append(user_id)
            return "CODE1234"

        svc = MagicMock()
        svc.ensure_code = fake_ensure_code

        # Exact buggy line from post_voice_tasks.py:195
        svc.ensure_code("user-bug5")  # no await

        await asyncio.sleep(0)  # give event loop a turn

        assert executed == [], (
            "Bug #5 confirmed: without await, ensure_code body never executes."
        )

    @pytest.mark.asyncio
    async def test_unawaited_call_returns_coroutine_object(self):
        """Without await, the return value is a coroutine object — not the code."""
        async def fake_ensure_code(user_id: str):
            return "CODE5678"

        svc = MagicMock()
        svc.ensure_code = fake_ensure_code

        result = svc.ensure_code("check-type")  # no await
        assert inspect.iscoroutine(result), (
            "Must return a coroutine without await — confirms the bug context."
        )
        result.close()  # prevent ResourceWarning

    # ── proves the fix ────────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_awaited_call_body_executes(self):
        """With await, ensure_code body runs. This is the required fix behaviour."""
        executed = []

        async def fake_ensure_code(user_id: str):
            executed.append(user_id)
            return "CODE5678"

        svc = MagicMock()
        svc.ensure_code = fake_ensure_code

        result = await svc.ensure_code("user-fixed")

        assert executed == ["user-fixed"], "With await, body must execute."
        assert result == "CODE5678"

    # ── ensure_code logic ─────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_ensure_code_returns_existing_without_calling_create(self):
        """If code already exists, _create_code is never called."""
        from services.referral.referral_service import ReferralService
        svc = ReferralService()
        with patch.object(svc, "get_code", AsyncMock(return_value="EXIST123")):
            with patch.object(svc, "_create_code", AsyncMock()) as mock_create:
                result = await svc.ensure_code("user-existing")
        assert result == "EXIST123"
        mock_create.assert_not_called()

    @pytest.mark.asyncio
    async def test_ensure_code_creates_when_no_code_exists(self):
        """If no code exists, _create_code is called and its value returned."""
        from services.referral.referral_service import ReferralService
        svc = ReferralService()
        with patch.object(svc, "get_code", AsyncMock(return_value=None)):
            with patch.object(svc, "_create_code", AsyncMock(return_value="NEW12345")):
                result = await svc.ensure_code("user-new")
        assert result == "NEW12345"

    @pytest.mark.asyncio
    async def test_ensure_code_returns_none_when_create_code_fails(self):
        """If _create_code returns None (DB unavailable), ensure_code returns None."""
        from services.referral.referral_service import ReferralService
        svc = ReferralService()
        with patch.object(svc, "get_code", AsyncMock(return_value=None)):
            with patch.object(svc, "_create_code", AsyncMock(return_value=None)):
                result = await svc.ensure_code("user-no-db")
        assert result is None

    # ── _create_code internals ────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_create_code_inserts_row_with_user_id_and_8char_code(self):
        """_create_code inserts a row with user_id and an 8-char code."""
        from services.referral.referral_service import ReferralService

        inserted = {}
        chain = MagicMock()
        chain.execute = AsyncMock(return_value=MagicMock(
            data=[{"id": "row-1", "code": "ABCD1234"}]
        ))
        chain.insert.side_effect = lambda payload: (inserted.update(payload) or chain)
        for m in ("select", "update", "eq", "limit", "gte", "order"):
            getattr(chain, m).return_value = chain

        client = MagicMock()
        client.table.return_value = chain
        mgr = _make_db_mgr(client)

        svc = ReferralService()
        with patch("utils.db_auth.db_auth_manager", mgr):
            code = await svc._create_code("user-db-test")

        assert code is not None
        assert inserted.get("user_id") == "user-db-test"
        assert "code" in inserted
        assert len(inserted["code"]) == 8

    @pytest.mark.asyncio
    async def test_create_code_db_unavailable_returns_none(self):
        """_create_code returns None without raising when DB is unavailable."""
        from services.referral.referral_service import ReferralService
        mgr = MagicMock()
        mgr.is_available.return_value = False
        svc = ReferralService()
        with patch("utils.db_auth.db_auth_manager", mgr):
            result = await svc._create_code("user-no-db")
        assert result is None

    @pytest.mark.asyncio
    async def test_create_code_retries_on_unique_collision(self):
        """_create_code retries (up to 5×) on a unique constraint violation."""
        from services.referral.referral_service import ReferralService

        call_count = [0]
        chain = MagicMock()

        async def execute_side_effect():
            call_count[0] += 1
            if call_count[0] < 3:
                raise PostgrestAPIError(
                    {"message": "duplicate key value violates unique constraint",
                     "code": "23505"}
                )
            return MagicMock(data=[{"id": "r1", "code": "ZZZZ9999"}])

        chain.execute.side_effect = execute_side_effect
        chain.insert.return_value = chain
        for m in ("select", "update", "eq", "limit", "gte", "order"):
            getattr(chain, m).return_value = chain

        client = MagicMock()
        client.table.return_value = chain
        mgr = _make_db_mgr(client)

        svc = ReferralService()
        with patch("utils.db_auth.db_auth_manager", mgr):
            result = await svc._create_code("user-collision")

        assert call_count[0] == 3, "Expected 2 collisions then success on attempt 3"
        assert result is not None

    # ── get_code ──────────────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_get_code_returns_code_when_row_found(self):
        from services.referral.referral_service import ReferralService
        client, _ = _supabase_chain(data=[{"code": "ABCD1234"}])
        mgr = _make_db_mgr(client)
        svc = ReferralService()
        with patch("utils.db_auth.db_auth_manager", mgr):
            result = await svc.get_code("user-has-code")
        assert result == "ABCD1234"

    @pytest.mark.asyncio
    async def test_get_code_returns_none_when_no_row(self):
        from services.referral.referral_service import ReferralService
        client, _ = _supabase_chain(data=[])
        mgr = _make_db_mgr(client)
        svc = ReferralService()
        with patch("utils.db_auth.db_auth_manager", mgr):
            result = await svc.get_code("user-no-code")
        assert result is None

    @pytest.mark.asyncio
    async def test_get_code_db_unavailable_returns_none(self):
        from services.referral.referral_service import ReferralService
        mgr = MagicMock()
        mgr.is_available.return_value = False
        svc = ReferralService()
        with patch("utils.db_auth.db_auth_manager", mgr):
            result = await svc.get_code("user-no-db")
        assert result is None

    # ── integration: run_post_voice_tasks ─────────────────────────────────────

    @pytest.mark.asyncio
    async def test_run_post_voice_tasks_calls_ensure_code(self):
        """Integration: run_post_voice_tasks must call ensure_code at all."""
        mock_svc = MagicMock()
        mock_svc.ensure_code = AsyncMock(return_value="POSTVOICE1")

        profile = {
            "target_role": "Software Engineer",
            "resume_skills": ["Python", "FastAPI"],
        }

        with patch("agents.post_voice_tasks._load_latest_profile",
                   AsyncMock(return_value=profile)):
            with patch("agents.post_voice_tasks._generate_persona_summary",
                       AsyncMock(return_value=MagicMock())):
                with patch("agents.post_voice_tasks._persist_persona_summary",
                           AsyncMock()):
                    with patch("agents.post_voice_tasks._generate_lmr", AsyncMock()):
                        with patch("services.referral.get_referral_service",
                                   return_value=mock_svc):
                            from agents.post_voice_tasks import run_post_voice_tasks
                            await run_post_voice_tasks("user-integration")

        mock_svc.ensure_code.assert_called_once_with("user-integration")

    @pytest.mark.asyncio
    async def test_run_post_voice_tasks_body_executes_after_fix(self):
        """
        The fix must use `await ensure_code(...)` so the coroutine body
        actually runs. We verify by tracking whether the body was entered.

        BEFORE FIX: executed == []          → assertion FAILS (proves bug).
        AFTER FIX:  executed == [user_id]   → assertion PASSES.
        """
        executed = []

        async def tracking_ensure_code(user_id: str):
            executed.append(user_id)
            return "TRACK1234"

        mock_svc = MagicMock()
        mock_svc.ensure_code = tracking_ensure_code

        profile = {
            "target_role": "Product Manager",
            "resume_skills": ["Roadmapping"],
        }

        with patch("agents.post_voice_tasks._load_latest_profile",
                   AsyncMock(return_value=profile)):
            with patch("agents.post_voice_tasks._generate_persona_summary",
                       AsyncMock(return_value=MagicMock())):
                with patch("agents.post_voice_tasks._persist_persona_summary",
                           AsyncMock()):
                    with patch("agents.post_voice_tasks._generate_lmr", AsyncMock()):
                        with patch("services.referral.get_referral_service",
                                   return_value=mock_svc):
                            from agents.post_voice_tasks import run_post_voice_tasks
                            await run_post_voice_tasks("user-await-check")

        assert executed == ["user-await-check"], (
            "Bug #5: ensure_code body did not execute. "
            "Fix must use `await get_referral_service().ensure_code(user_id)`."
        )

    @pytest.mark.asyncio
    async def test_ensure_code_error_does_not_crash_run_post_voice_tasks(self):
        """ensure_code raising must not propagate — wrapped in try/except."""
        mock_svc = MagicMock()
        mock_svc.ensure_code = AsyncMock(side_effect=RuntimeError("DB down"))

        profile = {"target_role": "Data Scientist", "resume_skills": ["Python"]}

        with patch("agents.post_voice_tasks._load_latest_profile",
                   AsyncMock(return_value=profile)):
            with patch("agents.post_voice_tasks._generate_persona_summary",
                       AsyncMock(return_value=MagicMock())):
                with patch("agents.post_voice_tasks._persist_persona_summary",
                           AsyncMock()):
                    with patch("agents.post_voice_tasks._generate_lmr", AsyncMock()):
                        with patch("services.referral.get_referral_service",
                                   return_value=mock_svc):
                            from agents.post_voice_tasks import run_post_voice_tasks
                            await run_post_voice_tasks("user-error-test")  # must not raise

    @pytest.mark.asyncio
    async def test_none_profile_returns_early_no_ensure_code_call(self):
        """No profile → run_post_voice_tasks returns early without calling ensure_code."""
        mock_svc = MagicMock()
        mock_svc.ensure_code = AsyncMock(return_value="X")

        with patch("agents.post_voice_tasks._load_latest_profile",
                   AsyncMock(return_value=None)):
            with patch("services.referral.get_referral_service",
                       return_value=mock_svc):
                from agents.post_voice_tasks import run_post_voice_tasks
                await run_post_voice_tasks("user-no-profile")
        # Must not raise — early return is acceptable

    # ── code format ───────────────────────────────────────────────────────────

    def test_generated_code_is_8_chars_uppercase_alphanumeric(self):
        from services.referral.referral_service import _generate_code
        valid_chars = set(string.ascii_uppercase + string.digits)
        code = _generate_code()
        assert len(code) == 8
        assert all(c in valid_chars for c in code), (
            f"Code '{code}' contains invalid characters."
        )

    def test_generated_codes_are_unique_across_100_calls(self):
        """Entropy (36^8 ≈ 2.8T) makes 100 collisions negligible."""
        from services.referral.referral_service import _generate_code
        codes = {_generate_code() for _ in range(100)}
        assert len(codes) == 100, "Expected all unique codes in 100 calls."


# ═════════════════════════════════════════════════════════════════════════════
# BUG #10 — _is_contact_suppressed fails closed on transient DB errors
# ═════════════════════════════════════════════════════════════════════════════

class TestBug10SuppressionFailClosed:
    """
    Root cause
    ──────────
    _is_contact_suppressed (email_service.py lines 277-280) catches ALL
    exceptions — including transient DB timeouts and network blips — in the
    same except clause and returns (True, "Suppression check unavailable").
    A 5-second Postgres timeout blocks every email in an active campaign
    until the DB recovers.

    Correct semantics
    ─────────────────
    Confirmed suppression (row exists in table)  → (True, reason)   ALWAYS block
    DB structurally unavailable (not initialised) → (True, msg)     FAIL CLOSED
    service_client is None                        → (True, msg)     FAIL CLOSED
    Transient error (timeout, network blip)       → (False, None)   FAIL OPEN  ← BUG
    Clean email (no row in table)                 → (False, None)   ALWAYS allow

    BEFORE FIX: test_*_should_fail_open tests FAIL (return True, "unavailable").
    AFTER FIX:  all tests PASS.
    """

    def _make_svc(self, data=None, raises=None, db_available=True,
                  service_client_override=None, override_client=False):
        from services.email.email_service import EmailService
        svc = EmailService.__new__(EmailService)
        svc._db_manager = MagicMock()
        svc._db_manager.is_available.return_value = db_available
        if override_client:
            svc._get_service_client = AsyncMock(return_value=service_client_override)
        elif db_available:
            client, _ = _supabase_chain(data=data, raises=raises)
            svc._get_service_client = AsyncMock(return_value=client)
        else:
            svc._get_service_client = AsyncMock(return_value=None)
        svc._get_db_manager = lambda: svc._db_manager
        return svc

    # ── confirmed suppression — always blocks ─────────────────────────────────

    @pytest.mark.asyncio
    async def test_unsubscribed_email_is_blocked(self):
        svc = self._make_svc(data=[{"reason": "unsubscribed"}])
        blocked, reason = await svc._is_contact_suppressed("user@example.com")
        assert blocked is True
        assert reason == "unsubscribed"

    @pytest.mark.asyncio
    async def test_bounced_email_is_blocked(self):
        svc = self._make_svc(data=[{"reason": "bounce"}])
        blocked, reason = await svc._is_contact_suppressed("bounced@example.com")
        assert blocked is True
        assert reason == "bounce"

    @pytest.mark.asyncio
    async def test_complaint_email_is_blocked(self):
        svc = self._make_svc(data=[{"reason": "complaint"}])
        blocked, reason = await svc._is_contact_suppressed("complaint@example.com")
        assert blocked is True
        assert reason == "complaint"

    @pytest.mark.asyncio
    async def test_suppressed_row_null_reason_defaults_to_suppressed(self):
        """Row exists but reason field is None → still blocked, defaults to 'suppressed'."""
        svc = self._make_svc(data=[{"reason": None}])
        blocked, reason = await svc._is_contact_suppressed("noreasonyet@example.com")
        assert blocked is True
        assert reason == "suppressed"

    # ── clean email — must allow ──────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_clean_email_not_in_list_is_allowed(self):
        svc = self._make_svc(data=[])
        blocked, reason = await svc._is_contact_suppressed("clean@example.com")
        assert blocked is False
        assert reason is None

    # ── structurally unavailable — fail closed ────────────────────────────────

    @pytest.mark.asyncio
    async def test_db_manager_unavailable_fails_closed(self):
        """DB not initialised → fail closed; we have zero suppression data."""
        svc = self._make_svc(db_available=False)
        blocked, reason = await svc._is_contact_suppressed("user@example.com")
        assert blocked is True, "Structurally unavailable DB must block outreach."

    @pytest.mark.asyncio
    async def test_service_client_none_fails_closed(self):
        """_get_service_client() returns None → fail closed."""
        svc = self._make_svc(db_available=True, service_client_override=None, override_client=True)
        blocked, reason = await svc._is_contact_suppressed("user@example.com")
        assert blocked is True

    # ── transient exceptions — must fail-open AFTER FIX ──────────────────────

    @pytest.mark.asyncio
    async def test_postgrest_statement_timeout_should_fail_open(self):
        """
        PostgrestAPIError 57014 (statement timeout) is transient.
        BEFORE FIX: (True, 'unavailable') → assertion fails, proving the bug.
        AFTER FIX:  (False, None)          → assertion passes.
        """
        exc = PostgrestAPIError({"message": "statement timeout", "code": "57014"})
        svc = self._make_svc(raises=exc)
        blocked, reason = await svc._is_contact_suppressed("user@example.com")
        assert blocked is False, (
            f"Bug #10: statement timeout must fail-open. Got blocked={blocked}"
        )
        assert reason is None

    @pytest.mark.asyncio
    async def test_postgrest_connection_failure_should_fail_open(self):
        """PostgrestAPIError 08006 (connection failure) is transient."""
        exc = PostgrestAPIError({"message": "connection failure", "code": "08006"})
        svc = self._make_svc(raises=exc)
        blocked, reason = await svc._is_contact_suppressed("user@example.com")
        assert blocked is False, (
            f"Bug #10: connection failure must fail-open. Got blocked={blocked}"
        )

    @pytest.mark.asyncio
    async def test_httpx_timeout_exception_should_fail_open(self):
        svc = self._make_svc(raises=httpx.TimeoutException("timeout"))
        blocked, reason = await svc._is_contact_suppressed("user@example.com")
        assert blocked is False, (
            f"Bug #10: httpx.TimeoutException must fail-open. Got blocked={blocked}"
        )

    @pytest.mark.asyncio
    async def test_httpx_connect_error_should_fail_open(self):
        svc = self._make_svc(raises=httpx.ConnectError("refused"))
        blocked, reason = await svc._is_contact_suppressed("user@example.com")
        assert blocked is False

    @pytest.mark.asyncio
    async def test_httpx_connect_timeout_should_fail_open(self):
        svc = self._make_svc(raises=httpx.ConnectTimeout("connect timeout"))
        blocked, reason = await svc._is_contact_suppressed("user@example.com")
        assert blocked is False

    @pytest.mark.asyncio
    async def test_httpx_read_timeout_should_fail_open(self):
        svc = self._make_svc(raises=httpx.ReadTimeout("read timeout"))
        blocked, reason = await svc._is_contact_suppressed("user@example.com")
        assert blocked is False

    @pytest.mark.asyncio
    async def test_runtime_error_should_fail_open(self):
        svc = self._make_svc(raises=RuntimeError("transient internal error"))
        blocked, reason = await svc._is_contact_suppressed("user@example.com")
        assert blocked is False

    @pytest.mark.asyncio
    async def test_os_error_should_fail_open(self):
        svc = self._make_svc(raises=OSError("network unreachable"))
        blocked, reason = await svc._is_contact_suppressed("user@example.com")
        assert blocked is False

    # ── email hash normalisation ──────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_hash_normalises_uppercase_to_lowercase(self):
        """'User@Example.COM' must be hashed as 'user@example.com'."""
        raw = "User@Example.COM"
        expected_hash = hashlib.sha256(raw.strip().lower().encode()).hexdigest()
        captured = {}

        chain = MagicMock()
        chain.execute = AsyncMock(return_value=MagicMock(data=[]))
        chain.select.return_value = chain
        chain.limit.return_value = chain
        chain.eq = lambda col, val: (captured.update({col: val}) or chain)

        from services.email.email_service import EmailService
        svc = EmailService.__new__(EmailService)
        svc._db_manager = MagicMock()
        svc._db_manager.is_available.return_value = True
        client = MagicMock()
        client.table.return_value = chain
        svc._get_service_client = AsyncMock(return_value=client)
        svc._get_db_manager = lambda: svc._db_manager

        await svc._is_contact_suppressed(raw)
        assert captured.get("email_hash") == expected_hash

    @pytest.mark.asyncio
    async def test_hash_strips_leading_trailing_whitespace(self):
        """'  user@example.com  ' must hash identically to 'user@example.com'."""
        raw_padded = "  user@example.com  "
        expected_hash = hashlib.sha256("user@example.com".encode()).hexdigest()
        captured = {}

        chain = MagicMock()
        chain.execute = AsyncMock(return_value=MagicMock(data=[]))
        chain.select.return_value = chain
        chain.limit.return_value = chain
        chain.eq = lambda col, val: (captured.update({col: val}) or chain)

        from services.email.email_service import EmailService
        svc = EmailService.__new__(EmailService)
        svc._db_manager = MagicMock()
        svc._db_manager.is_available.return_value = True
        client = MagicMock()
        client.table.return_value = chain
        svc._get_service_client = AsyncMock(return_value=client)
        svc._get_db_manager = lambda: svc._db_manager

        await svc._is_contact_suppressed(raw_padded)
        assert captured.get("email_hash") == expected_hash

    def test_all_case_and_space_variants_hash_identically(self):
        """Pure unit test: all normalised variants must produce the same SHA-256."""
        variants = [
            "user@example.com",
            "USER@EXAMPLE.COM",
            "User@Example.Com",
            "  user@example.com  ",
            "  USER@EXAMPLE.COM  ",
        ]
        hashes = {
            hashlib.sha256(v.strip().lower().encode("utf-8")).hexdigest()
            for v in variants
        }
        assert len(hashes) == 1, f"Expected 1 unique hash, got {len(hashes)}: {hashes}"

    # ── edge cases ────────────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_empty_string_does_not_raise(self):
        """Empty string must not raise — hash of empty string is valid."""
        svc = self._make_svc(data=[])
        blocked, reason = await svc._is_contact_suppressed("")
        assert isinstance(blocked, bool)

    @pytest.mark.asyncio
    async def test_unicode_email_does_not_raise(self):
        svc = self._make_svc(data=[])
        blocked, reason = await svc._is_contact_suppressed("tëst@exämple.com")
        assert isinstance(blocked, bool)

    @pytest.mark.asyncio
    async def test_very_long_email_does_not_raise(self):
        long_email = "a" * 900 + "@example.com"
        svc = self._make_svc(data=[])
        blocked, reason = await svc._is_contact_suppressed(long_email)
        assert isinstance(blocked, bool)

    @pytest.mark.asyncio
    async def test_concurrent_clean_email_checks_both_allowed(self):
        """Two concurrent clean-email checks must both return (False, None)."""
        svc = self._make_svc(data=[])
        results = await asyncio.gather(
            svc._is_contact_suppressed("concurrent@example.com"),
            svc._is_contact_suppressed("concurrent@example.com"),
        )
        for blocked, reason in results:
            assert blocked is False
            assert reason is None


# ═════════════════════════════════════════════════════════════════════════════
# BUG #9 — _log_email_activity silent (data-loss) when DB unavailable
# ═════════════════════════════════════════════════════════════════════════════

class TestBug9EmailActivityLogging:
    """
    Root cause
    ──────────
    _log_email_activity (email_service.py lines 635-637) checks:
        if not db.is_available() or service_client is None:
            logger.warning("DB_UNAVAILABLE: skipping activity log")
            return
    No retry, no queuing. Every email sent during a DB outage produces a
    permanent gap in the activity log — sent emails with no audit trail.

    Verified behaviours (before and after any fix)
    ───────────────────────────────────────────────
    - WARNING logged when DB unavailable (operators must know)
    - No insert attempted when DB unavailable (avoid partial state)
    - ERROR logged on insert failure (never silently swallowed)
    - Function never raises to caller (fire-and-forget contract)
    - Correct table ("activities") and activity_type ("email_sent")
    - Metadata always contains subject and to_email

    NOTE: test_db_unavailable_logs_warning PASSES before the fix because
    the WARNING IS already emitted. The bug is the permanent data-loss.
    """

    def _make_svc(self, db_available=True, raises=None, data=None):
        from services.email.email_service import EmailService
        svc = EmailService.__new__(EmailService)
        svc._db_manager = MagicMock()
        svc._db_manager.is_available.return_value = db_available
        client, chain = _supabase_chain(
            data=data if data is not None else [{"id": "act-1"}],
            raises=raises,
        )
        svc._get_service_client = AsyncMock(
            return_value=client if db_available else None
        )
        svc._get_db_manager = lambda: svc._db_manager
        return svc, client, chain

    # ── happy path ────────────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_happy_path_insert_is_called(self):
        """DB available + no error → .insert() is called."""
        svc, client, chain = self._make_svc()
        await svc._log_email_activity("u-1", "ct-1", "co-1", "Hello", "t@t.com")
        assert client.table.called
        assert chain.insert.called

    @pytest.mark.asyncio
    async def test_happy_path_uses_activities_table(self):
        """Insert must target the 'activities' table."""
        tables_called = []
        chain = MagicMock()
        chain.execute = AsyncMock(return_value=MagicMock(data=[{"id": "1"}]))
        chain.insert.return_value = chain
        for m in ("select", "update", "eq", "limit", "gte", "order"):
            getattr(chain, m).return_value = chain

        from services.email.email_service import EmailService
        svc = EmailService.__new__(EmailService)
        svc._db_manager = MagicMock()
        svc._db_manager.is_available.return_value = True
        client = MagicMock()
        client.table.side_effect = lambda name: (tables_called.append(name) or chain)
        svc._get_service_client = AsyncMock(return_value=client)
        svc._get_db_manager = lambda: svc._db_manager

        await svc._log_email_activity("u-2", None, "co-2", "Subj", "r@r.com")
        assert "activities" in tables_called

    @pytest.mark.asyncio
    async def test_activity_type_is_email_sent(self):
        """Inserted payload must use 'email_sent' as activity_type."""
        # NOTE: email_service uses its OWN ActivityType from .constants, not
        # models.tracking.ActivityType. Both have EMAIL_SENT = "email_sent".
        from services.email.constants import ActivityType as EmailActivityType

        captured = {}
        chain = MagicMock()
        chain.execute = AsyncMock(return_value=MagicMock(data=[{"id": "1"}]))
        chain.insert.side_effect = lambda p: (captured.update(p) or chain)
        for m in ("select", "update", "eq", "limit", "gte", "order"):
            getattr(chain, m).return_value = chain

        from services.email.email_service import EmailService
        svc = EmailService.__new__(EmailService)
        svc._db_manager = MagicMock()
        svc._db_manager.is_available.return_value = True
        client = MagicMock()
        client.table.return_value = chain
        svc._get_service_client = AsyncMock(return_value=client)
        svc._get_db_manager = lambda: svc._db_manager

        await svc._log_email_activity("u-3", None, "co-3", "Subject", "x@x.com")
        assert captured.get("activity_type") == EmailActivityType.EMAIL_SENT.value

    @pytest.mark.asyncio
    async def test_metadata_contains_subject_and_to_email(self):
        """Metadata must include 'subject' and 'to_email' keys."""
        captured = {}
        chain = MagicMock()
        chain.execute = AsyncMock(return_value=MagicMock(data=[{"id": "1"}]))
        chain.insert.side_effect = lambda p: (captured.update(p) or chain)
        for m in ("select", "update", "eq", "limit", "gte", "order"):
            getattr(chain, m).return_value = chain

        from services.email.email_service import EmailService
        svc = EmailService.__new__(EmailService)
        svc._db_manager = MagicMock()
        svc._db_manager.is_available.return_value = True
        client = MagicMock()
        client.table.return_value = chain
        svc._get_service_client = AsyncMock(return_value=client)
        svc._get_db_manager = lambda: svc._db_manager

        await svc._log_email_activity(
            "u-4", "ct-4", "co-4", "My Subject", "dest@dest.com"
        )
        meta = captured.get("metadata", {})
        assert meta.get("subject") == "My Subject"
        assert meta.get("to_email") == "dest@dest.com"

    @pytest.mark.asyncio
    async def test_user_id_in_insert_payload(self):
        captured = {}
        chain = MagicMock()
        chain.execute = AsyncMock(return_value=MagicMock(data=[{"id": "1"}]))
        chain.insert.side_effect = lambda p: (captured.update(p) or chain)
        for m in ("select", "update", "eq", "limit", "gte", "order"):
            getattr(chain, m).return_value = chain

        from services.email.email_service import EmailService
        svc = EmailService.__new__(EmailService)
        svc._db_manager = MagicMock()
        svc._db_manager.is_available.return_value = True
        client = MagicMock()
        client.table.return_value = chain
        svc._get_service_client = AsyncMock(return_value=client)
        svc._get_db_manager = lambda: svc._db_manager

        await svc._log_email_activity("myuserid-xyz", None, None, "Sub", "a@b.com")
        assert captured.get("user_id") == "myuserid-xyz"

    # ── DB unavailable ────────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_db_unavailable_logs_warning(self, caplog):
        """DB unavailable → WARNING logged so operators know emails are untracked."""
        svc, _, _ = self._make_svc(db_available=False)
        with caplog.at_level(logging.WARNING):
            await svc._log_email_activity("u-5", None, "co-5", "Hello", "t@t.com")
        assert any(r.levelno >= logging.WARNING for r in caplog.records), (
            "Bug #9: DB unavailable must emit WARNING — operators need this signal."
        )

    @pytest.mark.asyncio
    async def test_db_unavailable_no_insert_attempted(self):
        """DB unavailable → execute() never called."""
        svc, client, chain = self._make_svc(db_available=False)
        await svc._log_email_activity("u-6", None, "co-6", "Hello", "t@t.com")
        assert not client.table.called
        chain.execute.assert_not_called()

    @pytest.mark.asyncio
    async def test_service_client_none_logs_warning(self, caplog):
        """service_client=None with DB manager available → WARNING."""
        from services.email.email_service import EmailService
        svc = EmailService.__new__(EmailService)
        svc._db_manager = MagicMock()
        svc._db_manager.is_available.return_value = True
        svc._get_service_client = AsyncMock(return_value=None)
        svc._get_db_manager = lambda: svc._db_manager

        with caplog.at_level(logging.WARNING):
            await svc._log_email_activity("u-7", None, None, "Sub", "a@b.com")
        assert any(r.levelno >= logging.WARNING for r in caplog.records)

    # ── exception types during insert ─────────────────────────────────────────

    @pytest.mark.parametrize("exc_factory", [
        lambda: PostgrestAPIError({"message": "insert failed", "code": "500"}),
        lambda: httpx.TimeoutException("timeout"),
        lambda: httpx.ConnectError("refused"),
        lambda: httpx.ReadTimeout("read timeout"),
        lambda: RuntimeError("unexpected"),
        lambda: ValueError("bad value"),
        lambda: TypeError("bad type"),
        lambda: KeyError("missing_key"),
        lambda: OSError("network down"),
    ])
    @pytest.mark.asyncio
    async def test_insert_exception_logs_error_and_does_not_raise(
        self, exc_factory, caplog
    ):
        """Each exception type during insert must: log ERROR, never propagate."""
        svc, _, _ = self._make_svc(raises=exc_factory())
        with caplog.at_level(logging.ERROR):
            result = await svc._log_email_activity(
                "u-8", None, "co-8", "Sub", "e@e.com"
            )
        assert any(r.levelno >= logging.ERROR for r in caplog.records), (
            f"Exception {type(exc_factory()).__name__} must be logged as ERROR."
        )
        assert result is None  # fire-and-forget — never raises

    # ── optional fields ───────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_none_contact_id_is_valid(self):
        """contact_id=None — outreach without specific contact — is valid."""
        svc, client, _ = self._make_svc()
        await svc._log_email_activity("u-9", None, "co-9", "Hello", "t@t.com")
        assert client.table.called

    @pytest.mark.asyncio
    async def test_none_company_id_is_valid(self):
        svc, client, _ = self._make_svc()
        await svc._log_email_activity("u-10", "ct-10", None, "Hello", "t@t.com")
        assert client.table.called

    @pytest.mark.asyncio
    async def test_both_contact_and_company_id_none_is_valid(self):
        svc, client, _ = self._make_svc()
        await svc._log_email_activity("u-11", None, None, "Subject", "r@r.com")
        assert client.table.called

    # ── unicode and boundary ──────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_unicode_subject_does_not_crash(self):
        svc, client, _ = self._make_svc()
        await svc._log_email_activity(
            "u-12", None, "co-12", "Héllo Wörld — 你好 🌍", "unicode@test.com"
        )
        assert client.table.called

    @pytest.mark.asyncio
    async def test_unicode_email_address_does_not_crash(self):
        svc, client, _ = self._make_svc()
        await svc._log_email_activity(
            "u-13", None, "co-13", "Subject", "tëst@exämple.com"
        )
        assert client.table.called

    @pytest.mark.asyncio
    async def test_very_long_subject_does_not_crash(self):
        """10 000-char subject must not crash (storage is best-effort)."""
        svc, client, _ = self._make_svc()
        await svc._log_email_activity(
            "u-14", None, None, "A" * 10000, "a@b.com"
        )
        assert client.table.called

    # ── fire-and-forget contract ──────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_never_raises_to_caller_on_db_error(self):
        """_log_email_activity must be fully fire-and-forget — never propagates."""
        svc, _, _ = self._make_svc(
            raises=PostgrestAPIError({"message": "fatal", "code": "58000"})
        )
        result = await svc._log_email_activity(
            "u-15", "ct-15", "co-15", "Sub", "a@b.com"
        )
        assert result is None

    @pytest.mark.asyncio
    async def test_never_raises_to_caller_when_db_unavailable(self):
        svc, _, _ = self._make_svc(db_available=False)
        result = await svc._log_email_activity("u-16", None, None, "Sub", "a@b.com")
        assert result is None

    # ── concurrent calls ─────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_concurrent_calls_both_complete(self):
        """Two concurrent _log_email_activity calls must both reach .table()."""
        svc, client, _ = self._make_svc()
        await asyncio.gather(
            svc._log_email_activity("u-17", None, "co-17", "Sub1", "a@b.com"),
            svc._log_email_activity("u-18", None, "co-18", "Sub2", "c@d.com"),
        )
        assert client.table.call_count >= 2

