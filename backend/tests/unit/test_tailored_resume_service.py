import pytest

from services.engage.tailored_resume_service import TailoredResumeService, _resume_cache

# ---------------------------------------------------------------------------
# CV quality fixes (Sprint: fix+improve CV parser data quality)
# ---------------------------------------------------------------------------


class TestResolveFullName:
    """_resolve_full_name must handle pipe-artifact names from two-column PDFs."""

    def setup_method(self):
        self.svc = TailoredResumeService()

    def _p(self, name="", raw=""):
        return {"resume_full_name": name, "raw_cv_text": raw}

    def test_clean_two_word_name_returned_directly(self):
        assert self.svc._resolve_full_name(self._p("Jane Doe")) == "Jane Doe"

    def test_pipe_only_name_not_returned(self):
        # "| |" has no alphabetic words — should not be used as a name
        result = self.svc._resolve_full_name(self._p("| |"))
        assert result != "| |"

    def test_pipe_only_name_falls_back_to_candidate(self):
        # No raw_cv_text to scan — must fall back to "Candidate"
        result = self.svc._resolve_full_name(self._p("| |", raw=""))
        assert result == "Candidate"

    def test_pipe_separated_name_in_raw_cv_extracted(self):
        # Two-column PDF: "Ritesh | Kumar" → should extract "Ritesh Kumar"
        result = self.svc._resolve_full_name(self._p(
            name="| |",
            raw="Ritesh | Kumar\nSr.AI/ML Engineer\nNoida, India",
        ))
        assert "Ritesh" in result
        assert "Kumar" in result

    def test_single_stored_first_name_returned_without_scanning(self):
        # Single clean word → return it directly; do NOT scan raw_cv_text
        # (scanning for upgrades caused false positives like education lines)
        result = self.svc._resolve_full_name(self._p(
            name="Ritesh",
            raw="Ritesh Kumar Singh\nSr.AI/ML Engineer",
        ))
        assert result == "Ritesh"

    def test_single_stored_name_returned_as_is(self):
        # Single first name → shown as-is per user requirement
        result = self.svc._resolve_full_name(self._p(
            name="Jane",
            raw="Jane Doe\nSoftware Engineer",
        ))
        assert result == "Jane"

    def test_invalid_stored_name_triggers_raw_scan(self):
        # "Ritesh || Engineer" has a pipe → stored is invalid → scan raw_cv_text
        # Pass 1 finds "Ritesh Kumar" (both words alpha, "Kumar" not in blocklist)
        result = self.svc._resolve_full_name(self._p(
            name="Ritesh || Engineer",
            raw="Ritesh Kumar\nML Engineer",
        ))
        assert result == "Ritesh Kumar"

    def test_section_header_lines_not_used_as_name(self):
        result = self.svc._resolve_full_name(self._p(
            name="| |",
            raw="Summary of Experience\nJane Doe\nEngineer",
        ))
        assert result == "Jane Doe"

    def test_fallback_to_candidate_when_no_clean_line_found(self):
        result = self.svc._resolve_full_name(self._p(
            name="| |",
            raw="| | Sr.AI/ML Engineer\n| Noida | India",
        ))
        assert result == "Candidate"

    def test_role_title_stored_as_name_returns_candidate(self):
        # CV parser sometimes stores the job title as the name ("Sr.AI/ML Engineer").
        # "Sr.AI/ML" has "/" → stored is invalid → scan raw_cv_text.
        # "Engineer" is in blocklist, and location "Noida, U.P." has a comma so
        # it fails the all-alpha word check → nothing valid found → "Candidate".
        result = self.svc._resolve_full_name(self._p(
            name="Sr.AI/ML Engineer",
            raw="Sr.AI/ML Engineer\nNoida, U.P.",
        ))
        assert result == "Candidate"

    def test_education_line_not_used_as_name(self):
        # "Bachelor of Technology" → "Technology" is in blocklist → skipped
        result = self.svc._resolve_full_name(self._p(
            name="| |",
            raw="Bachelor of Technology\nInformation Technology",
        ))
        assert result == "Candidate"

    def test_empty_profile_returns_candidate(self):
        assert self.svc._resolve_full_name({}) == "Candidate"


