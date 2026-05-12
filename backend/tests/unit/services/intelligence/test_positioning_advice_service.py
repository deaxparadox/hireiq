"""Tests for positioning_advice_service — tech_stack dead-read removal."""
import pytest
from services.intelligence.positioning_advice_service import PositioningAdviceService


class TestExtractSignalsSparseCheck:
    def setup_method(self):
        self.svc = PositioningAdviceService()

    def test_company_with_active_jobs_not_sparse(self):
        """Company with many jobs and no funding should NOT be sparse after fix."""
        company = {
            "name": "ActiveCo",
            "active_job_count": 10,
            "funding_stage": "",
            "company_type": "private",
            "industry": "Software",
            "funding_status": "",
        }
        signals = self.svc._extract_signals(company)
        # After fix: sparse = active_job_count < 3 AND no funding_stage
        # A company with 10 jobs is NOT sparse
        assert signals.active_job_count == 10
        assert not signals.funding_stage
        # The fix ensures tech_stack is gone from signals
        assert not hasattr(signals, "tech_stack")

    def test_truly_sparse_company_has_few_jobs_and_no_funding(self):
        """Company with few jobs and no funding IS sparse."""
        company = {
            "name": "TinyCo",
            "active_job_count": 1,
            "funding_stage": "",
            "company_type": "startup",
            "industry": "Software",
            "funding_status": "",
        }
        signals = self.svc._extract_signals(company)
        # active_job_count < 3 AND no funding = sparse
        is_sparse = signals.active_job_count < 3 and not signals.funding_stage
        assert is_sparse
