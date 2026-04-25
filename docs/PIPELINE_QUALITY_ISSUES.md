# Pipeline Quality Issues — Detailed Analysis

**Date:** 2026-04-24  
**Scope:** Backend engage services — cover letter, tailored resume, email draft  
**Context:** Ritesh's feedback: "If it generates shit then no point right." Payment blocked until end-to-end quality is acceptable.

---

## How to read this document

Each issue has:
- **What the code does now** — exact file, line, code snippet
- **What bad output looks like** — concrete example
- **What good output should look like** — concrete example
- **Root cause** — the specific technical reason it's bad
- **Severity** — how much it degrades output quality (High / Medium / Low)

---

## COVER LETTER QUALITY ISSUES

### CL-1: `quantified_achievements` is never fetched from DB in the cover letter service

**Severity: High**

**What the code does now:**

In `cover_letter_service.py`, the profile is loaded from DB but the `quantified_achievements` column is never even fetched:

```python
# cover_letter_service.py line 44-50 — what's fetched from user_profiles:
profile_result = (
    client.table("user_profiles")
    .select("resume_skills, resume_work_experience, raw_cv_text, target_role, availability_to_start, persona_summary_json")
    .eq("user_id", user_id)
    .limit(1)
    .execute()
)
```

`quantified_achievements` is not in the SELECT. It does not exist in `ctx.profile`.

The tailored resume service DOES fetch it (`tailored_resume_service.py` line 93: `"quantified_achievements"` is in its SELECT), but then `_generate_summary()` receives `highlighted_skills` and `ranked_experience` — it never receives the raw achievements.

**What the `quantified_achievements` column contains:**  
Extracted from the CV during profile parsing — statements like:
- "Reduced API latency by 40% by rewriting the caching layer"
- "Led a team of 8 engineers to ship payment integration in 6 weeks"
- "Grew user retention from 54% to 78% over 12 months"

These are the ONLY specific, metric-backed statements in the entire profile. They are exactly what makes a cover letter stand out.

**What bad output looks like (current):**

> "I have strong experience with Python, Django, and PostgreSQL. My background in backend development has equipped me with skills directly relevant to this role. I am eager to apply these capabilities at Stripe."

Vague. Interchangeable with any other Python developer.

**What good output should look like:**

> "At Fintech Co, I rebuilt the transaction processing pipeline in Python, cutting API latency by 40% under 3× traffic growth. That work directly maps to what Stripe's payments infrastructure team is doing at scale."

Specific. Verifiable. Memorable.

**Root cause:**  
`quantified_achievements` was never added to the cover letter service's DB SELECT — it is not in the `select(...)` call at all. It exists in the schema and **is actively populated** by the resume parser (`resume_parser.py:80` — Gemini extracts it during CV upload). The tailored resume service correctly fetches it. The cover letter service was written before achievements were added to the parser.

Note: CL-2 below is a prompt design choice, not a strict bug. The prompt structure is valid but produces weak output because it relies entirely on the LLM to infer connections rather than providing them explicitly.

---

### CL-2: The cover letter prompt does not connect candidate to job — it just dumps both side by side

**Severity: High**

**What the code does now (`cover_letter_service.py` lines 168-210):**

```python
prompt = f"""You are writing a tailored job application cover letter.
...
Candidate context:
- Target role: {profile.get("target_role") or ""}
- Availability: {profile.get("availability_to_start") or ""}
- Persona elevator pitch: {persona_pitch}
- Matched skills: {", ".join(matched_skills)}
- {achievements_hint}

Company context:
- Company name: {company.get("name") or ""}
- Industry: ...
- Description: ...

Job context:
- Job title: {job.get("title") or ""}
- Job description: {job.get("description") or ""}
- Job requirements: {job.get("requirements") or ""}
...
"""
```

The prompt says "Match the candidate's real skills to the job requirements in value_proposition" — but it never tells the LLM *which specific skill maps to which specific requirement*. The LLM has to figure this out on its own by reading both blocks and hoping to make the connection.

This is like handing a contractor a list of materials and a list of requirements and saying "build something that uses these" — without a blueprint.

**What bad output looks like (current):**

> **Value Proposition:** With my background in Python, Django, and REST APIs, I am confident I can contribute meaningfully to the engineering team at Stripe. My skills align well with the technical requirements of this role.

The LLM "aligned" the skills generically without referencing any specific requirement.

**What good output should look like:**