class TestFormatDateRange:
    """_format_date_range must strip [PHONE] placeholders from startYear/endYear."""

    def setup_method(self):
        self.svc = TailoredResumeService()

    def test_phone_in_start_year_removed(self):
        # [PHONE] stripped; "Present" alone with no start year is omitted (meaningless without context)
        result = self.svc._format_date_range({"startYear": "[PHONE]", "endYear": "Present"})
        assert "[PHONE]" not in result
        assert result == ""

    def test_phone_in_end_year_removed(self):
        result = self.svc._format_date_range({"startYear": "2019", "endYear": "[PHONE]"})
        assert "[PHONE]" not in result
        assert result == "2019"

    def test_both_phone_returns_empty(self):
        result = self.svc._format_date_range({"startYear": "[PHONE]", "endYear": "[PHONE]"})
        assert result == ""

    def test_valid_year_range_unchanged(self):
        result = self.svc._format_date_range({"startYear": "2018", "endYear": "2023"})
        assert result == "2018 – 2023"

    def test_present_preserved(self):
        result = self.svc._format_date_range({"startYear": "2021", "endYear": "Present"})
        assert result == "2021 – Present"

    def test_other_placeholder_removed(self):
        # [EMAIL] in startYear stripped; endYear 2022 is a real year so shown alone
        result = self.svc._format_date_range({"startYear": "[EMAIL]", "endYear": "2022"})
        assert "[EMAIL]" not in result
        assert result == "2022"

    def test_present_only_without_start_returns_empty(self):
        # "Present" alone with no start year is meaningless — omit
        result = self.svc._format_date_range({"startYear": "[PHONE]", "endYear": "Present"})
        assert result == ""

    def test_missing_years_return_empty(self):
        result = self.svc._format_date_range({})
        assert result == ""


class TestSkillsHtml:
    """_skills_html must produce Core Skills / Additional Skills labeled sections."""

    def setup_method(self):
        self.svc = TailoredResumeService()

    def test_core_skills_section_present(self):
        html = self.svc._skills_html(["Python", "FastAPI"], ["Python", "FastAPI", "SQL"])
        assert "Core Skills" in html

    def test_supporting_skills_section_present(self):
        html = self.svc._skills_html(["Python"], ["Python", "SQL", "Docker"])
        assert "Additional Skills" in html

    def test_highlighted_skills_get_chip_highlighted_class(self):
        html = self.svc._skills_html(["Python"], ["Python", "SQL"])
        assert 'chip-highlighted' in html

    def test_supporting_skills_not_in_core_section(self):
        html = self.svc._skills_html(["Python"], ["Python", "SQL"])
        # SQL is supporting — it should appear after the supporting label
        core_pos = html.find("Core Skills")
        supporting_pos = html.find("Additional Skills")
        sql_pos = html.find("SQL")
        assert core_pos < supporting_pos < sql_pos

    def test_no_double_chips_wrapper(self):
        html = self.svc._skills_html(["Python"], ["Python", "SQL"])
        # Should not wrap everything in an extra <div class="chips">
        assert html.strip().startswith('<p class="skills-label">')

    def test_empty_skills_returns_fallback(self):
        html = self.svc._skills_html([], [])
        assert "No skills available" in html

    def test_all_highlighted_no_supporting_section(self):
        html = self.svc._skills_html(["Python", "SQL"], ["Python", "SQL"])
        assert "Core Skills" in html
        assert "Additional Skills" not in html


