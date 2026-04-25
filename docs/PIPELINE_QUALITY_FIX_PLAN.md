# Pipeline Quality Fix Plan

**Date:** 2026-04-24 (revised after Ritesh review)  
**Branch:** `feature/track-cv-plan` (continue here, or new branch off main after PR)  
**Scope:** Backend only — cover letter, tailored resume, email draft services  
**Reference:** `docs/PIPELINE_QUALITY_ISSUES.md` for full issue details

---

## Pre-flight: `quantified_achievements` population check ✅ VERIFIED

**Live DB check (2026-04-24):** 7 of 24 user profiles (29%) have meaningful `quantified_achievements` data. Example of a rich profile:
```
'improved forecasting accuracy by 17.6%', 'Delivered 16% job profit and 8.34M euro cash flow',
'Managed large scale contracts including mobile forklift deals valued at 10M+',
'Certified Project Management Professional (PMP)', 'Certified Prince 2 Practitioner'
```
The remaining 70% have `[]` or `None` — primarily users who haven't uploaded a CV or whose CV had no metric-driven bullets.

`quantified_achievements` is extracted by `backend/services/resume_parser.py:80`. All fixes below degrade gracefully when the array is empty.

**Additional verified DB findings (2026-04-24):**
- `persona_summary_json` populated: 2/24 users (8%) — 22/24 (92%) have NULL
- `recruiter_pitch`, `skills_identity`, `experience_level` ARE real top-level columns (added via `database/012_persona_and_lmr.sql`). There is a dedicated route to write them (`user_routes.py:502-528`, docstring says "Called by the LiveKit agent"). BUT `voice_agent.py` never calls it (confirmed by grep — zero references). Result: 0/24 users have these populated. Same dead-code gap as `post_voice_tasks.py`. NOTE: previous docs incorrectly stated these live only inside `persona_summary_json.persona` — they are separate columns, just never written.
- `user_assessments` exist: 14/24 users have all 8 assessment dimensions scored — none of the three engage services read this table
- `_persona_pitch()` confirmed broken: actual key in `PersonaBlock` is `"pitch"`, not `"elevator_pitch"` or `"summary"` (verified against `backend/models/portfolio_schemas.py:19`)

---

## Existing tests affected by these fixes

The following test files have assertions that will need updating:

| Test file | Method under test | Fixed by |
|---|---|---|
| `tests/unit/test_cover_letter_service.py:21` | `_skills_overlap` | Fix 4 (ranking changes assertion order) |
| `tests/unit/test_cover_letter_service.py:52` | `generate_cover_letter` (FakeClient) | Fix 1 (SELECT now includes `quantified_achievements`) |
| `tests/unit/test_tailored_resume_service.py:6` | `_skill_overlap` | Fix 5 (word-boundary changes "Python" in "Python," handling) |

Each fix below includes a **Test update** step. Run `pytest tests/unit/ -v` after each fix before moving on.

---

## Fix 1 — Fetch and use `quantified_achievements` in cover letter

**Issues fixed:** CL-1  
**File:** `backend/services/engage/cover_letter_service.py`  
**Effort:** 15 min

### Step 1: Add `quantified_achievements` to the DB SELECT

In `_load_context`, change:
```python
.select("resume_skills, resume_work_experience, raw_cv_text, target_role, availability_to_start, persona_summary_json")
```
To:
```python
.select("resume_skills, resume_work_experience, raw_cv_text, target_role, availability_to_start, persona_summary_json, quantified_achievements")
```

### Step 2: Update `_work_achievements_hint` to surface achievements

Replace the method body:

```python
def _work_achievements_hint(self, profile: Dict[str, Any]) -> str:
    # Quantified achievements are strongest signal — surface them first
    quantified = profile.get("quantified_achievements") or []
    achievement_lines = [str(a).strip() for a in (quantified if isinstance(quantified, list) else []) if str(a).strip()]

    work_experience = profile.get("resume_work_experience")
    raw_cv_text = str(profile.get("raw_cv_text") or "")[:4000]
    work_summary = ""
    if isinstance(work_experience, list):
        pieces = []
        for item in work_experience[:3]:
            if not isinstance(item, dict):
                continue
            role = item.get("role") or item.get("title") or ""
            company = item.get("company") or ""
            highlights = item.get("highlights") or item.get("achievements") or []
            if isinstance(highlights, list):
                highlight_text = "; ".join(str(h) for h in highlights[:2])
            else:
                highlight_text = str(highlights)
            pieces.append(f"{role} at {company}: {highlight_text}".strip(": "))
        work_summary = " | ".join(piece for piece in pieces if piece)
    elif isinstance(work_experience, str):
        work_summary = work_experience[:1200]

    achievements_section = (
        "Specific measurable achievements (USE THESE for the achievements section):\n" +
        "\n".join(f"- {a}" for a in achievement_lines)
        if achievement_lines
        else "No quantified achievements extracted — infer from work experience descriptions."
    )

    return f"{achievements_section}\n\nStructured work experience: {work_summary}\nRaw CV excerpt: {raw_cv_text}"
```

### Step 3: Update the achievements instruction in the prompt

