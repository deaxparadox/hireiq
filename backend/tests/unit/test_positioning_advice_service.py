"""Tests for positioning_advice_service — tech_stack dead-read removal (P-122)."""


class TestExtractSignalsSparseCheck:
    def _make_svc(self):
        from services.intelligence import positioning_advice_service as pa_module
        return pa_module.PositioningAdviceService()

    def test_company_with_active_jobs_not_sparse(self):
        svc = self._make_svc()
        company = {
            "name": "ActiveCo", "active_job_count": 10, "funding_stage": "",
            "company_type": "private", "industry": "Software", "funding_status": "",
        }
        signals = svc._extract_signals(company)
        assert signals.active_job_count == 10
        assert not signals.funding_stage
        assert not hasattr(signals, "tech_stack")

    def test_truly_sparse_company_has_few_jobs_and_no_funding(self):
        svc = self._make_svc()
        company = {
            "name": "TinyCo", "active_job_count": 1, "funding_stage": "",
            "company_type": "startup", "industry": "Software", "funding_status": "",
        }
        signals = svc._extract_signals(company)
        assert signals.active_job_count < 3 and not signals.funding_stage