class TestExperienceHtml:
    """_experience_html must render list descriptions as bullets and strip [PHONE] from dates."""

    def setup_method(self):
        self.svc = TailoredResumeService()

    def _single_exp(self, **kwargs):
        base = {
            "company": "Acme Corp",
            "role": "Engineer",
            "startYear": "2020",
            "endYear": "Present",
            "description": ["Built APIs", "Reduced latency by 40%"],
        }
        base.update(kwargs)
        return [base]

    def test_list_description_renders_as_multiple_bullets(self):
        html = self.svc._experience_html(self._single_exp(
            description=["Led migration to AWS", "Reduced costs by 30%", "Managed team of 5"]
        ))
        assert html.count("<li>") == 3

    def test_string_description_renders_as_bullet(self):
        html = self.svc._experience_html(self._single_exp(description="Built APIs and reduced latency"))
        assert "<li>" in html

    def test_phone_in_start_year_not_in_output(self):
        html = self.svc._experience_html(self._single_exp(startYear="[PHONE]"))
        assert "[PHONE]" not in html

    def test_phone_in_end_year_not_in_output(self):
        html = self.svc._experience_html(self._single_exp(endYear="[PHONE]"))
        assert "[PHONE]" not in html

    def test_both_valid_years_appear_in_output(self):
        html = self.svc._experience_html(self._single_exp(startYear="2019", endYear="2022"))
        assert "2019" in html
        assert "2022" in html

    def test_empty_description_renders_no_bullets(self):
        html = self.svc._experience_html(self._single_exp(description=[]))
        assert "<li>" not in html


