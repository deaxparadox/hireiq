# CV & Cover Letter — Ritesh's Approved Spec (2026-04-29)

> This is the agreed design + content spec from Ritesh Sharma (client).
> All changes must be validated against this document before delivery.
> Source: WhatsApp messages 2026-04-29 ~2:10 PM and ~2:15 PM

---

## Work Tracks

Ritesh explicitly split this into two parallel tracks (2026-04-29 2:15 PM):

### Track A — Template (quick, do first)
- Remove Vercel URL, timestamps, "English", "Re:" from cover letter
- Fix spacing, alignment, dates on right
- Remove summary box styling
- Make it look like a proper document, not a web export

### Track B — Data / Parser (critical, run in parallel)
- Fix [PHONE] leaking into education
- Ensure ALL roles have dates
- Fix company casing (no ALL CAPS)
- Improve skills extraction (currently too weak)

> "Let's prioritize Track A fixes first (fast), while Track B runs in parallel."

---

## 1. Overall Layout

**Current problem:** Looks like an exported web page, not a professional CV. Poor spacing, no visual hierarchy.

**Required:**
- Clean, single-column professional layout
- No boxes, no web-style blocks, no card styling
- Consistent left alignment with right-aligned dates

---

## 2. Header

**Current problems:**
- Full name not prominent enough
- "English" appearing under name (wrong)
- "Iv" (company abbreviation) appearing next to role (wrong)

**Required structure:**
```
[Full Name]          ← largest font, bold
[Target Role]        ← from job posting, not hallucinated
[Location]           ← optional
[Email | Phone | LinkedIn]
```

**Hard rules:**
- `working_language_pref` must NEVER appear in the header
- Company name must NEVER appear in the header
- Name must come from profile `resume_full_name` — if only first name stored, show what's there (data issue, not code)

---

## 3. Summary

**Current problem:** Looks copied from a website. Appears in a rounded box. Overwriting candidate identity with target job (e.g. AI Engineer shown as Mechanical Engineer).

**Clarification from Ritesh (2026-04-29 2:15 PM):**
> "The system is overwriting the candidate's identity with the target job. Target role can guide *positioning* — it must NOT replace actual experience/domain."

**Required:**
- Max 3–4 lines, plain text — NO box, NO border, NO background
- Must reflect actual experience — stay within the candidate's real domain
- Target role is used for positioning/framing only, never to replace actual background
- Structure: Current role + years → Domain → 2–3 strengths aligned with job

**Prompt rules to enforce:**
- Do not invent career transitions not present in the CV
- Base the summary on the candidate's actual work history
- No generic filler phrases

---

## 4. Experience Section

**Current problems:**
- No dates for most roles (because `[PHONE]` was stored as startYear → stripped → blank)
- "Present" appears alone on right for one role (startYear missing)
- Huge spacing between company name and location
- PROVABTECHNOSOFT role is one giant paragraph (not bullets)

**Required format:**
```
[Role Title]                           [Start Year – End Year]
[Company Name]
[City, Country]

• Bullet 1
• Bullet 2
• Bullet 3
```

**Hard rules:**
- 3–5 bullets per role — NO paragraphs
- Dates must appear for ALL roles — if both missing, show company/role without a date (never show "Present" alone floating right)
- If only endYear = "Present" and startYear missing → omit the date entirely rather than show "Present" alone
- Company names: normal case (not ALL CAPS) — fix CSS `text-transform: uppercase`
- No excessive spacing between company name and location

---

## 5. System Artifacts — Must Never Appear

These are hard failures:

| Artifact | Owner | Fix |
|----------|-------|-----|
| Vercel URL in footer | Frontend (Faisal) | Switch to `html2pdf.js` — no `window.print()` |
| Browser timestamp in header (`4/29/26, 10:55 AM`) | Frontend (Faisal) | `html2pdf.js` removes browser UI |
| `[PHONE]` in education year | Backend | Apply `_safe_year()` in `_education_html()` |
| `[PHONE]` in experience dates | Backend | ✅ Already fixed via `_format_date_range()` |
| "English" in header | Backend | Remove `working_language_pref` from template |
| Company name in header | Backend | Remove `company_name` from header row |
| "Re:" in cover letter subject | Backend | Remove subject line / "Re:" prefix from cover letter output |

---

## 6. Skills Section

**Current problem:** "SUPPORTING SKILLS" label unclear. Formatting inconsistent. Skills extraction too weak.

**Required:**
- Two sections: **Core Skills** (job-matched) and **Additional Skills**
- Clean horizontal chip layout or bullet layout
- No raw keyword dumping
- Improve parser prompt to extract more skills ("be thorough" instruction already added — may need further improvement)

> Note: Label should be "Additional Skills" not "Supporting Skills" to match Ritesh's terminology.

---

## 7. Education Section

**Current problem:** `[PHONE]` leaking as year value.

**Required fields only:**
- Degree
- Field / Major
- Institution
- Year (only if available and valid — never show `[PHONE]`)

**Fix needed:** `_education_html()` must use `_safe_year()` — currently reads `item.get("startYear")` raw.

---

## 8. Cover Letter

**Current problems:** Too long, generic phrasing, weak job alignment, reads like AI text. "Re:" prefix appearing.

**Required structure:**
1. Opening — specific to company + role
2. Fit — 2 aligned strengths
3. Proof — 1–2 concrete examples
4. Close — short

