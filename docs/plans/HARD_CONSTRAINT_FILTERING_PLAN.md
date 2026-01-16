# Hard Constraint Filtering Plan (GPT 5.2 Model)

**Date:** 2026-01-16
**Status:** Ready for Implementation
**Based On:** GPT 5.2 mental model - Facts vs Classification vs Context vs Preferences

---

## The Mental Model (GPT 5.2)

There are **four different kinds of things**. Most confusion comes from mixing them.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  1️⃣ FACTS (cannot lie)                                                      │
│  ─────────────────────                                                      │
│  Things that make a job IMPOSSIBLE.                                         │
│                                                                             │
│  • Language (job REQUIRES a language user doesn't speak)                    │
│  • Seniority (Junior can't do VP job, VP won't take Junior job)            │
│  • Location (onsite job in wrong country = impossible)                      │
│                                                                             │
│  These are HARD STOPS. Filter when EXPLICIT. Handle uncertainty honestly.   │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│  2️⃣ WHAT THE JOB IS (classification)                                        │
│  ────────────────────────────────────                                       │
│  • Is it the role you want? → ROLE                                          │
│  • Or a different role using your skills? → SKILLS                          │
│  • Or not relevant? → NONE                                                  │
│                                                                             │
│  This is CLASSIFICATION, not scoring. No points. No "kind of".              │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│  3️⃣ WHAT THE COMPANY OFFERS (context)                                       │
│  ─────────────────────────────────────                                      │
│  • Does it have jobs now?                                                   │
│  • Is it in an industry that makes sense?                                   │
│  • Is it growing / interesting?                                             │
│                                                                             │
│  This is about CONTEXT, not fit.                                            │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│  4️⃣ WHAT THE USER CARES ABOUT (preferences)                                 │
│  ───────────────────────────────────────────                                │
│  • Work-life balance                                                        │
│  • Salary                                                                   │
│  • Culture                                                                  │
│  • Personality fit                                                          │
│  • Growth opportunities                                                     │
│                                                                             │
│  These are PREFERENCES, not rules.                                          │
│  The system must NEVER treat preferences like facts.                        │
│  They EXPLAIN and RANK, never FILTER.                                       │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## What About Visa?

**Visa is special.** It's NOT in the default facts list because:

- Only a small portion of users need visa sponsorship
- If we filter by default, we aggressively hide companies for those users
- Most users don't need this filter at all

**How visa should work:**

| Scenario | Behavior |
|----------|----------|
| User doesn't need visa | No filtering (default) |
| User needs visa + searches normally | Show all companies, but FLAG non-sponsoring ones |
| User explicitly asks "companies that sponsor visa" | Filter to visa-sponsoring only |
| User sets "only show visa sponsors" in profile/UI | Filter to visa-sponsoring only |

**Visa is a SPECIFIC FILTER, not an automatic fact.**

```
TODO: Design visa UX separately
- Could be a toggle in /browse UI
- Could be detected from query in /chat
- Should show warning on non-sponsoring companies rather than hiding them
```

---

## Language: The Nuanced Fact (Critical)

**Two different things are getting mixed up:**

1. What language is **REQUIRED** to do the job
2. What language the user is **WILLING** to work in

LinkedIn treats both badly:
- It often doesn't filter non-English jobs
- It also hides jobs without clear language metadata

**We want neither mistake.**

### The Correct Rule

> Language is a HARD FACT only when the job **explicitly requires** a specific language.
> Otherwise, language is handled with **transparent uncertainty**.

### Language Decision Table

| Job language field | User language | Action |
|--------------------|---------------|--------|
| Explicit mismatch (e.g., Dutch) | English only | ❌ REMOVE |
| Explicit match (e.g., English) | English | ✅ KEEP |
| Multiple languages incl. English | English | ✅ KEEP |
| Missing / unknown | Any | ⚠️ KEEP + FLAG |

### Case-by-Case Examples

**Case 1 — Job explicitly requires Dutch**
```
job.language = "Dutch"
user.language = "English"
Result: ❌ Job is IMPOSSIBLE → Remove
```
This is a hard fact.

**Case 2 — Job explicitly says "English"**
```
job.language = "English"
user.language = "English"
Result: ✅ Keep
```

**Case 3 — Job says "Dutch OR English"**
```
job.languages = ["Dutch", "English"]
user.language = "English"
Result: ✅ Keep
```

**Case 4 — Job does NOT specify language (VERY COMMON)**

This is where LinkedIn fails.

```
job.language = null / missing
user.language = "English"

❌ Don't silently show it as English
❌ Don't silently hide it

✅ Keep the job
✅ Add flag: "Language not specified — may require local language"
```

### Why This Is Better Than LinkedIn

| LinkedIn | Our System |
|----------|------------|
| Shows Dutch jobs to English users without warning | Removes only what is truly impossible |
| Hides jobs unpredictably when metadata missing | Keeps ambiguity visible |
| Makes assumptions | Lets the user decide |

**This aligns with our principle: Explain uncertainty, don't hide it.**

---

## Remote / Hybrid / Onsite: The Other Physical Reality

**Why this matters:**

LinkedIn often:
- Shows "Remote" jobs that are actually country-restricted
- Shows onsite jobs without clarity
- Creates confusion about hybrid requirements

**Same pattern as language: filter explicit impossibility, flag uncertainty.**

### Remote/Location Decision Table

| Job data | User preference | Action |
|----------|-----------------|--------|
| Explicit onsite, wrong country | Any | ❌ REMOVE |
| Explicit remote, allowed region | Any | ✅ KEEP |
| Hybrid but location unclear | Any | ⚠️ KEEP + FLAG |
| Location missing | Any | ⚠️ KEEP + FLAG |

### UI Copy for Flags

- "Remote (region unclear)"
- "Hybrid — may require local presence"

**No inference. No guessing.**

---

## Salary: Explanation Only, NEVER Filter

**Why we stop here:**

Salary never makes a job impossible. It only affects desirability.

Filtering by salary:
- Hides negotiation opportunities
- Breaks discovery
- Is often wrong anyway

### Correct Handling

- ❌ Never filter
- ❌ Never infer
- ❌ Never rank hard
- ✅ Show range if present
- ✅ Flag if missing
- ✅ Explain mismatch if obvious

**Example flag:**
> "Salary not listed — may be below your target range"

That's enough.

---

## Where to STOP (Critical)

### DO handle (filter + flag pattern):
- **Language** - explicit mismatch = impossible
- **Location/Onsite** - physical impossibility
- **Remote ambiguity** - flag only, never filter

### DO NOT handle (explain only):
- **Salary** - preference, not fact
- **Culture** - subjective, weak signals
- **Personality** - subjective, people change
- **D&I** - subjective, context-dependent
- **Growth opportunities** - subjective

### Why these don't qualify:

These are subjective signals that:
- Often inferred from weak data
- People change preferences when context is right
- Would create semantic lies if filtered

**Example of what NOT to do:**
> ❌ "Remove introverts from fast-paced companies"

That would be a semantic lie.

**Correct use:**
> ✅ "Fast-paced environment — better for people who enjoy rapid iteration"

These belong in:
- Explanation
- Positioning
- Discovery nudges

**NOT in filtering.**

---

## The Complete Decision Table

| Dimension | Filter? | Flag? | Explain? |
|-----------|---------|-------|----------|
| **Language** | ✅ Yes (if explicit) | ✅ Yes | ✅ Yes |
| **Location (onsite)** | ✅ Yes | ✅ Yes | ✅ Yes |
| **Remote ambiguity** | ❌ No | ✅ Yes | ✅ Yes |
| **Salary** | ❌ No | ⚠️ Optional | ✅ Yes |
| **Visa** | ❌ No (default) | ⚠️ If needed | ✅ Yes |
| **Culture** | ❌ No | ❌ No | ✅ Yes |
| **Personality** | ❌ No | ❌ No | ✅ Yes |
| **D&I** | ❌ No | ❌ No | ✅ Yes |

**This is NOT overkill because:**
- No scoring added
- No ranking complexity added
- No new tiers added
- No assumptions made
- Same principle throughout: "Don't show impossible things, don't hide uncertain things"

---

## The Flow (Both Endpoints)

### FLOW A — /browse (user clicks "Matches")

```
User does NOT type anything.
They just want: "Show me companies that make sense for me."

STEP 1 — Read the profile
─────────────────────────
Load:
  • Role
  • Skills
  • Location
  • Language
  • Level
  • Preferences (salary, culture, etc.)

Nothing is "explicit". This is just who the user is.


STEP 2 — Find companies (broad)
───────────────────────────────
Database query:
  "Companies in places and industries that roughly align with user"

Example:
  • Amsterdam + nearby + remote
  • Tech + related industries

⚠️ Do NOT filter by preferences (salary, culture, etc.)
   Filtering too early hides options.


STEP 3 — Get all jobs from those companies
──────────────────────────────────────────
You now have a big list of jobs.
At this point, nothing is judged yet.


STEP 4 — REMOVE IMPOSSIBLE JOBS (most important step)
─────────────────────────────────────────────────────
This is where truth begins.

Remove jobs that the user CANNOT take:

  ❌ Job EXPLICITLY requires language user doesn't speak → REMOVE
  ❌ Job level far below/above user level → REMOVE
  ❌ Onsite job in wrong country → REMOVE

Handle uncertainty honestly (flag, don't filter):

  ⚠️ Job language unknown → KEEP + FLAG "Language not specified"
  ⚠️ Remote region unclear → KEEP + FLAG "Remote (region unclear)"
  ⚠️ Hybrid location unclear → KEEP + FLAG "May require local presence"
  ⚠️ Salary missing → KEEP + FLAG (optional) "Salary not listed"

DO NOT filter:
  ✅ Culture, personality, D&I → These go to EXPLANATION only

After this step:
  Every remaining job is at least POSSIBLE (or flagged uncertain).

This is what the old system did poorly.


STEP 5 — Classify each remaining job
────────────────────────────────────
Simple yes/no logic:

  Is this the user's role?
    → ROLE job

  Else: does it use the user's skills?
    → SKILLS job

  Else:
    → NOT RELEVANT

No points. No scores. No "kind of".
Each job goes into exactly ONE bucket.


STEP 6 — Decide company tier (summary only)
───────────────────────────────────────────
For each company:

  Has at least 1 ROLE job → Tier A
  Else has at least 1 SKILLS job → Tier B
  Else (but industry makes sense) → Tier C
  Else → don't show

This is just a summary:
  "What kind of opportunity is this company for you?"


STEP 7 — Add explanations and guidance (not filtering)
──────────────────────────────────────────────────────
Enrich each company card with:

  • Why you'd fit
  • What tradeoffs exist
  • How to position yourself
  • Culture / work-life / growth signals

IMPORTANT:
  These do NOT remove companies.
  They HELP the user decide.

Example:
  "Good fit technically, but fast-paced and low work-life balance."


STEP 8 — User optionally sorts or explores
──────────────────────────────────────────
User might say:
  "Show better work-life balance"
  "Show higher salary"

This:
  • Reorders
  • Highlights
  • Explains tradeoffs

It NEVER lies and NEVER hides truth.
```

---

### FLOW B — /chat (user types something)

```
User says: "Show me AI companies in London"

STEP 1 — Read the query
───────────────────────
Extract from text:
  • Industry = AI
  • Location = London

These are EXPLICIT.
They override the profile for SEARCH ONLY.


STEP 2 — Decide how much of the profile to use
──────────────────────────────────────────────
Default behavior:
  "Use my profile to judge relevance unless I say otherwise."

So you:
  • Use profile for FACTS (language, level)
  • Use profile for CLASSIFICATION (role, skills)

And you tell the user this clearly.


STEP 3 — Find companies based on the query
──────────────────────────────────────────
Database query:
  • AI companies
  • In London

Profile does NOT control this step.


STEP 4 — Get jobs from those companies
──────────────────────────────────────
Same as /browse.


STEP 5 — Remove impossible jobs (SAME AS /browse)
─────────────────────────────────────────────────
Same fact filters:
  • Language
  • Level
  • Location (onsite compatibility)

This step is IDENTICAL in both endpoints.


STEP 6 — Classify remaining jobs (SAME logic)
─────────────────────────────────────────────
Using:
  • User role (from profile)
  • User skills (from profile)

Even though the INDUSTRY came from the query,
the FIT still comes from the profile.


STEP 7 — Tier companies (SAME logic)
────────────────────────────────────
Tier A / B / C means the same thing as in /browse.
What changes is how you EXPLAIN it.


STEP 8 — Explain differently (exploration tone)
───────────────────────────────────────────────
In chat you say things like:

  "I'm using your QA background to assess job relevance.
   Want to see all jobs instead?"

If the user says "Don't use my profile":
  • Skip classification
  • Skip Tier A/B/C
  • Just show companies + total jobs
```

---

## The Difference Between Endpoints

| Aspect | /browse | /chat |
|--------|---------|-------|
| **Search source** | Profile | Query |
| **Fact filtering** | Profile | Profile |
| **Classification** | Profile | Profile |
| **Explanation tone** | Discovery | Exploration |

**The ONLY difference is where the SEARCH comes from.**

---

## Facts vs Preferences (Critical Distinction)

### Facts (filter when EXPLICIT, flag when UNKNOWN)

```python
FACTS = {
    "language": {
        "filter_when": "explicit_mismatch",  # Only filter if job REQUIRES different language
        "flag_when": "unknown",              # Flag if language not specified
        "reason": "Can't work if you don't speak the REQUIRED language"
    },
    "level": {
        "filter": True,
        "threshold": 2,  # Allow ±2 levels
        "reason": "Junior can't do VP job, VP won't take intern role"
    },
    "location": {
        "filter": True,  # For onsite jobs
        "reason": "Can't be onsite in another country"
    }
}
```

### NOT Facts (Visa - special case)

```python
VISA = {
    "filter": False,  # Not by default
    "behavior": "flag_and_warn",  # Show but warn user
    "explicit_filter": True  # Only filter if user explicitly asks
}
```

### Preferences (NEVER filter)

```python
PREFERENCES = {
    "salary": {"filter": False, "use_for": "ranking, explanation"},
    "culture": {"filter": False, "use_for": "explanation"},
    "work_life_balance": {"filter": False, "use_for": "ranking, explanation"},
    "growth": {"filter": False, "use_for": "explanation"},
    "personality_fit": {"filter": False, "use_for": "explanation"}
}
```

---

## Implementation

### Step 4 Code (Remove Impossible Jobs)

```python
def remove_impossible_jobs(jobs: List[Dict], user_profile: Dict) -> List[Dict]:
    """
    Remove jobs that are IMPOSSIBLE for the user.
    Flag jobs with uncertainty (don't hide them).

    Key principle: Filter only what is TRULY impossible.
                   Explain uncertainty, don't hide it.
    """
    possible_jobs = []

    user_language = user_profile.get("working_language_pref", "").lower()
    user_level = user_profile.get("career_level_key", "")
    user_location = user_profile.get("target_location", "")
    user_country = user_profile.get("target_country", "")

    for job in jobs:
        exclude = False
        exclude_reason = None

        # ─────────────────────────────────────────────────────────────
        # FACT 1: Language (only filter EXPLICIT mismatch)
        # ─────────────────────────────────────────────────────────────
        job_language = job.get("language")

        if job_language:
            # Job explicitly specifies language
            if not _is_language_compatible(job_language, user_language):
                exclude = True
                exclude_reason = f"Language required: {job_language}"
        else:
            # Language unknown — keep, but flag
            job["language_warning"] = "Language not specified — may require local language"

        # ─────────────────────────────────────────────────────────────
        # FACT 2: Level (allow ±2 levels)
        # ─────────────────────────────────────────────────────────────
        job_level = job.get("seniority", "")
        if job_level and user_level:
            if not _is_level_compatible(user_level, job_level, threshold=2):
                exclude = True
                exclude_reason = f"Level mismatch: {job_level} vs {user_level}"

        # ─────────────────────────────────────────────────────────────
        # FACT 3: Location / Remote / Hybrid
        # ─────────────────────────────────────────────────────────────
        job_location = job.get("location", "")
        job_arrangement = job.get("work_arrangement", "").lower()
        remote_region = job.get("remote_region", "")

        if "onsite" in job_arrangement:
            # Onsite: must be in user's reachable location
            if user_location and not _is_location_compatible(job_location, user_location):
                exclude = True
                exclude_reason = f"Onsite job in wrong location: {job_location}"

        elif "remote" in job_arrangement:
            # Remote: check if region is specified and compatible
            if remote_region:
                if not _is_region_compatible(remote_region, user_country):
                    exclude = True
                    exclude_reason = f"Remote job restricted to: {remote_region}"
            else:
                # Remote but region unclear — flag it
                job["location_warning"] = "Remote (region unclear)"

        elif "hybrid" in job_arrangement:
            # Hybrid: flag if location requirements unclear
            if not job_location:
                job["location_warning"] = "Hybrid — may require local presence"

        elif not job_arrangement:
            # Work arrangement missing entirely — flag it
            job["location_warning"] = "Work arrangement not specified"

        # ─────────────────────────────────────────────────────────────
        # NOT FACTS (never filter, optionally flag)
        # ─────────────────────────────────────────────────────────────
        # Salary: explanation only
        if not job.get("salary_range"):
            job["salary_warning"] = "Salary not listed"  # Optional flag

        # Culture, personality, D&I: NEVER filter, goes to explanation step

        if not exclude:
            possible_jobs.append(job)
        else:
            logger.debug(f"FACT FILTER: Removed '{job.get('title')}' - {exclude_reason}")

    logger.info(f"FACT FILTER: {len(possible_jobs)}/{len(jobs)} jobs are POSSIBLE")
    return possible_jobs


def _is_language_compatible(job_language: str, user_language: str) -> bool:
    """
    Check if user can work in the job's language.

    Handles:
    - Single language: "Dutch" → must match
    - Multiple languages: ["Dutch", "English"] → any match is OK
    - Case insensitive
    """
    job_lang_lower = job_language.lower() if isinstance(job_language, str) else None
    user_lang_lower = user_language.lower()

    # Handle multiple languages (list or comma-separated)
    if isinstance(job_language, list):
        job_languages = [lang.lower() for lang in job_language]
        return user_lang_lower in job_languages

    if "," in str(job_language):
        job_languages = [lang.strip().lower() for lang in job_language.split(",")]
        return user_lang_lower in job_languages

    # Single language comparison
    return job_lang_lower == user_lang_lower


def _is_region_compatible(remote_region: str, user_country: str) -> bool:
    """
    Check if user's country is within the remote job's allowed region.

    Examples:
    - "EMEA" includes "Netherlands", "Germany", "UK"
    - "US Only" excludes "Netherlands"
    - "EU" includes "Netherlands", excludes "US"
    """
    if not remote_region or not user_country:
        return True  # No restriction or no user country = allow

    region_lower = remote_region.lower()
    country_lower = user_country.lower()

    # Define region mappings (simplified)
    EMEA_COUNTRIES = ["netherlands", "germany", "uk", "france", "spain", "italy", ...]
    EU_COUNTRIES = ["netherlands", "germany", "france", "spain", "italy", ...]
    US_REGIONS = ["us", "usa", "united states"]

    if "emea" in region_lower:
        return country_lower in EMEA_COUNTRIES
    if "eu" in region_lower:
        return country_lower in EU_COUNTRIES
    if any(us in region_lower for us in ["us only", "usa only", "united states"]):
        return country_lower in US_REGIONS

    # Default: check if country mentioned in region string
    return country_lower in region_lower
```

---

## Files to Modify

| File | Change |
|------|--------|
| `backend/services/search/job_matching_service.py` | Add `remove_impossible_jobs()` as Step 4 |
| `backend/services/tiering/company_tiering_service.py` | Call fact filter before classification |

---

## What We're NOT Doing

| Old Approach | Why Wrong |
|--------------|-----------|
| Three-tier constraint hierarchy | Over-engineered |
| `explicit_fields` for facts | Facts are facts, always apply |
| Level/language as soft scoring | They're facts, not preferences |
| Visa as default hard filter | Only small % of users need it |
| Preferences filtering jobs | Preferences explain, never filter |
| **LinkedIn: Show foreign jobs without warning** | Violates user trust |
| **LinkedIn: Hide jobs when metadata missing** | Over-filters, loses opportunities |
| **Assume unknown language = English** | Silent assumption, not honest |

---

## Summary

```
For both endpoints, always:

1. Find companies
2. Get jobs
3. Remove IMPOSSIBLE jobs (facts: explicit language mismatch, level, location)
   Flag uncertain jobs (language unknown → keep but warn)
4. Classify what remains (ROLE | SKILLS | NONE)
5. Summarize by company (Tier A | B | C)
6. Explain, don't manipulate (preferences guide, never filter)

Key principle:
  Filter only what is TRULY impossible.
  Explain uncertainty, don't hide it.

The only difference:
  /browse = profile-first discovery
  /chat = query-first exploration
```

---

## Open Question: Visa UX

Visa needs separate design thinking:

1. **Option A**: Toggle in /browse UI - "Only show visa sponsors"
2. **Option B**: Flag in company cards - "⚠️ May not sponsor visa"
3. **Option C**: Detect from /chat query - "companies that sponsor visa"
4. **Option D**: Profile setting - "I need visa sponsorship" → enables filtering

Recommendation: Start with **Option B** (flag/warn) + **Option C** (query detection). Don't hide companies, just inform.