class TestRankExperience:
    """_rank_experience must apply 1.5x recency weighting to current roles."""

    def setup_method(self):
        self.svc = TailoredResumeService()

    def _profile(self, experiences):
        return {"resume_work_experience": experiences}

    def _job(self, title="Python Engineer", requirements="Python engineering"):
        return {"title": title, "description": requirements, "requirements": requirements}

    def test_current_role_ranked_above_older_equal_relevance(self):
        # Both roles have identical text — current one must win via 1.5x
        profile = self._profile([
            {"company": "Old Co", "role": "Python Engineer", "endYear": "2015",
             "description": ["Python engineering work"]},
            {"company": "New Co", "role": "Python Engineer", "endYear": "Present",
             "description": ["Python engineering work"]},
        ])
        ranked = self.svc._rank_experience(profile, self._job())
        assert ranked[0]["company"] == "New Co"

    def test_weighted_score_is_15x_overlap_for_present(self):
        profile = self._profile([
            {"company": "Co", "role": "Python Engineer", "endYear": "Present",
             "description": ["Python engineering"]},
        ])
        ranked = self.svc._rank_experience(profile, self._job())
        assert ranked[0]["_weighted_score"] == ranked[0]["_overlap_score"] * 1.5

    def test_non_current_role_weighted_score_equals_overlap(self):
        profile = self._profile([
            {"company": "Co", "role": "Python Engineer", "endYear": "2020",
             "description": ["Python engineering"]},
        ])
        ranked = self.svc._rank_experience(profile, self._job())
        assert ranked[0]["_weighted_score"] == float(ranked[0]["_overlap_score"])

    def test_current_keyword_treated_as_present(self):
        profile = self._profile([
            {"company": "Old Co", "role": "Python Engineer", "endYear": "2010",
             "description": ["Python engineering"]},
            {"company": "New Co", "role": "Python Engineer", "endYear": "Current",
             "description": ["Python engineering"]},
        ])
        ranked = self.svc._rank_experience(profile, self._job())
        assert ranked[0]["company"] == "New Co"

    def test_empty_end_year_treated_as_current(self):
        profile = self._profile([
            {"company": "Old Co", "role": "Python Engineer", "endYear": "2010",
             "description": ["Python engineering"]},
            {"company": "New Co", "role": "Python Engineer", "endYear": "",
             "description": ["Python engineering"]},
        ])
        ranked = self.svc._rank_experience(profile, self._job())
        assert ranked[0]["company"] == "New Co"

    def test_highly_relevant_old_role_beats_less_relevant_current(self):
        # Old role has 3 keyword hits; current role has 1 — old should win despite 1.5x
        profile = self._profile([
            {"company": "Old Co", "role": "Python Engineer Developer", "endYear": "2010",
             "description": ["Python engineer developer work done"]},
            {"company": "New Co", "role": "Designer", "endYear": "Present",
             "description": ["Creative design work"]},
        ])
        job = self._job(title="Python Engineer Developer", requirements="Python engineer developer")
        ranked = self.svc._rank_experience(profile, job)
        assert ranked[0]["company"] == "Old Co"

    def test_roles_with_achievements_boosted_over_equal_roles_without(self):
        # Two old roles with identical text overlap; AchCo has 2 achievements → should rank higher.
        profile = {
            "resume_work_experience": [
                {"company": "NoAchCo", "role": "Python Engineer", "endYear": "2018",
                 "description": ["Python engineering work"]},
                {"company": "AchCo", "role": "Python Engineer", "endYear": "2016",
                 "description": ["Python engineering work"]},
            ],
            "quantified_achievements": [
                {"text": "Grew revenue 40%", "company": "AchCo", "has_metric": True},
                {"text": "Led team of 8", "company": "AchCo", "has_metric": True},
            ],
        }
        ranked = self.svc._rank_experience(
            profile, self._job(title="Python Engineer", requirements="Python engineering")
        )
        assert ranked[0]["company"] == "AchCo"

    def test_achievement_boost_uses_case_insensitive_company_match(self):
        profile = {
            "resume_work_experience": [
                {"company": "Acme Corp", "role": "Engineer", "endYear": "2020",
                 "description": ["Python engineering"]},
            ],
            "quantified_achievements": [
                {"text": "Grew revenue 40%", "company": "acme corp", "has_metric": True},
            ],
        }
        ranked = self.svc._rank_experience(
            profile, self._job(title="Engineer", requirements="Python engineering")
        )
        # Boost should apply even with case mismatch
        assert ranked[0]["_weighted_score"] > ranked[0]["_overlap_score"]

    def test_same_relevance_recent_year_beats_older(self):
        """Two roles with identical text → same weighted_score → most recent wins."""
        profile = self._profile([
            {"company": "Old Co", "role": "Python Engineer", "endYear": "2015",
             "description": ["Python engineering work"]},
            {"company": "New Co", "role": "Python Engineer", "endYear": "2024",
             "description": ["Python engineering work"]},
        ])
        ranked = self.svc._rank_experience(profile, self._job())
        assert ranked[0]["company"] == "New Co"

    def test_same_relevance_present_beats_dated(self):
        """Present role ties on relevance with dated role → Present wins."""
        profile = self._profile([
            {"company": "Old Co", "role": "Python Engineer", "endYear": "2018",
             "description": ["Python engineering"]},
            {"company": "Current Co", "role": "Python Engineer", "endYear": "Present",
             "description": ["Python engineering"]},
        ])
        ranked = self.svc._rank_experience(profile, self._job())
        assert ranked[0]["company"] == "Current Co"

    def test_missing_endyear_sorts_below_dated_role_when_tied(self):
        """Missing endYear (→ 0) sorts below a role with an explicit year when relevance is equal."""
        profile = self._profile([
            {"company": "No Date Co", "role": "Python Engineer", "endYear": None,
             "description": ["Python engineering work"]},
            {"company": "Dated Co", "role": "Python Engineer", "endYear": "2018",
             "description": ["Python engineering work"]},
        ])
        ranked = self.svc._rank_experience(profile, self._job())
        assert ranked[-1]["company"] == "No Date Co"

    def test_sort_year_present_returns_9999(self):
        from services.engage.tailored_resume_service import TailoredResumeService
        svc = TailoredResumeService()
        assert svc._sort_year({"endYear": "Present"}) == 9999
        assert svc._sort_year({"endYear": "Current"}) == 9999
        assert svc._sort_year({"endYear": ""}) == 9999
        assert svc._sort_year({"endYear": None}) == 9999
        assert svc._sort_year({"endYear": "2024"}) == 2024
        assert svc._sort_year({"endYear": "invalid"}) == 0

    def test_achievement_boost_capped_at_three(self):
        profile = {
            "resume_work_experience": [
                {"company": "AchCo", "role": "Engineer", "endYear": "2020",
                 "description": ["Python work"]},
            ],
            "quantified_achievements": [
                {"text": f"achievement {i}", "company": "AchCo", "has_metric": True}
                for i in range(10)  # 10 achievements — boost should cap at 3
            ],
        }
        ranked = self.svc._rank_experience(
            profile, self._job(title="Engineer", requirements="Python")
        )
        overlap = ranked[0]["_overlap_score"]
        weighted = ranked[0]["_weighted_score"]
        # For a non-current role: weighted = float(overlap) + boost (max 3)
        assert weighted <= float(overlap) + 3