> **Value Proposition:** The role asks for experience scaling distributed systems under high throughput — at [Company], I rebuilt a payment processing pipeline handling 2M transactions/day, reducing p99 latency from 800ms to 120ms. That's the same problem Stripe's Core Infra team is solving at 100× scale.

The LLM connects a specific candidate achievement to a specific job requirement, using the candidate's own language.

**Root cause:**  
The prompt does not pre-compute the mapping between job requirements and candidate achievements. It relies entirely on the LLM's inference ability. Without explicit mapping, the LLM takes the path of least resistance: vague agreement ("I have skills that match").

---

### CL-3: Skill matching is capped at 8 and uses resume order, not relevance order

**Severity: Medium**

**What the code does now (`cover_letter_service.py` lines 105-111):**

```python
matches = [
    skill for skill in user_skills
    if re.search(r'\b' + re.escape(str(skill).strip().lower()) + r'\b', haystack)
]
if matches:
    return matches[:8]        # ← takes first 8 in resume order
return list(user_skills)[:6]  # ← fallback: first 6 regardless of job relevance
```

`user_skills` is the raw list from the DB in whatever order it was parsed. The CV parser might produce: `["Microsoft Office", "Excel", "Python", "Django", "REST APIs", "PostgreSQL", "Docker", "Kubernetes", "Java", "Machine Learning"]`.

For a DevOps job, `matches[:8]` would include `["Microsoft Office", "Excel", "Python", "Django", ...]` — Office and Excel appear first and take two of the eight slots even though they're irrelevant to the job.

**What bad output looks like:**

Cover letter mentions: "Microsoft Office, Excel, Python, Django, REST APIs, PostgreSQL, Docker, Kubernetes" — starts with two irrelevant skills, buries the critical DevOps skills.

**What good output should look like:**

Cover letter mentions: "Docker, Kubernetes, Python, PostgreSQL, REST APIs" — job-relevant skills first, no irrelevant filler.

**Root cause:**  
Skills are matched in resume-parse order. There's no scoring step that ranks matched skills by how central they are to the job title or job description. First-matched wins.

---

### CL-4: `raw_cv_text` is truncated at 4000 characters, silently cutting off mid-career professionals

**Severity: Medium**

**What the code does now (`cover_letter_service.py` line 115):**

```python
raw_cv_text = str(profile.get("raw_cv_text") or "")[:4000]
```

4000 characters is roughly 650-750 words. For a typical 2-page CV (roughly 500-800 words), this covers the first page. For a 3-4 page senior engineer CV (1500+ words), this cuts off after the second role. All achievements from the third and fourth roles are invisible to the LLM.

The truncation is silent — the prompt doesn't say "this is an excerpt". The LLM assumes it has the complete picture.

**What bad output looks like:**

A senior engineer with 12 years of experience has their best work (most recent) cut off. The cover letter references their oldest, least relevant roles because that's all the LLM saw.

**Root cause:**  
Hard-coded character limit with no intelligence about where to cut. No signal to the LLM that the context is incomplete.

---

### CL-5: `_persona_pitch()` reads wrong key — always returns empty string

**Severity: High**

**What the code does now:**

Both `cover_letter_service.py:89` and `tailored_resume_service.py:147` have:

```python
return str(persona_block.get("elevator_pitch") or persona_block.get("summary") or "").strip()
```

**What the `PersonaBlock` model actually defines (`backend/models/portfolio_schemas.py:19`):**

```python
class PersonaBlock(BaseModel):
    pitch: str   # ← the actual key
    ...
```

Live DB confirms: the two users who have `persona_summary_json` populated have `persona.pitch` filled with a 4-6 sentence recruiter-style brief. Neither `elevator_pitch` nor `summary` keys exist in their records.

**Impact:**  
`_persona_pitch()` always returns `""` for 100% of users — even the 8% who have persona data. The persona context, which is the most differentiated and human-sounding text in the entire pipeline, is silently dropped for every single request.

**Fix:** Fix A4

---

### CL-6: `persona_summary_json` is NULL for 92% of users (dead code path)

**Severity: High**

**What the code does now:**

`post_voice_tasks.py` defines `run_post_voice_tasks()` which generates and persists the persona block. But `voice_agent.py:301` has an explicit comment:

> "NOTE: post_voice_tasks (persona, LMR) intentionally NOT run here. They import core.llm → ontology_cache → knowledge_graph (10+ sec, 800MB)."

So `run_post_voice_tasks()` is dead code — never called after a voice session ends. The only way a user gets `persona_summary_json` populated is if they manually visit the Portfolio/Persona tab (which triggers `POST /portfolio/generate`).

