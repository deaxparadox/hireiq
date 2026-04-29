# CV & Cover Letter — Backend Improvements

## Current state

Backend generates a tailored resume as HTML and cover letter as a 4-section JSON object.
Both are working end-to-end. Issues below are quality and data correctness problems.

---

## Bug 1 — CV Parser stores `[PHONE]` in `startYear`

**File:** `backend/services/resume_parser.py`

**Root cause:**
Before the CV text is sent to Gemini, PII is redacted — phone numbers become `[PHONE]`.
The PDF parser (`extract_text_from_pdf`) pulls raw text, so in a poorly-formatted PDF
a phone number that appears near dates in a table layout gets extracted as part of that area.
Gemini then sees `[PHONE]` where a date should be and writes it literally into `startYear`.

The prompt (line 69) says to ignore placeholders for identity, but does not say
"if startYear looks like a placeholder, leave it empty."

**Fix — add post-parse validation in `parse_resume_with_gemini()`:**

After `json.loads()` (line 98), clean the parsed data before returning:

```python
_PLACEHOLDER_PATTERN = re.compile(r'^\[.*\]$')  # matches [PHONE], [EMAIL], [LOCATION], etc.
_YEAR_PATTERN = re.compile(r'^(19|20)\d{2}$|^[Pp]resent$|^[Cc]urrent$')

def _clean_work_experience(entries: list) -> list:
    cleaned = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        for field in ("startYear", "endYear"):
            val = str(entry.get(field) or "").strip()
            if _PLACEHOLDER_PATTERN.match(val) or (val and not _YEAR_PATTERN.match(val)):
                entry[field] = None
        # Ensure description is a string (not a list)
        if isinstance(entry.get("description"), list):
            entry["description"] = " ".join(str(x) for x in entry["description"])
        cleaned.append(entry)
    return cleaned
```

Call it after line 108:
```python
"resume_work_experience": _clean_work_experience(data.get("resume_work_experience") or []),
```

Also improve the prompt at line 77 to add:
```
- startYear and endYear must be a 4-digit year string like "2021", or "Present". 
  If you see a placeholder like [PHONE] or [EMAIL] where a date should be, use null instead.
```

---

## Bug 2 — Experience descriptions are one blob (no bullets)

**File:** `backend/services/resume_parser.py` (prompt), `backend/services/engage/tailored_resume_service.py` (renderer)

**Root cause:**
The parser prompt (line 78) defines `description` as a single `string`. So Gemini dumps
the entire experience description as one paragraph.

The renderer at line 461 tries to split on `[\n•]+` to make bullets, but the string has
no newlines or bullets — so it renders as a single `<li>` with everything inside.

**Fix — change `description` in the prompt to an array of strings:**

In `resume_parser.py` line 78, change:
```
# BEFORE
"description": string

# AFTER  
"description": array of short bullet strings (2-5 items, each under 150 chars). 
  Each string should be one achievement or responsibility starting with a verb.
  Example: ["Led migration of legacy system to AWS", "Reduced API latency by 40%"]
```

Then in `tailored_resume_service.py` update `_experience_html()` (line 460) to handle both formats:
```python
description_raw = item.get("description") or ""
if isinstance(description_raw, list):
    description_lines = [str(line).strip(" -•") for line in description_raw if str(line).strip()]
else:
    description_lines = [line.strip(" -•") for line in re.split(r"[\n•]+", str(description_raw)) if line.strip()]
```

---

## Improvement 1 — LLM bullet rewrite (Ritesh Priority 1 — biggest quality gap)

**File:** `backend/services/engage/tailored_resume_service.py`

**Current behaviour:**
`_experience_html()` (line 451) renders raw CV bullets as-is.
`_rank_experience()` reorders experiences by relevance but never rewrites the content.

**What to add:**
New async method `_rewrite_bullets()` that sends the top 2-3 experiences + job description
to Gemini and asks it to rewrite bullets in "Achieved [result] by [action]" format.

```python
async def _rewrite_bullets(
    self,
    experiences: list[Dict[str, Any]],
    job: Dict[str, Any],
) -> list[Dict[str, Any]]:
    """Rewrite top experience bullets to align with the JD. Originals used as fallback."""
    if not experiences:
        return experiences

    job_context = f"{job.get('title') or ''}: {str(job.get('requirements') or '')[:600]}"
    exp_input = []
    for i, exp in enumerate(experiences[:3]):
        desc = exp.get("description") or ""
        if isinstance(desc, list):
            desc = " ".join(desc)
        exp_input.append(f"Role {i+1}: {exp.get('role') or ''} at {exp.get('company') or ''}\n{desc[:800]}")

    prompt = f"""Rewrite the experience bullets below to align with this job.

Job: {job_context}

Rules:
- Use "Achieved [result] by [action]" format where metrics exist.
- If no metric exists, use strong active verbs (Led, Built, Reduced, Delivered).
- Keep each bullet under 120 characters.
- Return 3-4 bullets per role. Do NOT fabricate metrics or employers.
- Return JSON array of objects: [{{"role_index": 0, "bullets": ["...", "..."]}}]

Experiences:
{chr(10).join(exp_input)}
"""
    try:
        response = await llm.ainvoke(prompt)
        content = getattr(response, "content", response)
        if isinstance(content, list):
            content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
        m = re.search(r"\[[\s\S]*\]", str(content))
        if not m:
            return experiences
        rewrites = json.loads(m.group(0))
        result = list(experiences)
        for item in rewrites:
            idx = int(item.get("role_index", -1))
            bullets = item.get("bullets") or []
            if 0 <= idx < len(result) and bullets:
                result[idx] = {**result[idx], "description": bullets}
        return result
    except Exception as exc:
        logger.warning("BULLET_REWRITE_FAILED: %s — using originals", exc)
        return experiences  # Always fall back to originals
```