def test_skill_overlap_identifies_highlighted_and_missing_skills():
    service = TailoredResumeService()

    highlighted, missing = service._skill_overlap(
        {"resume_skills": ["Python", "FastAPI", "SQL"]},
        {
            "title": "Backend Engineer",
            "requirements": "Python, FastAPI, Kubernetes",
            "tags": ["Python", "Kubernetes"],
        },
    )

    assert highlighted == ["Python", "FastAPI"]
    assert "Kubernetes" in missing


@pytest.mark.asyncio
async def test_generate_tailored_resume_uses_cache_for_same_cv(monkeypatch):
    _resume_cache.clear()
    service = TailoredResumeService()

    class FakeQuery:
        def __init__(self, rows):
            self._rows = rows

        def select(self, _fields):
            return self

        def eq(self, _field, _value):
            return self

        def limit(self, _count):
            return self

        def execute(self):
            return type("Result", (), {"data": self._rows})()

    class FakeClient:
        def table(self, name):
            if name == "user_profiles":
                return FakeQuery(
                    [
                        {
                            "resume_full_name": "Jane Doe",
                            "current_role": "Backend Engineer",
                            "target_role": "Senior Backend Engineer",
                            "working_language_pref": "English",
                            "resume_education": [
                                {"school": "State University", "degree": "BSc", "major": "Computer Science", "startYear": "2016", "endYear": "2020"}
                            ],
                            "resume_work_experience": [
                                {
                                    "company": "PastCo",
                                    "role": "Backend Engineer",
                                    "startYear": "2021",
                                    "endYear": "Present",
                                    "description": "Built Python APIs and improved reliability.",
                                },
                                {
                                    "company": "EarlierCo",
                                    "role": "Software Engineer",
                                    "startYear": "2020",
                                    "endYear": "2021",
                                    "description": "Worked across frontend and backend systems.",
                                },
                            ],
                            "resume_skills": ["Python", "FastAPI", "SQL"],
                            "quantified_achievements": ["Improved API latency by 35%"],
                            "raw_cv_text": "Python FastAPI SQL Improved API latency by 35%",
                            "persona_summary_json": {
                                "persona": {
                                    "elevator_pitch": "Backend engineer who ships reliable APIs."
                                }
                            },
                        }
                    ]
                )
            if name == "companies":
                return FakeQuery(
                    [
                        {
                            "id": "company-1",
                            "name": "Acme",
                            "industry": "Software",
                            "description": "Developer platform company",
                        }
                    ]
                )
            if name == "jobs":
                return FakeQuery(
                    [
                        {
                            "id": "job-1",
                            "company_id": "company-1",
                            "title": "Senior Backend Engineer",
                            "description": "Build APIs with Python and FastAPI.",
                            "requirements": "Python, FastAPI, Kubernetes",
                            "tags": ["Python", "Kubernetes"],
                        }
                    ]
                )
            raise AssertionError(f"Unexpected table {name}")

    call_count = {"llm": 0}

    class FakeResponse:
        content = "Tailored backend engineer summary."

    async def _ainvoke(_prompt: str):
        call_count["llm"] += 1
        return FakeResponse()

    class FakeManager:
        supabase = FakeClient()

    monkeypatch.setattr(
        "services.engage.tailored_resume_service.db_auth_manager",
        FakeManager(),
    )
    monkeypatch.setattr("services.engage.tailored_resume_service.llm.ainvoke", _ainvoke)

    first = await service.generate_tailored_resume(
        user_id="user-1",
        company_id="company-1",
        job_id="job-1",
    )
    second = await service.generate_tailored_resume(
        user_id="user-1",
        company_id="company-1",
        job_id="job-1",
    )

    assert first["from_cache"] is False
    assert second["from_cache"] is True
    assert second["match_score"] >= 28
    assert "Tailored backend engineer summary." in second["rendered_html"]
    # 3 LLM calls on first generation: _enhance_achievements + _rewrite_bullets + summary; 0 on cache hit
    assert call_count["llm"] == 3