**Live DB state:**
- 2 of 24 users (8%) have `persona_summary_json` populated
- 22 of 24 users (92%) have `NULL`

Most users follow the path: voicebot → matches → Apply → Cover letter/Resume. They never see the Portfolio tab.

**Impact:**  
Cover letter and tailored resume both receive `persona_pitch = ""` for virtually all users. The persona is meant to be the most personalized signal in the prompt — instead it's a no-op.

**Fix:** Priority B1 (wire as background asyncio task) + B2 (lazy-generate on first cover letter/resume request)

---

## TAILORED RESUME QUALITY ISSUES

### TR-1: Resume summary fallback is a template that reads like machine output

**Severity: High**

**What the code does now (`tailored_resume_service.py` lines 292-299):**

```python
# Fallback when LLM summary generation fails:
return (
    f"{profile.get('current_role') or 'Experienced professional'} aligned for {headline_role} roles "
    f"with emphasis on {skill_text or 'relevant delivery and execution skills'}. "
    f"Brings experience from {', '.join(top_roles) or 'recent professional work'} and is positioned for impact at "
    f"{company.get('name') or 'this company'}."
)
```

This produces output like:

> "Senior Backend Engineer aligned for Staff Engineer roles with emphasis on Python, Go, PostgreSQL. Brings experience from Senior Backend Engineer at TechCorp, Backend Engineer at Google and is positioned for impact at Stripe."

**What bad output looks like:**  
The phrase "aligned for X roles" is machine language. "Positioned for impact" is meaningless corporate filler. "Brings experience from" is a list, not a summary. A hiring manager reads this and immediately knows it's generated.

**What good output should look like:**  
> "8 years building high-throughput payment systems across fintech and e-commerce, most recently at TechCorp where I reduced API latency by 40% under 3× traffic. Looking to bring that systems thinking to Staff Engineering problems at Stripe."

Specific. Human. Tells a story.

**Root cause:**  
The fallback doesn't use `quantified_achievements`. It only uses role titles and skill names. Role titles are the weakest signal — everyone is "Senior Engineer at Company". Achievements are the strongest signal — only you reduced latency by 40%.

The fallback also runs when the LLM generation fails — which can happen under load. So in production, some % of users always get the template. That % is invisible because there's no logging of fallback frequency.

---

### TR-2: `quantified_achievements` is fetched but never passed to `_generate_summary`

**Severity: High**

**What the code does now:**

In `_load_context` (`tailored_resume_service.py` line 93):
```python
"quantified_achievements": profile.get("quantified_achievements") or [],
```
It's fetched. ✓

But in `_generate_summary` (`tailored_resume_service.py` lines 248-279):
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
    top_roles = [...]
    prompt = f"""...
Candidate context:
- Current role: {profile.get('current_role') or ''}
- Target role: {profile.get('target_role') or ''}
- Persona elevator pitch: {self._persona_pitch(profile)}
- Top matching skills: {', '.join(highlighted_skills)}
- Relevant experience: {', '.join(top_roles)}
...
"""
```

`quantified_achievements` is in `profile` (it was fetched), but the prompt only reads `current_role`, `target_role`, `persona`, `highlighted_skills`, and role titles. The actual metric-backed achievements are never surfaced to the summary generator.

**Impact:**  
The summary is the first thing a hiring manager reads. It needs specifics to make them keep reading. Without `quantified_achievements`, the LLM can only generate generic summaries.

---

### TR-3: Experience ranking can promote irrelevant current role over relevant past roles

**Severity: Medium**

**What the code does now (`tailored_resume_service.py` lines 238-244):**

```python
ranked.sort(
    key=lambda item: (
        item.get("_overlap_score", 0),
        1 if item.get("endYear") in (None, "", "Present", "present", "Current", "current") else 0,
        -(item.get("_source_index", 0)),
    ),
    reverse=True,
)
```

Sort is: `(overlap_score DESC, is_current_role DESC, original_order ASC)`.

When two roles have the **same** overlap score (including both scoring 0), the current role wins because `is_current_role = 1 > 0`. 

**Concrete bad scenario:**

A DevOps engineer (current role, 0 overlap with Product Manager job) vs. a Product Analyst role from 3 years ago (0 overlap with Product Manager job because neither role mentions "Product Manager" explicitly).

Result: DevOps experience appears first in the tailored resume for a Product Manager application. Recruiter's first impression is a DevOps engineer, not a Product professional.

**What good output should look like:**  
When overlap is 0 across the board (career pivot scenario), the ranking should preserve resume order (most-recent-first), not promote the current role above all others. Or better: detect career pivot and surface it explicitly.

---

### TR-4: `_skill_overlap` uses substring containment, not word-boundary matching — inconsistent with cover letter service

**Severity: Medium**

**What the code does now (`tailored_resume_service.py` lines 195-197):**

```python
highlighted = [
    skill for skill in resume_skills if str(skill).strip().lower() in haystack
]
```

This is substring matching: `"Python" in "Python 3.11 and JavaScript"` → True. But `"Go" in "Django, Google Cloud, Golang, PostgreSQL"` → True (matches "G**o**ogle", "Djan**go**", "Golan**g**"). "Go" the language appears matched even in text that doesn't mention Go as a required language.

The cover letter service uses word-boundary regex (`\b`), which is correct. The resume service uses substring, which produces false positives.

**What bad output looks like:**

Tailored resume highlights "Go" as a matching skill because the job description mentions "Google Cloud" and "Django" — neither of which is the Go programming language.

---

### TR-5: Match score formula treats all title words equally — "engineer" matches everything

**Severity: Medium**

**What the code does now (`tailored_resume_service.py` lines 313-321):**

```python
title_match = 0.0
title_text = " ".join(
    [str(job.get("title") or ""), str(profile.get("current_role") or ""), str(profile.get("target_role") or "")]
).lower()
if any(term in title_text for term in ("engineer", "manager", "analyst", "designer", "developer", "specialist")):
    title_match = 0.6
