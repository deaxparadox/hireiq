"""
SC-11: Tests for _refresh_saved_company_snapshots.

Run: pytest tests/unit/test_snapshot_refresh.py -v
"""

from unittest.mock import MagicMock

from routes.companies_routes import _refresh_saved_company_snapshots, _REFRESH_FIELDS


def _mock_supabase(fresh_rows):
    sb = MagicMock()
    execute = MagicMock()
    execute.data = fresh_rows
    sb.table.return_value.select.return_value.in_.return_value.execute.return_value = execute
    return sb


class TestRefreshSavedCompanySnapshots:

    def test_refreshes_db_company(self):
        saved = [
            {"company_id": "c1", "source": "db", "company_data": {"name": "Old Name", "location": "Old"}},
        ]
        fresh = [{"id": "c1", "name": "New Name", "location": "Amsterdam", "has_active_jobs": True}]
        sb = _mock_supabase(fresh)

        result = _refresh_saved_company_snapshots(saved, sb)

        assert result[0]["company_data"]["name"] == "New Name"
        assert result[0]["company_data"]["location"] == "Amsterdam"
        assert result[0]["company_data"]["has_open_jobs"] is True

    def test_skips_llm_source(self):
        saved = [
            {"company_id": None, "source": "llm", "company_data": {"name": "LLM Co"}},
        ]
        sb = _mock_supabase([])

        result = _refresh_saved_company_snapshots(saved, sb)

        assert result[0]["company_data"]["name"] == "LLM Co"
        sb.table.assert_not_called()

    def test_preserves_user_set_fields(self):
        saved = [
            {
                "company_id": "c1", "source": "db",
                "company_data": {"name": "Old", "status": "contacted", "application_notes": "My notes"},
                "status": "applied",
            },
        ]
        fresh = [{"id": "c1", "name": "Fresh Name"}]
        sb = _mock_supabase(fresh)

        result = _refresh_saved_company_snapshots(saved, sb)

        assert result[0]["company_data"]["name"] == "Fresh Name"
        assert result[0]["company_data"]["application_notes"] == "My notes"
        assert result[0]["status"] == "applied"

    def test_no_refreshable_ids_skips_query(self):
        saved = [
            {"company_id": None, "source": "llm", "company_data": {"name": "LLM"}},
            {"company_id": None, "source": "llm", "company_data": {"name": "LLM2"}},
        ]
        sb = _mock_supabase([])

        _refresh_saved_company_snapshots(saved, sb)

        sb.table.assert_not_called()

    def test_missing_company_in_fresh_data_unchanged(self):
        saved = [
            {"company_id": "c1", "source": "db", "company_data": {"name": "Original"}},
            {"company_id": "c2", "source": "db", "company_data": {"name": "Also Original"}},
        ]
        fresh = [{"id": "c1", "name": "Updated"}]
        sb = _mock_supabase(fresh)

        result = _refresh_saved_company_snapshots(saved, sb)

        assert result[0]["company_data"]["name"] == "Updated"
        assert result[1]["company_data"]["name"] == "Also Original"

    def test_null_fresh_field_not_overwritten(self):
        saved = [
            {"company_id": "c1", "source": "db", "company_data": {"name": "Has Name", "logo_url": "old.png"}},
        ]
        fresh = [{"id": "c1", "name": "New Name", "logo_url": None}]
        sb = _mock_supabase(fresh)

        result = _refresh_saved_company_snapshots(saved, sb)

        assert result[0]["company_data"]["name"] == "New Name"
        assert result[0]["company_data"]["logo_url"] == "old.png"

    def test_empty_company_data_gets_populated(self):
        saved = [
            {"company_id": "c1", "source": "db", "company_data": None},
        ]
        fresh = [{"id": "c1", "name": "Fresh Co", "location": "Berlin"}]
        sb = _mock_supabase(fresh)

        result = _refresh_saved_company_snapshots(saved, sb)

        assert result[0]["company_data"]["name"] == "Fresh Co"
        assert result[0]["company_data"]["location"] == "Berlin"