@pytest.mark.asyncio
async def test_generate_tailored_resume_invalidates_cache_when_cv_changes(monkeypatch):
    _resume_cache.clear()
    service = TailoredResumeService()

    state = {"raw_cv_text": "Version one CV", "summary": "Summary one."}

    class FakeQuery:
        def __init__(self, rows_fn):
            self._rows_fn = rows_fn

        def select(self, _fields):
            return self

        def eq(self, _field, _value):
            return self

        def limit(self, _count):
            return self

        def execute(self):
            return type("Result", (), {"data": self._rows_fn()})()

    class FakeClient:
        def table(self, name):
            if name == "user_profiles":
                return FakeQuery(
                    lambda: [
                        {
                            "resume_full_name": "Jane Doe",
                            "current_role": "Backend Engineer",
                            "target_role": "Senior Backend Engineer",
                            "working_language_pref": "English",
                            "resume_education": [],
                            "resume_work_experience": [
                                {
                                    "company": "PastCo",
                                    "role": "Backend Engineer",
                                    "startYear": "2021",
                                    "endYear": "Present",
                                    "description": "Built Python APIs and improved reliability.",
                                }
                            ],
                            "resume_skills": ["Python", "FastAPI", "SQL"],
                            "quantified_achievements": ["Improved API latency by 35%"],
                            "raw_cv_text": state["raw_cv_text"],
                            "persona_summary_json": {"persona": {"elevator_pitch": "Backend engineer."}},
                        }
                    ]
                )
            if name == "companies":
                return FakeQuery(
                    lambda: [
                        {
                            "id": "company-1",
                            "name": "Acme",
                            "industry": "Software",
                            "description": "Developer platform company",
                        }
                    ]
                )
            if name == "jobs":
                return FakeQuery(
                    lambda: [
                        {
                            "id": "job-1",
                            "company_id": "company-1",
                            "title": "Senior Backend Engineer",
                            "description": "Build APIs with Python and FastAPI.",
                            "requirements": "Python, FastAPI",
                            "tags": ["Python"],
                        }
                    ]
                )
            raise AssertionError(f"Unexpected table {name}")

    async def _ainvoke(_prompt: str):
        return type("FakeResponse", (), {"content": state["summary"]})()

    class FakeManager:
        supabase = FakeClient()

    monkeypatch.setattr(
        "services.engage.tailored_resume_service.db_auth_manager",
        FakeManager(),
    )
    monkeypatch.setattr("services.engage.tailored_resume_service.llm.ainvoke", _ainvoke)

    first = await service.generate_tailored_resume(
        user_id="user-1",
        company_id="company-1",
        job_id="job-1",
    )

    state["raw_cv_text"] = "Version two CV with new content"
    state["summary"] = "Summary two."

    second = await service.generate_tailored_resume(
        user_id="user-1",
        company_id="company-1",
        job_id="job-1",
    )

    assert first["from_cache"] is False
    assert second["from_cache"] is False
    assert "Summary one." in first["rendered_html"]
    assert "Summary two." in second["rendered_html"]


# =============================================================================
# _rewrite_bullets — enriched_text substitution before LLM
# =============================================================================