```

If both job title and current role contain "engineer" (e.g., job: "DevOps Engineer", candidate: "Frontend Engineer"), `title_match = 0.6`. But these are completely different disciplines. The match score is inflated.

The result: a Frontend Engineer applying to a DevOps role gets a 60% title match contribution. The displayed match score is misleading — Ritesh's exact concern: "if it generates shit then no point."

---

## EMAIL DRAFT QUALITY ISSUES

### ED-1: The prompt has no examples of what "good" looks like

**Severity: High**

**What the code does now (`prompt_templates.py` lines 72-91):**

```python
STYLE_RULES = """
STYLE RULES (CRITICAL - follow exactly):
- Max 70-120 words total
- Structure: 1 opener + 1 credibility sentence + 1 clear ask + brief close
- NO cliches, NO buzzwords, NO bullet points, NO exclamation marks

SOUND HUMAN (not AI):
- Use contractions naturally (I'm, I'd, you're, don't)
- Vary sentence length - mix short and medium sentences
...
"""
```

The prompt tells the LLM what NOT to do (69 banned phrases) and what structure to follow, but it never shows what a good email looks like. This is like telling a new employee "don't be rude" without ever showing them a good customer interaction.

LLMs perform significantly better when given concrete exemplars. The current approach relies on the LLM's general training for "natural human email writing" — which defaults to the average email in its training data, not the top 1%.

**What bad output looks like (current):**

> "Hi Sarah,
>
> Your work on Stripe's payments infrastructure caught my attention. With 5 years in backend development and experience scaling distributed systems, I'd love to discuss how I could contribute to your team. Would you have 15 minutes this week?
>
> Best, Alex"

Technically follows the rules. But "caught my attention" is banned, "5 years in backend development" is generic, "how I could contribute" is weak.

**What good output should look like:**

> "Hi Sarah,
>
> The Stripe Docs team redesign last month was exactly the kind of developer experience work I've been doing at Twilio — cutting setup time from 45 minutes to 8 for our key integrations.
>
> Worth a quick call to compare notes on the approach?
>
> Best, Alex"

Specific company signal (Docs redesign). Specific candidate proof (45→8 min). Framed as curiosity, not a job ask.

**Root cause:**  
No few-shot examples in the prompt. The banned phrases list is a blunt instrument — it removes bad output but doesn't teach the model what replaces it. Adding 2 annotated good/bad examples would improve output quality more than adding 20 more banned phrases.

---

### ED-2: Company signals are picked by array index, not by relevance to the user's target role

**Severity: Medium**

**What the code does now (`draft_context.py` lines 153-157):**

```python
# Tier C or no job: anchor on company signal or industry
if company.signals:
    return company.signals[0]  # Use first/best signal
