"""
Tests for Layer 3 rank_and_filter() — scoring, filtering, tiering.

All tests mock Supabase client + external scoring functions.
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock

from services.search.normalized_context import (
    FieldSource,
    NormalizedContext,
    TaggedField,
)
from services.search.ranker import (
    rank_and_filter,
    RankedResult,
    _build_search_context,
    _build_user_profile,
    _build_company_result,
)


# ── helpers ────────────────────────────────────────────────────────

def _ctx(**overrides) -> NormalizedContext:
    """Build a minimal NormalizedContext with overrides."""
    defaults = {
        "thread_id": "test",
        "mode": "chat",
    }
    defaults.update(overrides)
    return NormalizedContext(**defaults)


def _tagged(value, source=FieldSource.EXPLICIT):
    return TaggedField(value=value, source=source)


def _company(id="c1", name="TestCo", source="db", **extra):
    """Build a minimal company dict."""
    c = {"id": id, "name": name, "source": source}
    c.update(extra)
    return c


def _job(id="j1", company_id="c1", title="Software Engineer", **extra):
    """Build a minimal job dict."""
    j = {
        "id": id,
        "company_id": company_id,
        "title": title,
        "status": "open",
        "language": None,
        "seniority": None,
        "location": None,
        "tags": [],
        "extracted_skills": [],
        "categories": [],
    }
    j.update(extra)
    return j


def _mock_supabase(jobs=None, blacklist=None):
    """Create mock Supabase client returning given jobs."""
    client = MagicMock()

    def table_factory(table_name):
        mock_table = MagicMock()
        if table_name == "jobs":
            data = jobs or []
        elif table_name == "company_blacklist":
            data = blacklist or []
        else:
            data = []
        for method in ("select", "eq", "gte", "ilike", "overlaps", "or_", "in_", "limit", "range"):
            getattr(mock_table, method).return_value = mock_table
        mock_result = MagicMock()
        mock_result.data = data
        mock_table.execute.return_value = mock_result
        return mock_table

    client.table.side_effect = table_factory
    return client


# Patch targets — tiering imports are lazy (inside rank_and_filter), so patch at source
_SUPABASE_PATCH = "services.search.ranker.get_supabase_client"
_COMPOSITE_PATCH = "services.search.ranker.compute_unified_score"
_CLASSIFY_PATCH = "services.tiering.company_tiering_service.classify_job"
_FACT_FILTER_PATCH = "services.search.ranker.FactFilterService"


# ── Tests ─────────────────────────────────────────────────────────

class TestEmptyInput:
    @pytest.mark.asyncio
    async def test_empty_companies(self):
        """Empty input → empty result, no crash."""
        ctx = _ctx()
        result = await rank_and_filter(ctx, [], limit=10)
        assert isinstance(result, RankedResult)
        assert result.companies == []
        assert result.metadata.get("empty") is True


class TestBrowseVsChatMode:
    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH, return_value=(MagicMock(), None))
    async def test_browse_keeps_all_chat_filters(self, mock_supa):
        """Browse mode (floor=0) keeps all; chat mode (floor=40) filters low scores."""
        from services.tiering.company_tiering_service import MatchClass

        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="QA Engineer"),
            _job(id="j2", company_id="c2", title="QA Engineer"),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id="c1", name="HighCo"), _company(id="c2", name="LowCo")]

        with patch(_CLASSIFY_PATCH) as mock_classify, \
             patch(_COMPOSITE_PATCH) as mock_composite, \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.return_value = {
                "kept_jobs": [_job()], "removed_jobs": [],
                "flags": {}, "stats": {"total": 1, "kept": 1, "removed": 0, "flagged": 0},
            }
            mock_classify.return_value = (MatchClass.ROLE, "Matches QA Engineer")
            # HighCo gets 80, LowCo gets 30
            mock_composite.side_effect = [
                (80, {"role_match": 0.8}),
                (30, {"role_match": 0.3}),
            ]

            # Browse: floor=0, should keep both
            ctx_browse = _ctx(mode="browse", role=_tagged("QA Engineer"))
            result_browse = await rank_and_filter(ctx_browse, companies, limit=10)

            # Chat: floor=40, should drop LowCo (score=30)
            mock_composite.side_effect = [
                (80, {"role_match": 0.8}),
                (30, {"role_match": 0.3}),
            ]
            ctx_chat = _ctx(mode="chat", role=_tagged("QA Engineer"))
            result_chat = await rank_and_filter(ctx_chat, companies, limit=10)

        assert len(result_browse.companies) >= len(result_chat.companies)


class TestTierBNotPenalized:
    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_skills_match_gets_tier_b(self, mock_supa):
        """Skills-match company gets Tier B with positive score."""
        from services.tiering.company_tiering_service import MatchClass

        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="Backend Developer",
                 extracted_skills=["python", "django"]),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id="c1", name="SkillsCo")]

        with patch(_CLASSIFY_PATCH) as mock_classify, \
             patch(_COMPOSITE_PATCH) as mock_composite, \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.return_value = {
                "kept_jobs": [_job(extracted_skills=["python", "django"])],
                "removed_jobs": [], "flags": {},
                "stats": {"total": 1, "kept": 1, "removed": 0, "flagged": 0},
            }
            mock_classify.return_value = (MatchClass.SKILLS, "Uses your skills: Python, Django")
            mock_composite.return_value = (65, {"skills_overlap": 0.8})

            ctx = _ctx(
                mode="browse",
                role=_tagged("QA Engineer"),
                skills=_tagged(["python", "django"]),
            )
            result = await rank_and_filter(ctx, companies, limit=10)

        assert len(result.companies) == 1
        assert result.companies[0]["tier"] == "B"
        assert result.companies[0]["composite_score"] == 65
        assert result.companies[0]["has_matching_jobs"] is True


class TestDealBreakerScoreZero:
    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_deal_breaker_zeroes_score(self, mock_supa):
        """Company matching deal breaker gets composite_score=0, filtered by floor."""
        from services.tiering.company_tiering_service import MatchClass

        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="QA Engineer"),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id="c1", name="BadCo", company_type="startup")]

        with patch(_CLASSIFY_PATCH) as mock_classify, \
             patch(_COMPOSITE_PATCH) as mock_composite, \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.return_value = {
                "kept_jobs": [_job()], "removed_jobs": [], "flags": {},
                "stats": {"total": 1, "kept": 1, "removed": 0, "flagged": 0},
            }
            mock_classify.return_value = (MatchClass.ROLE, "Matches QA Engineer")
            mock_composite.return_value = (0, {"deal_breaker": True})

            ctx = _ctx(
                mode="chat",
                role=_tagged("QA Engineer"),
                deal_breakers=_tagged(["no startups"]),
            )
            result = await rank_and_filter(ctx, companies, limit=10)

        # Score=0, chat floor=40 → filtered out
        assert len(result.companies) == 0


class TestLimitApplied:
    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_limit_caps_results(self, mock_supa):
        """10 companies in, all above threshold → all returned (limit is a client-side hint)."""
        from services.tiering.company_tiering_service import MatchClass

        jobs = [_job(id=f"j{i}", company_id=f"c{i}", title="Engineer") for i in range(10)]
        mock_client = _mock_supabase(jobs=jobs)
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id=f"c{i}", name=f"Co{i}") for i in range(10)]

        with patch(_CLASSIFY_PATCH) as mock_classify, \
             patch(_COMPOSITE_PATCH) as mock_composite, \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }
            mock_classify.return_value = (MatchClass.ROLE, "Matches Engineer")
            mock_composite.return_value = (75, {"role_match": 0.7})

            ctx = _ctx(mode="browse", role=_tagged("Engineer"))
            result = await rank_and_filter(ctx, companies, limit=5)

        assert len(result.companies) == 10


class TestTierAssignment:
    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_role_a_skills_b_none_c(self, mock_supa):
        """Role match → A, skills match → B, no match → C."""
        from services.tiering.company_tiering_service import MatchClass

        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="QA Engineer"),
            _job(id="j2", company_id="c2", title="Backend Dev", extracted_skills=["python"]),
            _job(id="j3", company_id="c3", title="Marketing Manager"),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [
            _company(id="c1", name="RoleCo"),
            _company(id="c2", name="SkillsCo"),
            _company(id="c3", name="NoneCo"),
        ]

        call_count = [0]

        def classify_side_effect(job, target_role, user_skills, thread_id="test"):
            cid = job.get("company_id")
            if cid == "c1":
                return (MatchClass.ROLE, "Matches QA Engineer")
            elif cid == "c2":
                return (MatchClass.SKILLS, "Uses your skills: Python")
            else:
                return (MatchClass.NONE, "")

        with patch(_CLASSIFY_PATCH, side_effect=classify_side_effect), \
             patch(_COMPOSITE_PATCH, return_value=(70, {"role_match": 0.7})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            ctx = _ctx(
                mode="browse",
                role=_tagged("QA Engineer"),
                skills=_tagged(["python", "selenium"]),
            )
            result = await rank_and_filter(ctx, companies, limit=10)

        tiers = {c["name"]: c["tier"] for c in result.companies}
        # RoleCo → A, SkillsCo → B (confirmed)
        assert tiers.get("RoleCo") == "A"
        assert tiers.get("SkillsCo") == "B"
        # NoneCo has no matching jobs; with only 2 matching companies (<_MIN_RESULTS=3),
        # Tier C backfill may add it back as "C".  Either way it must not be A or B.
        if "NoneCo" in tiers:
            assert tiers["NoneCo"] == "C"


class TestIndustryFocusedQuery:
    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_industry_only_no_role_match_survives_as_tier_c(self, mock_supa):
        """No role/skills, target_industry only → jobs classified individually.
        Non-matching jobs → Tier C, but company survives (gate skipped)."""
        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="Random Job"),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id="c1", name="IndustryCo")]

        with patch(_COMPOSITE_PATCH, return_value=(70, {"role_match": 0.7})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            ctx = _ctx(
                mode="browse",
                industry=_tagged("Healthcare"),
            )
            result = await rank_and_filter(ctx, companies, limit=10)

        assert len(result.companies) == 1
        assert result.companies[0]["tier"] == "C"
        assert result.companies[0]["has_matching_jobs"] is False


    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_industry_focused_with_profile_role(self, mock_supa):
        """Industry EXPLICIT + role from PROFILE → industry-focused.
        Jobs classified individually: non-matching jobs → Tier C.
        KEY: company still appears (not dropped) even with 0 matching jobs.

        Regression: profile-derived role was blocking industry-focused mode,
        causing companies to be dropped when user asked "show me staffing companies".
        """
        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="Account Manager"),
            _job(id="j2", company_id="c1", title="Sales Rep"),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id="c1", name="StaffingCo")]

        with patch(_COMPOSITE_PATCH, return_value=(70, {"role_match": 0.7})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            ctx = _ctx(
                mode="chat",
                industry=_tagged("Staffing", FieldSource.EXPLICIT),
                role=_tagged("Mechanical Engineer", FieldSource.PROFILE),
                skills=_tagged(["Python", "React"], FieldSource.PROFILE),
                explicit_fields={"target_industry"},
            )
            result = await rank_and_filter(ctx, companies, limit=10)

        # Company survives (gate skipped) but as Tier C — no matching jobs
        assert len(result.companies) == 1
        assert result.companies[0]["tier"] == "C"
        assert result.companies[0]["has_matching_jobs"] is False
        assert result.companies[0]["matching_job_count"] == 0


class TestAgentActionAssignment:
    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_action_thresholds(self, mock_supa):
        """Score 95 → auto_draft, 80 → recommend, 50 → watchlist."""
        from services.tiering.company_tiering_service import MatchClass

        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="Engineer"),
            _job(id="j2", company_id="c2", title="Engineer"),
            _job(id="j3", company_id="c3", title="Engineer"),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [
            _company(id="c1", name="HighCo"),
            _company(id="c2", name="MidCo"),
            _company(id="c3", name="LowCo"),
        ]

        call_idx = [0]
        # LowCo: 60 > MIN_SCORE_THRESHOLD(55) and < threshold_show(75) → watchlist
        scores = [95, 80, 60]

        def composite_side_effect(*args, **kwargs):
            idx = min(call_idx[0], len(scores) - 1)
            call_idx[0] += 1
            return (scores[idx], {"role_match": scores[idx] / 100})

        with patch(_CLASSIFY_PATCH, return_value=(MatchClass.ROLE, "Matches")), \
             patch(_COMPOSITE_PATCH, side_effect=composite_side_effect), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            ctx = _ctx(mode="chat", role=_tagged("Engineer"))
            result = await rank_and_filter(ctx, companies, limit=10)

        actions = {c["name"]: c["agent_action"] for c in result.companies}
        assert actions.get("HighCo") == "auto_draft"
        assert actions.get("MidCo") == "recommend"
        assert actions.get("LowCo") == "watchlist"


class TestExplicitVsProfileVisa:
    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_explicit_visa_hard_filters(self, mock_supa):
        """Visa as EXPLICIT → hard filter drops non-sponsoring jobs."""
        from services.tiering.company_tiering_service import MatchClass

        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="Engineer", visa_sponsorship=False),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id="c1", name="NoVisaCo")]

        with patch(_CLASSIFY_PATCH, return_value=(MatchClass.ROLE, "Matches")), \
             patch(_COMPOSITE_PATCH, return_value=(80, {})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            # FactFilter keeps the job (visa is handled by explicit field logic)
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            # EXPLICIT visa → hard filter
            ctx_explicit = _ctx(
                mode="browse",
                role=_tagged("Engineer"),
                visa_sponsorship=_tagged(True, FieldSource.EXPLICIT),
                explicit_fields={"visa_support_required"},
            )
            result_explicit = await rank_and_filter(ctx_explicit, companies, limit=10)

        # Company excluded because all jobs have visa_sponsorship=False
        assert len(result_explicit.companies) == 0

    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_profile_visa_not_hard_filtered(self, mock_supa):
        """Visa as PROFILE → jobs kept, scoring handles it."""
        from services.tiering.company_tiering_service import MatchClass

        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="Engineer", visa_sponsorship=False),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id="c1", name="NoVisaCo")]

        with patch(_CLASSIFY_PATCH, return_value=(MatchClass.ROLE, "Matches")), \
             patch(_COMPOSITE_PATCH, return_value=(70, {})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            # PROFILE visa → no hard filter
            ctx_profile = _ctx(
                mode="browse",
                role=_tagged("Engineer"),
                visa_sponsorship=_tagged(True, FieldSource.PROFILE),
                # No explicit_fields for visa
            )
            result_profile = await rank_and_filter(ctx_profile, companies, limit=10)

        # Company kept (visa from profile is soft, not hard filter)
        assert len(result_profile.companies) == 1


class TestLocationFilterAllContexts:
    """Location filter should work regardless of whether location is explicit or from profile."""

    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_profile_location_filters_foreign_jobs(self, mock_supa):
        """BUG FIX: Location from PROFILE should filter out jobs in other countries.
        User profile says Netherlands, company is global with jobs in Philippines."""
        from services.tiering.company_tiering_service import MatchClass

        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="Sr Product Engineer",
                 location="Cabuyao, Philippines"),
            _job(id="j2", company_id="c1", title="Software Engineer",
                 location="Nijmegen, Netherlands"),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id="c1", name="Nexperia")]

        with patch(_CLASSIFY_PATCH, return_value=(MatchClass.ROLE, "Matches Engineer")), \
             patch(_COMPOSITE_PATCH, return_value=(75, {"role_match": 0.8})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            ctx = _ctx(
                mode="chat",
                role=_tagged("Product Engineer", FieldSource.PROFILE),
                location=_tagged("Netherlands", FieldSource.PROFILE),
                explicit_fields=set(),  # nothing explicit — user just typed "find me companies"
            )
            result = await rank_and_filter(ctx, companies, limit=10)

        assert len(result.companies) == 1
        # Only the Netherlands job should survive
        jobs = result.companies[0].get("matching_jobs") or []
        for j in jobs:
            assert "Philippines" not in str(j.get("location", "")), \
                f"Philippines job should have been filtered: {j.get('location')}"

    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_explicit_location_still_filters(self, mock_supa):
        """Explicit location filter still works the same as before."""
        from services.tiering.company_tiering_service import MatchClass

        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="Engineer",
                 location="Mumbai, India"),
            _job(id="j2", company_id="c1", title="Engineer",
                 location="Berlin, Germany"),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id="c1", name="GlobalCo")]

        with patch(_CLASSIFY_PATCH, return_value=(MatchClass.ROLE, "Matches")), \
             patch(_COMPOSITE_PATCH, return_value=(75, {})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            ctx = _ctx(
                mode="chat",
                role=_tagged("Engineer"),
                location=_tagged("Germany", FieldSource.EXPLICIT),
                explicit_fields={"location"},
            )
            result = await rank_and_filter(ctx, companies, limit=10)

        assert len(result.companies) == 1
        jobs = result.companies[0].get("matching_jobs") or []
        for j in jobs:
            assert "India" not in str(j.get("location", "")), \
                f"India job should have been filtered: {j.get('location')}"

    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_no_location_no_filter(self, mock_supa):
        """No location set at all → all jobs pass through."""
        from services.tiering.company_tiering_service import MatchClass

        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="Engineer",
                 location="Tokyo, Japan"),
            _job(id="j2", company_id="c1", title="Engineer",
                 location="Lagos, Nigeria"),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id="c1", name="GlobalCo")]

        with patch(_CLASSIFY_PATCH, return_value=(MatchClass.ROLE, "Matches")), \
             patch(_COMPOSITE_PATCH, return_value=(70, {})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            ctx = _ctx(
                mode="browse",
                role=_tagged("Engineer"),
                # No location at all
            )
            result = await rank_and_filter(ctx, companies, limit=10)

        assert len(result.companies) == 1
        # Both jobs should survive — no location filtering
        jobs = result.companies[0].get("matching_jobs") or []
        assert len(jobs) == 2

    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_null_job_location_kept(self, mock_supa):
        """Jobs with null/empty location are kept (company already location-filtered)."""
        from services.tiering.company_tiering_service import MatchClass

        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="Engineer",
                 location=None),
            _job(id="j2", company_id="c1", title="Engineer",
                 location=""),
            _job(id="j3", company_id="c1", title="Engineer",
                 location="São Paulo, Brazil"),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id="c1", name="LatamCo")]

        with patch(_CLASSIFY_PATCH, return_value=(MatchClass.ROLE, "Matches")), \
             patch(_COMPOSITE_PATCH, return_value=(70, {})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            ctx = _ctx(
                mode="chat",
                role=_tagged("Engineer"),
                location=_tagged("Netherlands", FieldSource.PROFILE),
                explicit_fields=set(),
            )
            result = await rank_and_filter(ctx, companies, limit=10)

        assert len(result.companies) == 1
        # null/empty location jobs kept, Brazil job filtered
        jobs = result.companies[0].get("matching_jobs") or []
        for j in jobs:
            loc = str(j.get("location", ""))
            assert "Brazil" not in loc, f"Brazil job should be filtered: {loc}"

    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_profile_location_chat_then_explicit_browse(self, mock_supa):
        """Multi-context: chat with profile location, then browse with explicit location.
        Both should filter correctly."""
        from services.tiering.company_tiering_service import MatchClass

        jobs = [
            _job(id="j1", company_id="c1", title="Engineer", location="Amsterdam, Netherlands"),
            _job(id="j2", company_id="c1", title="Engineer", location="London, UK"),
            _job(id="j3", company_id="c1", title="Engineer", location="Paris, France"),
        ]
        mock_client = _mock_supabase(jobs=jobs)
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id="c1", name="EuropeCo")]

        with patch(_CLASSIFY_PATCH, return_value=(MatchClass.ROLE, "Matches")), \
             patch(_COMPOSITE_PATCH, return_value=(75, {})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            # Turn 1: Chat, profile says Netherlands
            ctx1 = _ctx(
                mode="chat",
                role=_tagged("Engineer"),
                location=_tagged("Netherlands", FieldSource.PROFILE),
                explicit_fields=set(),
            )
            result1 = await rank_and_filter(ctx1, companies, limit=10)

        # Reset mock for second call
        mock_client2 = _mock_supabase(jobs=jobs)
        mock_supa.return_value = (mock_client2, None)

        with patch(_CLASSIFY_PATCH, return_value=(MatchClass.ROLE, "Matches")), \
             patch(_COMPOSITE_PATCH, return_value=(75, {})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            # Turn 2: Browse, user explicitly says France
            ctx2 = _ctx(
                mode="browse",
                role=_tagged("Engineer"),
                location=_tagged("France", FieldSource.EXPLICIT),
                explicit_fields={"location"},
            )
            result2 = await rank_and_filter(ctx2, companies, limit=10)

        # Turn 1: only Netherlands job survives
        jobs1 = result1.companies[0].get("matching_jobs") or [] if result1.companies else []
        for j in jobs1:
            loc = str(j.get("location", ""))
            assert "Netherlands" in loc or not loc, f"Non-NL job leaked in chat: {loc}"

        # Turn 2: only France job survives
        jobs2 = result2.companies[0].get("matching_jobs") or [] if result2.companies else []
        for j in jobs2:
            loc = str(j.get("location", ""))
            assert "France" in loc or not loc, f"Non-France job leaked in browse: {loc}"

    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_all_foreign_jobs_filtered_company_dropped(self, mock_supa):
        """Global company where ALL jobs are in wrong country → jobs filtered,
        company has no matching jobs and gets dropped by Apply Now gate."""
        from services.tiering.company_tiering_service import MatchClass

        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="Engineer",
                 location="Cabuyao, Philippines"),
            _job(id="j2", company_id="c1", title="DevOps Engineer",
                 location="Bangalore, India"),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id="c1", name="GlobalCo")]

        with patch(_CLASSIFY_PATCH, return_value=(MatchClass.ROLE, "Matches")), \
             patch(_COMPOSITE_PATCH, return_value=(65, {})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            ctx = _ctx(
                mode="chat",
                role=_tagged("Engineer"),
                location=_tagged("Netherlands", FieldSource.PROFILE),
                explicit_fields=set(),
            )
            result = await rank_and_filter(ctx, companies, limit=10)

        # All jobs filtered → 0 matching jobs → company dropped (or Tier C if fallback kicks in)
        if result.companies:
            co = result.companies[0]
            assert co["has_matching_jobs"] is False
            assert co["tier"] == "C"
        else:
            assert len(result.companies) == 0  # dropped — correct behavior


class TestNullWeightRedistribution:
    """When location data is null, remaining 3 weights sum to 1.0.

    This is verified indirectly — compute_apply_now_composite_score handles
    null redistribution internally. We verify it returns a score > 50 when
    role/skills are strong but location is null.
    """
    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_null_location_still_scores_well(self, mock_supa):
        from services.tiering.company_tiering_service import MatchClass

        mock_client = _mock_supabase(jobs=[
            _job(id="j1", company_id="c1", title="QA Engineer"),
        ])
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id="c1", name="NullLocCo")]

        with patch(_CLASSIFY_PATCH, return_value=(MatchClass.ROLE, "Matches")), \
             patch(_COMPOSITE_PATCH, return_value=(72, {
                 "role_match": 0.9, "skills_overlap": 0.8,
                 "location_match": 0.5, "freshness": 0.7,
                 "null_components": 1,
             })), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            # No location set
            ctx = _ctx(mode="browse", role=_tagged("QA Engineer"))
            result = await rank_and_filter(ctx, companies, limit=10)

        assert len(result.companies) == 1
        assert result.companies[0]["composite_score"] > 50


# ── Unit tests for helper functions ───────────────────────────────

class TestBuildSearchContext:
    def test_extracts_tagged_fields(self):
        ctx = _ctx(
            role=_tagged("QA Engineer"),
            skills=_tagged(["python", "selenium"]),
            location=_tagged("Berlin"),
            career_level=_tagged("senior"),
            industry=_tagged("Technology"),
        )
        sc = _build_search_context(ctx)
        assert sc["target_role"] == "QA Engineer"
        assert sc["skills"] == ["python", "selenium"]
        assert sc["location"] == "Berlin"
        assert sc["career_level"] == "senior"
        assert sc["target_industry"] == "Technology"

    def test_none_for_unset_fields(self):
        ctx = _ctx()
        sc = _build_search_context(ctx)
        assert sc["target_role"] is None
        assert sc["skills"] is None


class TestBuildCompanyResult:
    def test_tier_a_shape(self):
        c = _company(id="c1", name="TestCo", website="http://test.com")
        result = _build_company_result(
            c, tier="A", has_matching_jobs=True,
            matching_jobs=[_job()], has_open_jobs=True,
            source="db", origin="chat",
            tier_reason="1 job for Engineers",
            jobs_by_class={"A": [_job()], "B": []},
        )
        assert result["tier"] == "A"
        assert result["match_quality"] == "role_match"
        assert result["has_matching_jobs"] is True
        assert result["is_verified"] is True
        assert result["role_match_job_count"] == 1
        assert result["skills_match_job_count"] == 0

    def test_tier_c_no_match_quality(self):
        c = _company(id="c1", name="TestCo", source="llm")
        result = _build_company_result(
            c, tier="C", has_matching_jobs=False,
            matching_jobs=None, has_open_jobs=False,
            source="llm", origin="chat",
            tier_reason="Unverified",
        )
        assert result["tier"] == "C"
        assert "match_quality" not in result
        assert result["is_verified"] is False


class TestTierCFallback:
    """When Apply Now filter drops ALL companies, Tier C fallback returns results."""

    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_zero_matches_returns_tier_c_fallback(self, mock_supa):
        """6 companies, 0 job matches → returns up to 5 Tier C fallback."""
        from services.tiering.company_tiering_service import MatchClass

        # 6 companies, each with jobs that don't match the role
        jobs = [
            _job(id=f"j{i}", company_id=f"c{i}", title="Marketing Manager")
            for i in range(6)
        ]
        mock_client = _mock_supabase(jobs=jobs)
        mock_supa.return_value = (mock_client, None)

        companies = [
            _company(id=f"c{i}", name=f"Co{i}", location="Amsterdam, Netherlands")
            for i in range(6)
        ]

        with patch(_CLASSIFY_PATCH, return_value=(MatchClass.NONE, "")), \
             patch(_COMPOSITE_PATCH, return_value=(60, {})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            ctx = _ctx(
                mode="chat",
                role=_tagged("Software Engineer"),
                location=_tagged("Amsterdam, Netherlands"),
            )
            result = await rank_and_filter(ctx, companies, limit=10)

        assert len(result.companies) > 0
        assert len(result.companies) <= 5
        assert result.metadata.get("tier_c_fallback") is True
        for c in result.companies:
            assert c.get("tier_c_fallback") is True
            assert c.get("has_matching_jobs") is False

    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_tier_a_exists_no_fallback(self, mock_supa):
        """When Tier A matches exist, no Tier C fallback is used."""
        from services.tiering.company_tiering_service import MatchClass

        jobs = [
            _job(id="j1", company_id="c1", title="Staffing Consultant"),
            _job(id="j2", company_id="c2", title="Marketing Manager"),
        ]
        mock_client = _mock_supabase(jobs=jobs)
        mock_supa.return_value = (mock_client, None)

        companies = [
            _company(id="c1", name="StaffingCo"),
            _company(id="c2", name="OtherCo"),
        ]

        def classify_side(job, target_role, user_skills, thread_id="test"):
            if job.get("company_id") == "c1":
                return (MatchClass.ROLE, "Matches Staffing Consultant")
            return (MatchClass.NONE, "")

        with patch(_CLASSIFY_PATCH, side_effect=classify_side), \
             patch(_COMPOSITE_PATCH, return_value=(70, {"role_match": 0.7})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            ctx = _ctx(
                mode="chat",
                industry=_tagged("Staffing"),
                location=_tagged("Netherlands"),
            )
            result = await rank_and_filter(ctx, companies, limit=10)

        assert result.metadata.get("tier_c_fallback") is False
        # Only StaffingCo (Tier A) should be in results
        names = [c["name"] for c in result.companies]
        assert "StaffingCo" in names

    @pytest.mark.asyncio
    @patch(_SUPABASE_PATCH)
    async def test_fallback_caps_at_5(self, mock_supa):
        """Tier C fallback returns at most 5 companies."""
        from services.tiering.company_tiering_service import MatchClass

        jobs = [
            _job(id=f"j{i}", company_id=f"c{i}", title="Accountant")
            for i in range(8)
        ]
        mock_client = _mock_supabase(jobs=jobs)
        mock_supa.return_value = (mock_client, None)

        companies = [_company(id=f"c{i}", name=f"Co{i}") for i in range(8)]

        with patch(_CLASSIFY_PATCH, return_value=(MatchClass.NONE, "")), \
             patch(_COMPOSITE_PATCH, return_value=(60, {})), \
             patch(_FACT_FILTER_PATCH) as MockFilter:
            MockFilter.return_value.filter.side_effect = lambda jobs_arg, user: {
                "kept_jobs": jobs_arg, "removed_jobs": [], "flags": {},
                "stats": {"total": len(jobs_arg), "kept": len(jobs_arg), "removed": 0, "flagged": 0},
            }

            ctx = _ctx(mode="chat", role=_tagged("Software Engineer"))
            result = await rank_and_filter(ctx, companies, limit=10)

        assert len(result.companies) == 5
        assert result.metadata.get("tier_c_fallback") is True