class TestRewriteBulletsEnrichment:
    """_rewrite_bullets must inject enriched_text into the LLM prompt before rewriting."""

    def setup_method(self):
        self.svc = TailoredResumeService()

    def _job(self):
        return {"title": "Analyst", "description": "Data analysis"}

    @pytest.mark.asyncio
    async def test_enriched_text_appears_in_llm_prompt(self, monkeypatch):
        prompts_received = []

        async def _capture(prompt):
            prompts_received.append(prompt)
            return type("R", (), {"content": '[{"role_index": 0, "bullets": ["done"]}]'})()

        monkeypatch.setattr("services.engage.tailored_resume_service.llm.ainvoke", _capture)

        achievements = [{
            "text": "Built dashboards",
            "enriched_text": "Built dashboards used by 12 teams tracking €40M pipeline",
            "has_metric": True,
        }]
        experiences = [{"role": "Analyst", "company": "Acme", "endYear": "Present",
                        "description": ["Built dashboards", "Ran weekly reports"]}]

        await self.svc._rewrite_bullets(experiences, self._job(), achievements=achievements)

        assert len(prompts_received) == 1
        assert "€40M pipeline" in prompts_received[0]

    @pytest.mark.asyncio
    async def test_unmatched_bullets_not_substituted(self, monkeypatch):
        prompts_received = []

        async def _capture(prompt):
            prompts_received.append(prompt)
            return type("R", (), {"content": '[{"role_index": 0, "bullets": ["done"]}]'})()

        monkeypatch.setattr("services.engage.tailored_resume_service.llm.ainvoke", _capture)

        achievements = [{
            "text": "Led APAC expansion",
            "enriched_text": "Led APAC expansion into 5 countries",
            "has_metric": True,
        }]
        # Experience has no bullet matching "Led APAC expansion"
        experiences = [{"role": "Engineer", "company": "Acme", "endYear": "Present",
                        "description": ["Built APIs", "Improved system uptime"]}]

        await self.svc._rewrite_bullets(experiences, self._job(), achievements=achievements)

        assert len(prompts_received) == 1
        assert "5 countries" not in prompts_received[0]

    @pytest.mark.asyncio
    async def test_no_achievements_leaves_bullets_unchanged(self, monkeypatch):
        prompts_received = []

        async def _capture(prompt):
            prompts_received.append(prompt)
            return type("R", (), {"content": '[{"role_index": 0, "bullets": ["done"]}]'})()

        monkeypatch.setattr("services.engage.tailored_resume_service.llm.ainvoke", _capture)

        experiences = [{"role": "Engineer", "company": "Acme", "endYear": "Present",
                        "description": ["Built APIs"]}]

        await self.svc._rewrite_bullets(experiences, self._job(), achievements=[])

        assert "Built APIs" in prompts_received[0]

    @pytest.mark.asyncio
    async def test_achievement_without_enriched_text_skipped(self, monkeypatch):
        prompts_received = []

        async def _capture(prompt):
            prompts_received.append(prompt)
            return type("R", (), {"content": '[{"role_index": 0, "bullets": ["done"]}]'})()

        monkeypatch.setattr("services.engage.tailored_resume_service.llm.ainvoke", _capture)

        achievements = [{"text": "Built dashboards", "enriched_text": None, "has_metric": False}]
        experiences = [{"role": "Analyst", "company": "Acme", "endYear": "Present",
                        "description": ["Built dashboards"]}]

        await self.svc._rewrite_bullets(experiences, self._job(), achievements=achievements)

        # Original bullet text should be in the prompt; no enriched substitute
        assert "Built dashboards" in prompts_received[0]


# =============================================================================
# db_auth — quantified_achievements dicts survive JSONB cleaning
# =============================================================================

class TestDbAuthAchievementPreservation:
    """upsert_user_profile must not stringify dict achievements."""

    def _make_fake_supabase(self, write_capture: list, existing: bool = False):
        """Build a fake Supabase client supporting select/update/insert chains."""

        class _Chain:
            def __init__(self, mode="select", data=None):
                self._mode = mode
                self._data = data

            def select(self, *_):
                return _Chain("select")

            def eq(self, *_):
                return self

            def update(self, data):
                write_capture.append(data)
                return _Chain("write", data)

            def insert(self, data):
                write_capture.append(data)
                return _Chain("write", data)

            def execute(self):
                if self._mode == "select":
                    rows = [{"user_id": "u1"}] if existing else []
                    return type("R", (), {"data": rows})()
                return type("R", (), {"data": [{"user_id": "u1"}]})()

        class FakeClient:
            def table(self, _):
                return _Chain()

        return FakeClient()

    @pytest.mark.asyncio
    async def test_dict_achievements_preserved_in_upsert_payload(self):
        from utils.db_auth import DatabaseAuthManager

        captured = []
        mgr = object.__new__(DatabaseAuthManager)
        mgr.supabase = self._make_fake_supabase(captured, existing=True)

        dict_achievements = [
            {"text": "Grew revenue 40%", "role": "Director", "company": "Acme",
             "impact": "+40%", "skills_used": ["CRM"], "relevance_tags": ["revenue"],
             "has_metric": True, "enriched_text": None, "source": "cv"},
        ]

        await mgr.upsert_user_profile(
            user_id="u1",
            email="test@example.com",
            profile_data={"quantified_achievements": dict_achievements},
        )

        assert len(captured) == 1
        saved = captured[0].get("quantified_achievements")
        assert saved is not None
        assert isinstance(saved, list)
        assert isinstance(saved[0], dict), "Dict achievement was stringified — should remain a dict"
        assert saved[0]["text"] == "Grew revenue 40%"

    @pytest.mark.asyncio
    async def test_falsy_achievement_entries_filtered(self):
        from utils.db_auth import DatabaseAuthManager

        captured = []
        mgr = object.__new__(DatabaseAuthManager)
        mgr.supabase = self._make_fake_supabase(captured, existing=True)

        achievements = [
            {"text": "Grew revenue 40%", "has_metric": True},
            None,
        ]

        await mgr.upsert_user_profile(
            user_id="u1",
            email="test@example.com",
            profile_data={"quantified_achievements": achievements},
        )

        saved = captured[0].get("quantified_achievements")
        assert None not in saved
        assert any(isinstance(s, dict) for s in saved)