Call it in `generate_tailored_resume()` after line 675:
```python
ranked_experience = self._rank_experience(ctx.profile, ctx.job)
ranked_experience = await self._rewrite_bullets(ranked_experience, ctx.job)  # ADD THIS
```

---

## Improvement 2 — Recency weighting in experience ranking (Ritesh Priority 2)

**File:** `backend/services/engage/tailored_resume_service.py:305`

**Current behaviour:**
Sort key is `(overlap_score, is_current_role, -source_index)`.
"Present" is just a tiebreaker — a 10-year-old matching role still beats a current role.

**Fix — apply 1.5× multiplier to current roles before sorting:**

In `_rank_experience()`, change the overlap calculation (line 296):
```python
overlap = len(self._tokenize(text) & job_tokens)
is_current = str(experience.get("endYear") or "").strip().lower() in (
    "", "present", "current"
)
weighted_overlap = overlap * 1.5 if is_current else overlap

ranked.append({
    **experience,
    "_source_index": index,
    "_overlap_score": overlap,          # keep raw for match_score
    "_weighted_score": weighted_overlap, # use for sorting
})
```

Update sort key (line 305):
```python
ranked.sort(
    key=lambda item: (
        item.get("_weighted_score", 0),
        -(item.get("_source_index", 0)),
    ),
    reverse=True,
)
```

---

## Improvement 3 — Core / Supporting skills split (Ritesh Priority 3)

**File:** `backend/services/engage/tailored_resume_service.py:511`

**Current behaviour:**
`_skills_html()` renders one flat list — highlighted skills first, others after.

**Fix — two labelled sections:**

```python
def _skills_html(self, highlighted_skills: list[str], all_skills: list[str]) -> str:
    supporting = [s for s in all_skills if s not in highlighted_skills][:12]
    
    core_chips = "".join(
        f'<span class="chip chip-highlighted">{html.escape(s)}</span>'
        for s in highlighted_skills[:12]
    )
    supporting_chips = "".join(
        f'<span class="chip">{html.escape(s)}</span>'
        for s in supporting
    )
    
    sections = []
    if core_chips:
        sections.append(f'<p class="skills-label">Core Skills</p><div class="chips">{core_chips}</div>')
    if supporting_chips:
        sections.append(f'<p class="skills-label">Supporting Skills</p><div class="chips">{supporting_chips}</div>')
    
    return "".join(sections) or '<p class="muted">No skills available.</p>'
```

Add to the CSS in `_render_html()`:
```css
.skills-label {
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: #94a3b8;
  margin: 12px 0 6px;
}
```

---

## Improvement 4 — Few-shot examples in prompts (Ritesh Priority 5)

**File:** `backend/services/engage/tailored_resume_service.py:340`

Add a concrete example to the summary prompt:

```python
prompt = f"""Write a concise tailored resume summary in 2-3 sentences.

Example of good output:
"Senior ML Engineer with 6 years building production NLP systems, including a real-time 
recommendation engine serving 2M daily users. Reduced model inference latency by 40% at 
XSPACES through quantization and batching. Bringing this background to the MLOps Lead role 
at Acme to scale their model deployment infrastructure."

Rules:
- Do not fabricate skills, employers, metrics, or degrees.
...
```

Same for `cover_letter_service.py` — add one example output per section in the prompt.

---

## Summary

| # | Issue | File | Effort |
|---|-------|------|--------|
| Bug 1 | `[PHONE]` in startYear | `resume_parser.py` | Small — validation + prompt tweak |
| Bug 2 | Description as blob | `resume_parser.py` + `tailored_resume_service.py` | Small — prompt + renderer |
| P1 | LLM bullet rewrite | `tailored_resume_service.py` | Medium — new async method |
| P2 | Recency weighting | `tailored_resume_service.py:296` | Small — 10 lines |
| P3 | Core/Supporting skills | `tailored_resume_service.py:511` | Small — HTML change |
| P4 | Few-shot prompts | `tailored_resume_service.py:340`, `cover_letter_service.py` | Small — prompt edit |