**Hard constraints (updated 2026-04-29 2:15 PM):**
- **220–300 words** (not 200 — Ritesh corrected this)
- No generic phrases ("I am very interested…", "I am writing to apply…")
- Must reference company context
- Must cite at least one real metric or achievement from the CV
- No "Re:" subject line prefix

---

## 9. PDF Output Requirements

**Current problem:** Vercel URL, browser timestamp, and "Tailored Resume" header appear on every page from `window.print()`.

**Required:**
- No web UI artifacts
- No timestamps
- No URLs
- Consistent margins (10mm all sides)
- Proper page breaks between sections
- A4 format, portrait

**Implementation:** Faisal must switch to `html2pdf.js` — already documented in `docs/CV_IMPROVEMENTS_FRONTEND.md`.

---

## 10. Validation Layer (new requirement — 2026-04-29 2:15 PM)

Ritesh explicitly asked for a pre-render validation check before the HTML is returned.

**Check before rendering:**
1. No `[PHONE]` or `[EMAIL]` or `[LOCATION]` placeholders in any field
2. Dates exist for all experience roles (if missing → log warning, omit gracefully)
3. No experience description is a single block of text over 300 chars (must be bullets)
4. Summary domain matches candidate's actual background (basic sanity — don't use target job title as candidate's domain)

**If check fails:**
- Log a warning with which field failed
- Render with safe fallback (omit the bad field, never show the placeholder)
- Do NOT regenerate (doubles latency) — just omit and flag

---

## 11. Implementation Status

### Backend — DONE (commits ef65a2d + 69e3842)

| Fix | Commit | Status |
|-----|--------|--------|
| Remove "English" from header | ef65a2d | ✅ |
| Remove company name from header | ef65a2d | ✅ |
| Current role uses candidate's actual role (not overwritten by job title) | ef65a2d | ✅ |
| Summary box → plain text (no border/background/border-radius) | ef65a2d | ✅ |
| Experience: company + location on one meta line, no gap | ef65a2d | ✅ |
| Experience: en dash date range (2021 – Present) | ef65a2d | ✅ |
| Experience: ALL-CAPS company names auto title-cased at render time | ef65a2d | ✅ |
| Experience: "Present" alone (no start year) omitted, not floating right | ef65a2d | ✅ |
| Education: [PHONE] gone — `_education_html` uses `_safe_year()` | ef65a2d | ✅ |
| Skills: "Supporting Skills" → "Additional Skills" | ef65a2d | ✅ |
| `@media print` — suppresses browser URL/timestamp on print | ef65a2d | ✅ |
| Cover letter: 220–300 words | ef65a2d | ✅ |
| Summary prompt: target role = positioning only, NOT domain replacement | cfc3644 | ✅ |
| Pre-render validation layer (`_validate_before_render`) | cfc3644 | ✅ |
| Summary prompt: bans target job title/company mention in summary | 6b44956 | ✅ |
| Summary prompt: bans pivot/unconventional/transitioning language | 6b44956 | ✅ |
| Summary prompt: 80-word cap, 3 sentences max | 6b44956 | ✅ |
| Cover letter: 2 sentences max per section, 1 sentence closing | 6b44956 | ✅ |
| Cover letter: bans "unconventional"/"pivoting"/"might seem wrong" | 6b44956 | ✅ |

### Track C — New issues found in 2026-04-30 PDF review ⏳

| Issue | Root cause | Fix |
|-------|-----------|-----|
| `_rewrite_bullets` outputs generic filler ("complex engineering solutions") | Prompt doesn't preserve domain-specific ML/AI language | Fix bullet rewrite prompt |
| Jr.Data Scientist (Skillquotient) still a blob bullet | String description not split before rewrite | Fix split logic |
| Only 4 skills, no Core Skills section | Skills extraction weak; zero overlap against mech eng job | Fix overlap + normalization |
| "analytics"/"Sql" lowercase in skill chips | Skills not normalized to consistent casing | Fix skills normalization |
| "XSPACES"/"PROVABTECHNOSOFT" ALL CAPS in summary text | Title-case fix only at render, not passed to LLM | Pass title-cased names to summary prompt |
| Cover letter "I am eager" opener | Close to banned generic opener | Add to banned phrases list |

### Frontend — Pending Faisal (`docs/CV_IMPROVEMENTS_FRONTEND.md`)

| Fix | Status |
|-----|--------|
| Vercel URL / timestamp in PDF → `html2pdf.js` | ⏳ |
| PDF margins + page breaks | ⏳ |
| Cover letter `.docx` download | ⏳ |
| Summary editable textarea | ⏳ |

### Pending deployment

Branch `feature/track-cv-plan` needs:
1. `git rebase dev`
2. `git push --force-with-lease origin feature/track-cv-plan`
3. PR → dev → main

---

## Final Expectation (Ritesh's words)

> "Output should be something I can send directly to a hiring manager, comparable to top-tier CVs, zero cleanup required. Right now it looks like a debug export, not a finished product."
> "We should not ship outputs that need manual fixing."

---

## Known Limitations

- **Email / Phone / LinkedIn in header** — not stored in `user_profiles` resume query. Need schema change to add these fields.
- **Missing dates for existing Supabase data** — `[PHONE]` stripped at render time but real date is gone. Users must re-upload CV to get clean data.
- **Full name** — if user only put first name in profile, that's all we can show. Data issue, not code.
- **"Re:" in cover letter / formal letter header** — added by frontend when assembling the letter for display. Backend returns 4 clean sections with no salutation or subject line.