# =============================================================================
# portfolio_service — dict achievements handled without crash
# =============================================================================

class TestPortfolioAchievementDicts:
    """_collect_certification_snippets must handle dict-format achievements."""

    def setup_method(self):
        from services.user.portfolio_service import _collect_certification_snippets
        self._collect_certs = _collect_certification_snippets

    def test_dict_achievements_do_not_crash(self):
        profile = {
            "quantified_achievements": [
                {"text": "Grew revenue 40%", "has_metric": True, "enriched_text": None},
                {"text": "AWS Solutions Architect certified", "has_metric": False, "enriched_text": None},
            ]
        }
        # Should not raise — previously did str(dict) which produced garbage
        result = self._collect_certs(profile)
        assert isinstance(result, list)

    def test_certification_dict_entry_detected(self):
        # "AWS Certified Solutions Architect" contains "certified" → matches CERT_PATTERNS
        profile = {
            "quantified_achievements": [
                {"text": "AWS Certified Solutions Architect", "has_metric": False, "enriched_text": None},
            ]
        }
        result = self._collect_certs(profile)
        assert any("AWS" in r for r in result)

    def test_legacy_string_format_still_works(self):
        profile = {
            "quantified_achievements": [
                "AWS Certified Solutions Architect",
                "Grew revenue 40% YoY",
            ]
        }
        result = self._collect_certs(profile)
        assert any("AWS" in r for r in result)

    def test_non_certification_dict_not_included(self):
        profile = {
            "quantified_achievements": [
                {"text": "Grew revenue 40% YoY", "has_metric": True, "enriched_text": None},
            ]
        }
        result = self._collect_certs(profile)
        # "Grew revenue" is not a certification keyword
        assert not any("revenue" in r.lower() for r in result)


# ---------------------------------------------------------------------------
# Fix 1.1 / P-119: _render_html must include achievements section
# ---------------------------------------------------------------------------

class TestRenderHtmlAchievements:
    """_render_html must call _achievements_section_html when achievements exist."""

    def setup_method(self):
        self.svc = TailoredResumeService()

    def test_render_html_includes_achievements_when_present(self):
        html = self.svc._render_html(
            profile={"current_role": "Engineer", "resume_skills": [], "resume_education": []},
            company={"name": "Acme"},
            job={"title": "SWE"},
            summary="Good engineer.",
            highlighted_skills=["Python"],
            ranked_experience=[],
            enhanced_achievements=["Grew ARR by 40%"],
        )
        assert "Grew ARR by 40%" in html
        assert "achievement" in html.lower()

    def test_render_html_omits_achievements_section_when_empty(self):
        html = self.svc._render_html(
            profile={"current_role": "Engineer", "resume_skills": [], "resume_education": []},
            company={"name": "Acme"},
            job={"title": "SWE"},
            summary="Good engineer.",
            highlighted_skills=["Python"],
            ranked_experience=[],
            enhanced_achievements=[],
        )
        assert "<h2>Achievements</h2>" not in html