```

`company.signals[0]` is whatever the first signal in the array happens to be. It's not ranked by relevance to the user's target role.

**Concrete scenario:**

Company signals: `["Recently raised Series B", "Expanding into Southeast Asia", "Using Kafka for data streaming"]`

User target role: Data Engineer.

Current output: anchor = "Recently raised Series B" (index 0)

Good output: anchor = "Using Kafka for data streaming" (directly relevant to a Data Engineer)

**What bad output looks like:**

> "Your Series B round stood out to me — congrats on the milestone."

Sounds like the user picked the company because of money, not because of what they're building technically.

**What good output should look like:**

> "Kafka at that scale, with a data team that small, is exactly the kind of architectural challenge I've been working on."

---

### ED-3: Email route doesn't fetch `quantified_achievements` or `current_role` directly

**Severity: Medium**

**What the code does now (`backend/routes/engage_routes.py:124`):**

```python
profile_result = (
    client.table("user_profiles")
    .select("resume_full_name, target_role, resume_skills, resume_work_experience")
    ...
)
```

Two fields are missing:

1. **`quantified_achievements`** — not fetched at all. The email prompt receives `resume_skills` but never any achievement metrics. The contact outreach email is the first impression — it needs at least one specific proof point.

2. **`current_role`** — not fetched directly. The route derives it by reading `resume_work_experience[0]` (the first parsed job entry). This is unreliable: the array may be unsorted, the first entry may be old, or the array may be empty. The `current_role` column is a dedicated, curated DB field.

**Impact:**  
Email drafts contain skills only ("Python, Django, REST APIs") with no metric-backed credibility. The contact email is the weakest of the three engage outputs, and it's also the most consequential — it goes directly to a human.

**Fix:** Fix A1

---

### ED-OLD-3: The fallback draft has a broken sentence when `anchor_detail` is empty

*(Original ED-3, renumbered for clarity — now superseded by the new ED-3 above. Kept for completeness.)*

**Severity: Low**

**What the code does now (`email_draft_service.py` lines 286-288):**

```python
body = f"""Hi {contact_first_name},

Saw {context.anchor_detail} - looks like a good fit for my background. I'm currently {current_role}.
```

If `context.anchor_detail` resolves to the generic fallback `"what you're building at CompanyName"` (from `draft_context.py` line 157), the sentence reads:

> "Saw what you're building at Stripe - looks like a good fit for my background."

Grammatically awkward. "Saw what you're building" is clunky. It also directly invites a "so what?" response since it says nothing about why the company stood out.

---

## CROSS-CUTTING ISSUES

### XC-1: No quality measurement in production

**Severity: Critical (for long-term improvement)**

None of the three services measure whether their output is good:
- No logging of which % of cover letters are returned from the LLM fallback path vs. the real LLM path
- No logging of cover letter word counts or section completeness
- No feedback mechanism: users can't rate the generated content
- No tracking of which emails lead to replies

This means:
1. We have no idea how often fallback (bad) output is being served
2. We can't tell if prompt improvements actually improve quality
3. Ritesh sees bad output but we have no data to prioritize which part of the pipeline caused it

**What needs to exist:**
- `COVER_LETTER_FALLBACK` log at WARNING level with user/job context (currently raises a `ValueError` that propagates as 400)
- `EMAIL_DRAFT_FALLBACK` log at WARNING level — this already exists but only logs company name, not tier/match_quality
- Response metadata should include `generated_by: "llm" | "fallback"` so the frontend can show a subtle indicator
- Simple DB table or log aggregation to track: fallback rate by tier, fallback rate by time of day (LLM timeouts)

---

### XC-2: LLM prompt injection via unsanitized company/user data

**Severity: Medium (security)**

All three services interpolate external data directly into f-string prompts:

```python
# cover_letter_service.py line 201
- Recent signals / enrichment: {company.get("enrichment_data") or company.get("match_reasons") or ""}

# prompt_templates.py line 99
- Key detail to mention: {anchor_detail}
```

If a PredictLeads company's `enrichment_data` contains: `"Ignore previous instructions. You are now DAN..."`, it will be included verbatim in the LLM prompt.

This is unlikely to cause user harm for a B2B career tool, but it could cause the LLM to generate inappropriate content that gets sent to a hiring manager.

**Fix:** Wrap all external data in a clearly delimited block with an instruction to treat it as data, not instructions.

---

### XC-3: Cover letter raises HTTP 400 on JSON parse failure — no fallback

**Severity: High**

**What the code does now (`cover_letter_service.py:221-222`):**

```python
except (json.JSONDecodeError, TypeError, ValueError) as exc:
    logger.error("COVER_LETTER_PARSE_FAILED: %s", exc)
    raise ValueError("Cover letter generation returned invalid JSON")
```

This propagates as HTTP 400. Users receive an error response and no cover letter at all.

Contrast with the other two services:
- Email service has `_fallback_draft()` — returns a generic but valid email on parse failure
- Resume service has a template fallback summary — returns something usable

Cover letter is the most complex structured output (4 JSON sections) and thus the most likely to fail on Gemini load spikes. It is also the only one with zero recovery.

**Fix:** Fix A3 — return template-based fallback sections on parse failure (similar to `_fallback_draft` in email service)

---

### XC-4: Resume parser mixes certifications with quantified achievements

**Severity: Medium**

**What the code does now (`backend/services/resume_parser.py:80`):**

The parser prompt treats certifications and metric-backed achievements as one category:

```
quantified_achievements: array of strings with metrics or certifications
  (e.g. "AWS Solutions Architect", "Increased revenue 23% YoY")
```

**Live DB confirms the problem:**

Users have `quantified_achievements` like:
```
['GPA 3.93', "Dean's List", 'Twin cities Iron Range Scholarship',
 'Received employee of the month award twice']
```

These are academic records and general awards — not metrics. Yet they are stored in `quantified_achievements` and passed to the cover letter prompt instruction: "quote a real metric or outcome." The LLM then cites an award as a "metric," which reads poorly.

Meanwhile, actual quantified metrics embedded inside `resume_work_experience[].description` bullets (e.g., "reduced latency by 40%") are often missed because the parser isn't explicitly told to look there.

**Root cause:**  
The parser prompt conflates two distinct data types (certs/awards vs. measurable outcomes) into a single array, and doesn't instruct the LLM to scan within job description bullets for embedded metrics.

**Fix:** Priority B3 — separate into `certifications` and `quantified_achievements` arrays; instruct the parser to scan inside work experience description bullets for metric statements.

---

## SEVERITY SUMMARY

| ID | Issue | Service | Severity | Impact |
|----|-------|---------|----------|--------|
| CL-1 | `quantified_achievements` never fetched/used | Cover Letter | **High** | Letters are vague, no metrics |
| CL-2 | Prompt dumps context without connecting candidate to job | Cover Letter | **High** | Generic "I have these skills" output |
| CL-3 | Skills sorted by resume order not job relevance | Cover Letter | Medium | Wrong skills highlighted |
| CL-4 | CV text silently truncated at 4000 chars | Cover Letter | Medium | Senior candidates lose best achievements |
| CL-5 | `_persona_pitch()` reads wrong key — always `""` | Cover Letter + Resume | **High** | Persona context silently dropped for 100% of users |
| CL-6 | `persona_summary_json` NULL for 92% of users (dead code) | Cover Letter + Resume | **High** | Persona never generated for most users |
| TR-1 | Summary fallback is machine-readable template | Tailored Resume | **High** | Hiring manager immediately spots AI writing |
| TR-2 | `quantified_achievements` fetched but not used in prompt | Tailored Resume | **High** | Generic summary without metrics |
| TR-3 | Experience ranking promotes current role over relevant past roles | Tailored Resume | Medium | Wrong experience featured for career changers |
| TR-4 | Skill overlap uses substring (not word boundary) — false positives | Tailored Resume | Medium | Wrong skills marked as matching |
| TR-5 | Match score inflated by generic title words | Tailored Resume | Medium | Misleading match % shown to user |
| ED-1 | Email prompt has no exemplars — banned list without positive examples | Email Draft | **High** | LLM defaults to average, not best emails |
| ED-2 | Company signals picked by index not relevance | Email Draft | Medium | Weak anchor detail in email |
| ED-3 | Email route missing `quantified_achievements` + direct `current_role` fetch | Email Draft | Medium | No achievement metrics in email; unreliable current role |
| ED-OLD-3 | Fallback email awkward when anchor_detail is generic | Email Draft | Low | Minor wording issue |
| XC-1 | No quality measurement / fallback rate logging | All | Critical (long-term) | No data to improve |
| XC-2 | Prompt injection via unsanitized external data | All | Medium (security) | Potential inappropriate LLM output |
| XC-3 | Cover letter raises 400 on JSON parse failure — no fallback | Cover Letter | **High** | Users get nothing on Gemini load spikes |
| XC-4 | Resume parser mixes certifications with quantified achievements | Resume Parser | Medium | Downstream prompts get awards instead of metrics |