Change the rule in the prompt (line ~185) from:
```
- Use only real achievements from the candidate context. Never fabricate metrics or skills.
```
To:
```
- The 'achievements' section MUST reference specifics from "Specific measurable achievements" above when they exist.
  Quote metrics directly (e.g. "reduced latency by 40%", "grew retention from 54% to 78%").
  Never fabricate numbers. If no metrics exist, describe what was built and at what scope.
```

### Step 4: Update the test

In `test_generate_cover_letter_reads_profile_company_and_job_from_db`, the `FakeClient` `user_profiles` mock must include `quantified_achievements`:

```python
# Add to the user_profiles FakeQuery row:
"quantified_achievements": ["Improved API latency by 35%", "Supported 3 major product launches"],
```

### Step 5: Run tests and commit

```bash
pytest tests/unit/test_cover_letter_service.py -v
git add backend/services/engage/cover_letter_service.py backend/tests/unit/test_cover_letter_service.py
git commit -m "feat: fetch and surface quantified_achievements in cover letter prompt"
```

---

## Fix 2 — Connect job requirements to candidate achievements in cover letter prompt

**Issues fixed:** CL-2  
**File:** `backend/services/engage/cover_letter_service.py`  
**Effort:** 30 min

**Important (Ritesh correction):** The new prompt must still include `raw_cv_text` (truncated) and company signals/enrichment. Without these, candidates with empty `quantified_achievements` have no CV context at all for the LLM.

### Step 1: Add `_build_requirement_matches` method

```python
def _build_requirement_matches(
    self,
    profile: Dict[str, Any],
    job: Dict[str, Any],
    company: Dict[str, Any],
    matched_skills: list[str],
) -> str:
    job_title = str(job.get("title") or "")
    requirements_text = str(job.get("requirements") or job.get("description") or "")

    quantified = profile.get("quantified_achievements") or []
    achievement_list = [str(a).strip() for a in (quantified if isinstance(quantified, list) else []) if str(a).strip()]

    work_experience = profile.get("resume_work_experience") or []
    role_list = []
    if isinstance(work_experience, list):
        for item in work_experience[:4]:
            if isinstance(item, dict):
                role = item.get("role") or item.get("title") or ""
                co = item.get("company") or ""
                if role:
                    role_list.append(f"{role} at {co}")

    lines = [
        f"Target job: {job_title}",
        f"Key requirements (from job posting): {requirements_text[:800]}",
        "",
        f"Candidate's top matching skills: {', '.join(matched_skills[:6])}",
        f"Candidate's roles: {' | '.join(role_list[:3])}",
    ]

    if achievement_list:
        lines += ["", "Candidate's specific achievements (prefer these in the letter):"]
        lines += [f"  - {a}" for a in achievement_list[:4]]

    lines += [
        "",
        "INSTRUCTION: For value_proposition, pick ONE job requirement and show how the candidate directly addresses it.",
        "For achievements, use ONE specific achievement with its metric if available. Never fabricate.",
    ]

    return "\n".join(lines)
```

### Step 2: Replace the prompt in `generate_cover_letter`

Replace from `prompt = f"""You are writing...` through the closing `"""` with:

```python
requirement_matches = self._build_requirement_matches(profile, job, company, matched_skills)

prompt = f"""You are writing a tailored job application cover letter.

{section_instruction}
Write in a {tone_value} tone.
Return valid JSON only.

JSON shape:
{{
  "opening": "2-3 sentences",
  "value_proposition": "2-3 sentences",
  "achievements": "2-3 sentences",
  "closing": "1-2 sentences"
}}

RULES:
- Total length across all sections: 200-300 words.
- Opening: mention the company and role specifically. Do NOT open with "I am writing to apply".
- Value proposition: connect ONE job requirement to ONE aspect of the candidate's background. Specific, not generic.
- Achievements: quote a real metric or outcome. If no metric, describe scope (team size, system scale, timeframe).
- Closing: express interest and readiness for next step. One sentence.
- Do not fabricate metrics, skills, employers, or dates.
- Do not include salutations, subject lines, signatures, markdown, bullets, or code fences.

{requirement_matches}

Company context:
- Name: {company.get("name") or ""}
- Industry: {company.get("industry") or company.get("industries") or ""}
- About: {company.get("description") or company.get("description_short") or ""}
- Signals / enrichment: {company.get("enrichment_data") or company.get("match_reasons") or ""}

Candidate additional context:
- Availability: {profile.get("availability_to_start") or "available"}
- Persona: {persona_pitch}
- Raw CV excerpt (fallback context): {str(profile.get("raw_cv_text") or "")[:2000]}

{feedback_instruction}
"""
```

Note: `raw_cv_text` is kept (truncated to 2000 chars) and company signals/enrichment line is kept. These are the fallback context when `quantified_achievements` is empty.

### Step 3: Run tests and commit

```bash
pytest tests/unit/test_cover_letter_service.py -v
git add backend/services/engage/cover_letter_service.py
git commit -m "feat: pre-compute job-to-achievement mapping in cover letter prompt, preserve raw_cv fallback"
```

---

## Fix 3 — Pass `quantified_achievements` to tailored resume summary + improve fallback

**Issues fixed:** TR-1, TR-2  
**File:** `backend/services/engage/tailored_resume_service.py`  
**Effort:** 20 min

### Step 1: Update `_generate_summary` to accept and use achievements

Replace the existing `_generate_summary` prompt with:

```python
async def _generate_summary(
    self,
    *,
    profile: Dict[str, Any],
    company: Dict[str, Any],
    job: Dict[str, Any],
    highlighted_skills: list[str],
    ranked_experience: list[Dict[str, Any]],
) -> str:
    top_roles = [
        f"{entry.get('role') or entry.get('title') or 'Role'} at {entry.get('company') or 'Company'}"
        for entry in ranked_experience[:2]
    ]

    quantified = profile.get("quantified_achievements") or []
    achievement_list = [str(a).strip() for a in (quantified if isinstance(quantified, list) else []) if str(a).strip()]
    achievements_text = (
        "\n".join(f"- {a}" for a in achievement_list[:3])
        if achievement_list
        else "None extracted — use role titles and skills only."
    )

    prompt = f"""Write a concise tailored resume summary in 2-3 sentences.

Rules:
- Do not fabricate skills, employers, metrics, or degrees.
- Frame the candidate for this specific role and company.
- If specific achievements are provided, reference at least one metric or outcome.
- Keep it plain text only. No bullets, no markdown.

Candidate context:
- Current role: {profile.get('current_role') or ''}
- Target role: {profile.get('target_role') or ''}
- Persona: {self._persona_pitch(profile)}
- Top matching skills: {', '.join(highlighted_skills[:6])}
- Relevant experience: {', '.join(top_roles)}
- Specific achievements:
{achievements_text}

Job context:
- Job title: {job.get('title') or ''}
- Company: {company.get('name') or ''}
- Key requirements: {str(job.get('requirements') or '')[:400]}
"""
    try:
        response = await llm.ainvoke(prompt)
        content = getattr(response, "content", response)
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in content
            )
        summary = str(content).strip()
        return summary[:600]
```

### Step 2: Improve the fallback summary

Replace the except block fallback (lines 292-299):

```python
    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        logger.warning(
            "RESUME_SUMMARY_FALLBACK user=%s job_id=%s company=%s error=%s",
            profile.get("user_id", "unknown"), job.get("id", "unknown"),
            company.get("name", "unknown"), exc,
        )
        headline_role = job.get("title") or profile.get("target_role") or profile.get("current_role") or "this role"
        quantified = profile.get("quantified_achievements") or []
        achievement_list = [str(a).strip() for a in (quantified if isinstance(quantified, list) else []) if str(a).strip()]
        top_roles = [
            f"{entry.get('role') or entry.get('title') or 'Role'} at {entry.get('company') or 'Company'}"
            for entry in ranked_experience[:2]
        ]

        if achievement_list:
            best = achievement_list[0].lower().rstrip(".")
            return (
                f"{profile.get('current_role') or 'Experienced professional'} with a track record of {best}. "
                f"Bringing this background to {headline_role} work at {company.get('name') or 'this company'}."
            )
        skill_text = ", ".join(highlighted_skills[:4])
        return (
            f"{profile.get('current_role') or 'Experienced professional'} with {len(highlighted_skills)} matching skills "
            f"for this {headline_role} role, including {skill_text or 'core domain skills'}. "
            f"Relevant experience from {', '.join(top_roles[:1]) or 'recent professional work'}."
        )
```

### Step 3: Run tests and commit

```bash
pytest tests/unit/test_tailored_resume_service.py -v
git add backend/services/engage/tailored_resume_service.py
git commit -m "feat: pass quantified_achievements to resume summary prompt and improve fallback"
```

---

## Fix 4 — Rank matched skills by job relevance (with word-boundary title matching)

**Issues fixed:** CL-3  
**File:** `backend/services/engage/cover_letter_service.py`  
**Effort:** 20 min

**Ritesh correction:** The original plan's title-matching `any(token in skill_lower or skill_lower in token for token in title_tokens)` has the same substring bug being fixed in Fix 5. "Go" matches "Google" in the title. Use word boundaries consistently.

### Step 1: Replace `_skills_overlap` with ranked version

```python
def _skills_overlap(self, profile: Dict[str, Any], job: Dict[str, Any]) -> list[str]:
    user_skills = profile.get("resume_skills") or []
    if isinstance(user_skills, str):
        user_skills = [s.strip() for s in user_skills.split(",") if s.strip()]

    job_title = str(job.get("title") or "").lower()
    job_text_parts = [
        job_title,
        str(job.get("description") or ""),
        str(job.get("requirements") or ""),
        " ".join(str(item) for item in (job.get("required_skills") or [])),
    ]
    haystack = " ".join(job_text_parts).lower()

    scored = []
    for skill in user_skills:
        skill_str = str(skill).strip()
        skill_lower = skill_str.lower()
        if not skill_str:
            continue
        if re.search(r'\b' + re.escape(skill_lower) + r'\b', haystack):
            # Skills that appear in the job title itself score highest (word boundary match)
            in_title = bool(re.search(r'\b' + re.escape(skill_lower) + r'\b', job_title))
            score = 2 if in_title else 1
            scored.append((score, skill_str))

    scored.sort(key=lambda x: x[0], reverse=True)
    matches = [skill for _, skill in scored]

    if matches:
        return matches[:8]
    return list(user_skills)[:6]
```

### Step 2: Update the test

`test_skills_overlap_matches_job_text_before_fallback` asserts `overlap == ["Python", "FastAPI"]`. With title-scoring, "Backend" in the job title doesn't match either skill, so both score 1 and the order is preserved by resume order. Assert result is the same:

```python
# This assertion is unchanged — Python and FastAPI both match job text
# with score=1 each (neither appears in "Backend Engineer" title), resume order preserved
assert overlap == ["Python", "FastAPI"]
```

Run the test to confirm — if order changed, update the assertion to the actual order.

### Step 3: Run tests and commit

```bash
pytest tests/unit/test_cover_letter_service.py -v
git add backend/services/engage/cover_letter_service.py backend/tests/unit/test_cover_letter_service.py
git commit -m "fix: rank matched skills by job title relevance using word-boundary matching"
```

---

## Fix 5 — Fix resume skill overlap to use word-boundary matching

**Issues fixed:** TR-4  
**File:** `backend/services/engage/tailored_resume_service.py`  
**Effort:** 10 min

### Step 1: Replace substring containment in `_skill_overlap`

In `_skill_overlap` (lines 195-197), replace:

```python
highlighted = [
    skill for skill in resume_skills if str(skill).strip().lower() in haystack
]
```

With:

```python
highlighted = [
    skill for skill in resume_skills
    if re.search(r'\b' + re.escape(str(skill).strip().lower()) + r'\b', haystack)
]
```

(`import re` already exists at the top of the file — used by `_tokenize`.)

### Step 2: Check the existing test

`test_skill_overlap_identifies_highlighted_and_missing_skills` asserts `highlighted == ["Python", "FastAPI"]` with requirements `"Python, FastAPI, Kubernetes"`. With word-boundary regex, "Python" still matches (it's a whole word in the requirements string), as does "FastAPI". The assertion should still pass — but run it to confirm:

```bash
pytest tests/unit/test_tailored_resume_service.py::test_skill_overlap_identifies_highlighted_and_missing_skills -v
```

### Step 3: Run tests and commit

```bash
pytest tests/unit/test_tailored_resume_service.py -v
git add backend/services/engage/tailored_resume_service.py
git commit -m "fix: use word-boundary regex in resume skill overlap to prevent false positives"
```

---

## Fix 6 — Add few-shot examples to email draft prompt (complete change)

**Issues fixed:** ED-1  
**File:** `backend/services/engage/prompt_templates.py`  
**Effort:** 30 min

**Ritesh correction:** The original plan showed the `EMAIL_EXAMPLES` constant but did not show: (1) the `{email_examples}` placeholder in both templates, (2) the `email_examples=EMAIL_EXAMPLES` in both `.format()` calls in `get_prompt()`. All three changes are shown below in full.

### Step 1: Add the `EMAIL_EXAMPLES` constant after `STYLE_RULES`

```python
EMAIL_EXAMPLES = """
EXAMPLES OF GOOD OUTREACH EMAILS (study the pattern, do not copy the words):

--- EXAMPLE 1: Job-specific email to a hiring manager ---
SUBJECT: Backend role on Payments team
---
Hi Marcus,

The retry logic overhaul your team shipped last quarter is the exact class of problem I've been working on — at Adyen I rebuilt the settlement reconciliation pipeline to handle 4× transaction volume without adding headcount.

Worth a quick call to compare notes on the approach?

Best,
Alex

--- EXAMPLE 2: Exploratory networking email ---
SUBJECT: Data infra question for your team
---
Hi Faisal,

Your team's approach to backpressure handling in the streaming pipeline is different from anything I've seen at this stage — most companies your size just throttle and hope.

I'm looking at data engineering roles and would love 15 minutes to understand how you think about scale.

Best,
Maya

WHY THESE WORK:
- Reference something SPECIFIC the company/person did — not generic praise
- Connect that specific thing to something the sender has actually done
- No clichés, no "I hope this finds you well", no "I wanted to reach out"
- One clear, low-friction ask (quick call / 15 minutes)
- Under 80 words each
"""
```

### Step 2: Add `{email_examples}` placeholder to both templates

In `JOB_EMAIL_TEMPLATE`, add after `{style_rules}`:

```python
JOB_EMAIL_TEMPLATE = """Write a brief, natural-sounding outreach email for a job inquiry.

CONTEXT:
- To: {contact_name}, {contact_title} at {company_name}
- Role: {job_title}
- Key detail to mention: {anchor_detail}
- From: {user_name} (currently: {user_current_role})
- Candidate's key skills: {user_skills}

{style_rules}

{email_examples}

NEVER USE THESE PHRASES:
{banned_phrases}

TONE: {tone_instruction}

IMPORTANT: Write like a real person would - casual but professional. The email should feel like it was written quickly by someone who knows what they want, not carefully crafted by AI.

FORMAT REQUIREMENTS:
1. Start with "Hi [First name]," followed by a BLANK LINE before the body
2. Never mention "[Your Company Name]" or any placeholder - just describe the role/experience without naming the company if unknown
3. End with "Best regards," or "Best," followed by a new line and then ONLY the sender's first name (not full name)

OUTPUT FORMAT (exactly this format):
SUBJECT: [max 60 chars, specific to this role]
---
Hi [Contact first name],

[Body paragraph - 70-120 words total]

Best regards,
[Sender first name]
"""
```

In `EXPLORATORY_EMAIL_TEMPLATE`, add the same `{email_examples}` after `{style_rules}`:

```python
EXPLORATORY_EMAIL_TEMPLATE = """Write a brief, natural-sounding networking email (exploratory, no specific job posting).

CONTEXT:
- To: {contact_name}, {contact_title} at {company_name}
- Industry: {industry}
- Key detail to mention: {anchor_detail}
- From: {user_name} (exploring: {target_role} roles)
- Candidate's key skills: {user_skills}

{style_rules}

{email_examples}

NEVER USE THESE PHRASES:
{banned_phrases}

TONE: {tone_instruction}

APPROACH: Be genuinely curious about their work or team. Don't pretend you found a job posting. Frame it as exploring whether there might be a fit, not asking for a favor.

IMPORTANT: Write like a real person would - casual but professional. The email should feel like it was written quickly by someone who knows what they want, not carefully crafted by AI.

FORMAT REQUIREMENTS:
1. Start with "Hi [First name]," followed by a BLANK LINE before the body
2. Never mention "[Your Company Name]" or any placeholder - just describe the role/experience without naming the company if unknown
3. End with "Best regards," or "Best," followed by a new line and then ONLY the sender's first name (not full name)

OUTPUT FORMAT (exactly this format):
SUBJECT: [max 60 chars]
---
Hi [Contact first name],

[Body paragraph - 70-120 words total]

Best regards,
[Sender first name]
"""
```

### Step 3: Add `email_examples=EMAIL_EXAMPLES` to both `.format()` calls in `get_prompt()`

In `get_prompt()`, update both branches:

```python
# Tier A/B job email
return JOB_EMAIL_TEMPLATE.format(
    contact_name=context.contact.name,
    contact_title=contact_title,
    company_name=context.company.name,
    job_title=context.job.job_title,
    anchor_detail=context.anchor_detail,
    user_name=user_name,
    user_current_role=user_current_role,
    user_skills=user_skills,
    style_rules=STYLE_RULES,
    email_examples=EMAIL_EXAMPLES,        # ← add this
    banned_phrases=banned_phrases_str,
    tone_instruction=tone_instruction,
)

# Tier C exploratory email
return EXPLORATORY_EMAIL_TEMPLATE.format(
    contact_name=context.contact.name,
    contact_title=contact_title,
    company_name=context.company.name,
    anchor_detail=context.anchor_detail,
    industry=context.company.industry or "the industry",
    user_name=user_name,
    target_role=target_role,
    user_skills=user_skills,
    style_rules=STYLE_RULES,
    email_examples=EMAIL_EXAMPLES,        # ← add this
    banned_phrases=banned_phrases_str,
    tone_instruction=tone_instruction,
)
```

### Step 4: Run tests and commit

```bash
pytest tests/unit/ -v
git add backend/services/engage/prompt_templates.py
git commit -m "feat: add few-shot email examples to outreach prompt"
```

---

## Fix 7 — Select company signal by relevance to user target role

**Issues fixed:** ED-2  
**File:** `backend/services/engage/draft_context.py`  
**Effort:** 20 min

**Ritesh correction:** The original plan did not show the change to `DraftContext.build()` at line 127 where `user` must be threaded into `_compute_anchor_detail`. Shown in full below.

### Step 1: Update `_compute_anchor_detail` signature and logic

Change the `@staticmethod` method:

```python
@staticmethod
def _compute_anchor_detail(
    tier: str,
    job: Optional["JobContext"],
    company: "CompanyContext",
    user: Optional["UserContext"] = None,
) -> str:
    """Compute the single anchor detail for the email."""
    if tier in ("A", "B") and job:
        if job.team_name:
            return f"the {job.job_title} role on the {job.team_name} team"
        return f"the {job.job_title} role"

    # Tier C or no job: try to match signal to user's target role / skills
    if company.signals:
        if user and (user.target_role or user.skills):
            profile_terms: set = set()
            if user.target_role:
                profile_terms.update(user.target_role.lower().split())
            if user.skills:
                for skill in list(user.skills)[:10]:
                    profile_terms.update(str(skill).lower().split())

            for signal in company.signals:
                if any(term in signal.lower() for term in profile_terms if len(term) > 3):
                    return signal

        return company.signals[0]  # Fallback: first signal

    if company.industry:
        return f"your work in {company.industry}"
    return f"what you're building at {company.name}"
```

### Step 2: Update `DraftContext.build()` at line 127 to pass `user`

Change the existing call:
```python
# line 127 — before
anchor_detail = cls._compute_anchor_detail(tier, job, company)
```

To:
```python
# line 127 — after
anchor_detail = cls._compute_anchor_detail(tier, job, company, user)
```

That is the **only** change to `build()`. The `user` parameter is already available in `build()` — it just wasn't being threaded through.

### Step 3: Run tests and commit

```bash
pytest tests/unit/ -v
git add backend/services/engage/draft_context.py
git commit -m "feat: select company signal by relevance to user target role in email anchor detail"
```

---

## Fix 8 — Structured fallback logging across all services

**Issues fixed:** XC-1  
**Files:** `cover_letter_service.py`, `tailored_resume_service.py`, `email_draft_service.py`  
**Effort:** 15 min

### Step 1: Cover letter — structured error log on parse failure

```python
# Replace:
logger.error("COVER_LETTER_PARSE_FAILED: %s", exc)
# With:
logger.warning(
    "COVER_LETTER_PARSE_FAILED user=%s company_id=%s job_id=%s tone=%s error=%s",
    user_id, company_id, job_id, tone_value, exc,
)
```

### Step 2: Resume — fallback already logged in Fix 3 Step 2 (done above)

### Step 3: Email — improve fallback log with tier and contact type

```python
# Replace in _fallback_draft:
logger.warning(f"EMAIL_DRAFT_FALLBACK for {context.company.name}")
# With:
logger.warning(
    "EMAIL_DRAFT_FALLBACK company=%s tier=%s tone=%s contact_type=%s",
    context.company.name, context.tier, context.tone, context.contact.contact_type,
)
```

### Step 4: Run tests and commit

```bash
pytest tests/unit/ -v
git add backend/services/engage/cover_letter_service.py backend/services/engage/email_draft_service.py
git commit -m "feat: add structured fallback logging across cover letter, resume, and email services"
```

---

## Fix 9 — Fix experience ranking tie-breaker

**Issues fixed:** TR-3  
**File:** `backend/services/engage/tailored_resume_service.py`  
**Effort:** 10 min

### Step 1: Only prefer current role when overlap > 0

Replace the sort key (lines 238-244):

```python
# Before:
ranked.sort(
    key=lambda item: (
        item.get("_overlap_score", 0),
        1 if item.get("endYear") in (None, "", "Present", "present", "Current", "current") else 0,
        -(item.get("_source_index", 0)),
    ),
    reverse=True,
)

# After:
ranked.sort(
    key=lambda item: (
        item.get("_overlap_score", 0),
        # Only prefer current role when it has meaningful overlap — not as universal tie-breaker
        1 if (
            item.get("_overlap_score", 0) > 0
            and item.get("endYear") in (None, "", "Present", "present", "Current", "current")
        ) else 0,
        -(item.get("_source_index", 0)),
    ),
    reverse=True,
)
```

### Step 2: Run tests and commit

```bash
pytest tests/unit/test_tailored_resume_service.py -v
git add backend/services/engage/tailored_resume_service.py
git commit -m "fix: only prefer current role in experience ranking when it has meaningful job overlap"
```

---

## Priority A additions (same PR as Fixes 1-9)

These fixes are small, verified-bug corrections that should be included in the same PR. Each is self-contained and low-risk.

---

### Fix A1 — Add `quantified_achievements` + `current_role` to email route SELECT and prompt

**Issues fixed:** ED-3  
**File:** `backend/routes/engage_routes.py`  
**Effort:** 20 min

#### Step 1: Expand the DB SELECT

On line 124, change:
```python
.select("resume_full_name, target_role, resume_skills, resume_work_experience")
```
To:
```python
.select("resume_full_name, target_role, resume_skills, resume_work_experience, current_role, quantified_achievements")
```

#### Step 2: Use `current_role` from the DB column directly

After reading `profile`, replace any derivation of `current_role` from `resume_work_experience[0]` with:
```python
current_role = profile.get("current_role") or (
    # fallback: derive from work experience if DB column is empty
    (profile.get("resume_work_experience") or [{}])[0].get("role") or ""
    if isinstance(profile.get("resume_work_experience"), list)
    else ""
)
```

#### Step 3: Thread `quantified_achievements` into `UserContext`

In `backend/services/engage/draft_context.py`, add to `UserContext`:
```python
quantified_achievements: tuple = field(default_factory=tuple)
```

In the route (`engage_routes.py`), add to the `user_context` dict:
```python
"quantified_achievements": profile.get("quantified_achievements") or [],
```

In `backend/services/engage/email_draft_service.py`, update `_build_context()` to pass it through to `UserContext` (lines 171-176). Add one line:
```python
user=UserContext(
    name=user.get("name"),
    current_role=user.get("current_role"),
    target_role=user.get("target_role"),
    skills=skills,
    quantified_achievements=tuple(user.get("quantified_achievements") or []),  # ← add this
),
```
Without this, `context.user.quantified_achievements` is always the empty tuple default even after the route populates the dict.

#### Step 4: Add `{user_achievements}` to both email templates

In `backend/services/engage/prompt_templates.py`, in both `JOB_EMAIL_TEMPLATE` and `EXPLORATORY_EMAIL_TEMPLATE`, add after `{user_skills}`:
```
- Candidate's key skills: {user_skills}
- Candidate achievements (use one if relevant): {user_achievements}
```

In `get_prompt()`, add to both `.format()` calls:
```python
user_achievements="; ".join(context.user.quantified_achievements[:3]) or "none provided",
```

#### Step 5: Run tests and commit

```bash
pytest tests/unit/ -v
git add backend/routes/engage_routes.py backend/services/engage/draft_context.py backend/services/engage/email_draft_service.py backend/services/engage/prompt_templates.py
git commit -m "feat: add quantified_achievements and current_role to email route and prompt"
```

---

### Fix A2 — Add `current_role` to cover letter SELECT

**Issues fixed:** CL-2 (partial), standalone omission  
**File:** `backend/services/engage/cover_letter_service.py`  
**Effort:** 5 min

#### Step 1: Add `current_role` to the DB SELECT in `_load_context`

Change:
```python
.select("resume_skills, resume_work_experience, raw_cv_text, target_role, availability_to_start, persona_summary_json, quantified_achievements")
```
To:
```python
.select("resume_skills, resume_work_experience, raw_cv_text, target_role, current_role, availability_to_start, persona_summary_json, quantified_achievements")
```

(Note: `quantified_achievements` should already be there after Fix 1 — this just adds `current_role`.)

#### Step 2: Use `current_role` in the prompt

In the prompt section where target role is shown, replace:
```
- Target role: {profile.get("target_role") or ""}
```
With:
```
- Current role: {profile.get("current_role") or ""}
- Applying for: {profile.get("target_role") or ""}
```

This lets the LLM frame the narrative as a progression: "I'm currently X, applying for Y" — a much more natural cover letter opening.

#### Step 3: Run tests and commit

```bash
pytest tests/unit/test_cover_letter_service.py -v
git add backend/services/engage/cover_letter_service.py
git commit -m "feat: add current_role to cover letter context for better narrative framing"
```

---

### Fix A3 — Add cover letter fallback for JSON parse failure

**Issues fixed:** XC-3  
**File:** `backend/services/engage/cover_letter_service.py`  
**Effort:** 15 min

#### Step 1: Replace the `raise ValueError` with a template fallback

In the `except (json.JSONDecodeError, TypeError, ValueError)` block (lines 221-222), replace:
```python
raise ValueError("Cover letter generation returned invalid JSON")
```
With a structured fallback that returns the expected dict:

```python
logger.warning(
    "COVER_LETTER_PARSE_FAILED user=%s company_id=%s job_id=%s tone=%s error=%s — returning fallback sections",
    user_id, company_id, job_id, tone_value, exc,
)
job_title = job.get("title") or "this role"
company_name = company.get("name") or "your company"
top_skills = ", ".join(matched_skills[:3]) if matched_skills else "my background"
first_skill = matched_skills[0] if matched_skills else "delivering results"

return {
    "opening": (
        f"I'm writing to express my interest in the {job_title} position at {company_name}. "
        f"After reviewing the role, I'm confident my background is a strong fit for what you're looking for."
    ),
    "value_proposition": (
        f"My experience in {top_skills} aligns with the core requirements of this role. "
        f"I've applied these skills in practical, high-stakes settings and I'm ready to bring that approach to {company_name}."
    ),
    "achievements": (
        f"In my recent work, I've focused on {first_skill} in ways that created measurable impact for the teams I've supported. "
        f"I'd be happy to walk through specific examples during a conversation."
    ),
    "closing": (
        f"I'd welcome the opportunity to discuss how I can contribute to {company_name}. "
        f"Happy to connect at your convenience."
    ),
}
```

The fallback is non-fabricated (no fake metrics, no invented employers), degrades gracefully, and returns a usable result instead of an HTTP 400.

#### Step 2: Run tests and commit

```bash
pytest tests/unit/test_cover_letter_service.py -v
git add backend/services/engage/cover_letter_service.py
git commit -m "fix: return template fallback sections on cover letter JSON parse failure instead of raising 400"
```

---

### Fix A4 — Fix `_persona_pitch()` wrong key in both services

**Issues fixed:** CL-5  
**Files:** `backend/services/engage/cover_letter_service.py:89`, `backend/services/engage/tailored_resume_service.py:147`  
**Effort:** 5 min

This is a confirmed bug. The `PersonaBlock` model (`backend/models/portfolio_schemas.py:19`) defines the field as `pitch: str`. Live DB confirms both users with `persona_summary_json` have `persona.pitch` populated — never `elevator_pitch` or `summary`.

#### Step 1: Fix `_persona_pitch()` in cover letter service

Change:
```python
return str(persona_block.get("elevator_pitch") or persona_block.get("summary") or "").strip()
```
To:
```python
return str(persona_block.get("pitch") or persona_block.get("elevator_pitch") or persona_block.get("summary") or "").strip()
```

#### Step 2: Apply the same fix in tailored resume service

Same change at `tailored_resume_service.py:147` — identical one-liner.

The order `"pitch"` first, then the old keys as fallbacks, ensures forward compatibility if any older records happen to use a different key name.

#### Step 3: Run tests and commit

```bash
pytest tests/unit/ -v
git add backend/services/engage/cover_letter_service.py backend/services/engage/tailored_resume_service.py
git commit -m "fix: _persona_pitch() reads correct key 'pitch' per PersonaBlock model — was always returning empty string"
```

---

## Final checklist

- [ ] Pre-flight: confirm `quantified_achievements` populated for test user (check Supabase)
- [ ] Fix 1 — `quantified_achievements` fetched + used in cover letter
- [ ] Fix 2 — Job-to-achievement mapping in prompt (preserve `raw_cv_text` + signals)
- [ ] Fix 3 — `quantified_achievements` in resume summary + improved fallback
- [ ] Fix 4 — Skill ranking by job title relevance (word-boundary, not substring)
- [ ] Fix 5 — Word-boundary regex in resume skill overlap
- [ ] Fix 6 — Few-shot examples in both email templates (constant + placeholder + format calls)
- [ ] Fix 7 — Signal relevance in anchor detail (`build()` line 127 threaded through)
- [ ] Fix 8 — Structured fallback logging
- [ ] Fix 9 — Experience ranking tie-breaker
- [ ] Fix A1 — `quantified_achievements` + `current_role` in email route SELECT and prompt
- [ ] Fix A2 — `current_role` in cover letter SELECT + narrative framing
- [ ] Fix A3 — Cover letter template fallback on JSON parse failure (no more HTTP 400)
- [ ] Fix A4 — `_persona_pitch()` reads `"pitch"` key (confirmed bug — was always `""`)
- [ ] Run full test suite: `pytest tests/unit/ -v`
- [ ] Run type check: `make type-check`
- [ ] Open PR: `feature/track-cv-plan` → `main`

---

## Priority B — Post-persona fix (separate PR, bigger impact)

These fixes address the root cause of why persona context is empty for 92% of users. They require touching `voice_agent.py` (higher risk) and are best done after the current PR is merged and tested.

### B1 — Wire `run_post_voice_tasks()` as background asyncio task after voice session ends

**File:** `backend/agents/voice_agent.py` (around line 301, where the NOTE comment lives)

**Current state:** `post_voice_tasks.py` exists and has `run_post_voice_tasks(user_id)` fully implemented, but `voice_agent.py:301` explicitly says:

> "NOTE: post_voice_tasks (persona, LMR) intentionally NOT run here. They import core.llm → ontology_cache → knowledge_graph (10+ sec, 800MB)."

The concern was blocking the voice session. But the fix is to run it as a non-blocking background task, not inline.

**Fix:** After the assessment/summary tasks finish in `voice_agent.py`, add:
```python
# Fire-and-forget: generate persona in background — will be ready before user clicks Apply
asyncio.create_task(run_post_voice_tasks(user_id))
```

The 10s generation time is acceptable as a background job — the user will browse matches for 30-60 seconds before clicking Apply, giving the persona time to be written.

**Impact:** Persona will be available for 100% of users who complete a voice session (currently 0%).

---

### B2 — Lazy-generate persona on first cover letter/resume request if still null

**Files:** `backend/services/engage/cover_letter_service.py`, `backend/services/engage/tailored_resume_service.py`

**Fix:** In `_load_context`, after reading `profile`, check:
```python
if not profile.get("persona_summary_json"):
    # User bypassed voicebot or persona task hasn't run yet — generate now
    await portfolio_service.generate_persona_summary(user_id)
    # Re-fetch profile to get the freshly written persona
    profile = ... (re-read from DB)
```

This is a safety net for users who:
- Uploaded a CV directly without completing the voicebot
- Had the B1 background task fail silently

**Trade-off:** Adds ~10s latency to the first cover letter request for users without persona data. Acceptable since they currently get empty persona regardless.

---

### B3 — Improve resume parser: separate certifications from achievements, extract with job context

**File:** `backend/services/resume_parser.py`

**Current problem:** The parser prompt at line 80 treats certifications and metric statements as one category:
```
quantified_achievements: array of strings with metrics or certifications
  (e.g. "AWS Solutions Architect", "Increased revenue 23% YoY")
```

Live DB result: many users have only certs/grades in `quantified_achievements` (e.g., `['GPA 3.93', "Dean's List", 'Twin cities Iron Range Scholarship']`). The downstream prompt says "quote a real metric" — but the data is academic records.

**Fix:**
1. Split the parser output into two distinct fields:
   - `certifications: list[str]` — credentials, awards, degrees (e.g., "AWS Solutions Architect", "PMP Certified", "Dean's List")
   - `quantified_achievements: list[str]` — metric-backed outcomes only (e.g., "Increased revenue 23% YoY", "Reduced API latency by 40%")

2. Add explicit instruction to scan inside `resume_work_experience[].description` bullets for embedded metric statements (currently missed because parser looks at top-level bullets only).

3. Update the migration: existing rows that have certs-only in `quantified_achievements` should be re-parsed or have a `certifications` column added to `user_profiles`.

**Note:** This is an upstream change that affects the schema and requires a DB migration — scope it carefully before starting.

---

## Priority C — Next sprint

These are improvements for the sprint after Priority B is merged. None are blocking current quality.

- **Thread `user_assessments` into engage prompts** — 14/24 users have all 8 assessment dimensions scored (`impact_evidence`, `technical_depth`, `communication_clarity`, etc.). None of the engage services read this table. Most actionable: `impact_evidence` score could tell the cover letter prompt whether to lean into specific metrics vs. frame around scope; `technical_depth` could calibrate how technical the email language should be.

- **Smarter `raw_cv_text` truncation** — current hard-coded `[:4000]` silently cuts off senior candidates' later roles. Replace with semantic chunking: extract the most recent 2 roles' descriptions in full, then truncate the rest. Or signal to the LLM that the text is an excerpt ("The following is the first ~650 words of the candidate's CV...").

- **Cover letter caching** — tailored resume has a content-fingerprint cache (`_resume_cache` with 1h TTL). Cover letter has no caching — every tone switch is a fresh Gemini call. Add the same pattern: hash on `(user_id, company_id, job_id, tone)`.

- **Quality gate on parsed achievements** — add a post-parse validator that flags `quantified_achievements` entries that contain no numbers or percentage signs. Log a warning and move them to a separate `awards` array so they don't pollute the metrics field.

---

## Deprioritised (not in this plan)

- **CL-4** (raw_cv_text 4000-char truncation) — moved to Priority C with smarter chunking strategy
- **TR-5** (match score inflated by generic title words) — display-only, doesn't affect text quality
- **XC-2** (prompt injection) — low risk for this product, separate security pass
- **Search quality** (stopwords, scoring, ontology) — separate plan needed
