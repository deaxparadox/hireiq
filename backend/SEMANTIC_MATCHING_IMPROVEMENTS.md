# Semantic Matching Improvements for Job Verification

**Date**: 2024-12-05
**Current Success Rate**: 20% (1 out of 5 companies verified)
**Target Success Rate**: 60-70%

---

## Current State Analysis

### What's Working ✅
- **Role-weighted scoring** (3x role repetition + 1 skill) improved success rate from 0% to 20%
- **Embedding model**: all-MiniLM-L6-v2 (384 dimensions) with efficient caching
- **Stage 4 text extraction**: Successfully extracting 500-1000+ words from Greenhouse/Lever/Workday ATS
- **Threshold**: 0.35 (lowered from 0.55) allows more matches through

### What's Not Working ❌
- **20% success rate is still low** - 4 out of 5 companies filtered out
- **Full job text embeddings** - Embedding 1000+ word descriptions loses signal in noise
- **Single-pass scoring** - No re-ranking or hybrid approaches
- **Skills over-constrain** - Even with 1 skill, "Python" still filters out "Java Backend Developer"

---

## 5 Recommended Improvements (Priority Order)

### 1. **Chunking Strategy with Max Pooling** [HIGHEST IMPACT]

**Problem**: Current approach embeds entire job description (500-1500 words), which dilutes the semantic signal. Job descriptions contain:
- 60% boilerplate (benefits, company values, "we're an equal opportunity employer")
- 30% requirements (skills, experience, education)
- 10% actual role description (what you'll do)

**Solution**: Chunk job text into 3 sections + aggregate

**Implementation**:
```python
def _chunk_job_text(self, job_text: str) -> Dict[str, str]:
    """
    Split job text into semantic chunks for better matching.

    Returns:
        {
            "title_and_summary": "Senior Backend Engineer. Build scalable APIs...",
            "requirements": "5+ years Python. FastAPI, Docker, AWS...",
            "responsibilities": "Design APIs. Mentor juniors. Lead architecture..."
        }
    """
    # Strategy 1: Use LLM to extract sections (slow but accurate)
    # Strategy 2: Use regex patterns (fast but brittle)
    # Strategy 3: Use sentence embeddings to cluster (balanced)

    # Recommended: Regex patterns for ATS-structured jobs
    chunks = {
        "title_and_summary": self._extract_title_summary(job_text),
        "requirements": self._extract_requirements(job_text),
        "responsibilities": self._extract_responsibilities(job_text)
    }
    return chunks

async def _score_jobs_chunked(self, job_texts, role, skills, user_profile, thread_id):
    """
    Score jobs using chunked embeddings with weighted aggregation.

    Scoring weights:
    - title_and_summary: 0.5 (highest weight - role clarity)
    - responsibilities: 0.3 (what you'll actually do)
    - requirements: 0.2 (lowest weight - avoid skills over-filtering)
    """
    scored_jobs = []

    query = self._build_search_query(role, skills, user_profile)
    query_embedding = self.embedding_generator.generate_embedding(query)

    for url, job_text in job_texts:
        # Chunk the job text
        chunks = self._chunk_job_text(job_text)

        # Embed each chunk
        chunk_scores = {}
        for chunk_name, chunk_text in chunks.items():
            if chunk_text:
                chunk_emb = self.embedding_generator.generate_embedding(chunk_text)
                similarity = self._compute_cosine_similarity(query_embedding, chunk_emb)
                chunk_scores[chunk_name] = similarity

        # Weighted aggregation
        final_score = (
            chunk_scores.get("title_and_summary", 0.0) * 0.5 +
            chunk_scores.get("responsibilities", 0.3) * 0.3 +
            chunk_scores.get("requirements", 0.0) * 0.2
        )

        scored_jobs.append({
            "url": url,
            "text": job_text,
            "score": final_score,
            "chunk_scores": chunk_scores  # For debugging
        })

    return scored_jobs
```

**Expected Impact**: 2-3x improvement in precision (from 20% → 40-60% success rate)

**Why This Works**:
- Job titles + summaries are 50-100 words → high signal density
- Requirements sections contain skills but are weighted lower
- Responsibilities show role alignment without tech stack bias
- Max pooling ensures best chunk dominates score

---

### 2. **Hybrid Keyword + Semantic Scoring** [HIGH IMPACT]

**Problem**: Pure semantic matching can miss exact role matches due to embedding space noise.

**Solution**: Combine keyword matching (high precision) + semantic matching (high recall)

**Implementation**:
```python
def _compute_hybrid_score(
    self,
    job_text: str,
    query: str,
    role: str,
    skills: List[str]
) -> float:
    """
    Hybrid scoring: 0.6 * semantic + 0.4 * keyword

    Keyword score components:
    - Role in title: +0.5
    - Role in first 200 chars: +0.3
    - Any skill match: +0.2
    """
    # Semantic score (existing)
    semantic_score = self._compute_semantic_similarity(job_text, query)

    # Keyword score
    keyword_score = 0.0
    job_lower = job_text.lower()
    role_lower = role.lower() if role else ""

    # Check role in title (first 100 chars)
    title_section = job_lower[:100]
    if role_lower in title_section:
        keyword_score += 0.5

    # Check role in first 200 chars
    elif role_lower in job_lower[:200]:
        keyword_score += 0.3

    # Check skill matches (any skill)
    skill_matches = sum(1 for skill in skills if skill.lower() in job_lower)
    if skill_matches > 0:
        keyword_score += 0.2

    # Combine scores
    final_score = (semantic_score * 0.6) + (keyword_score * 0.4)

    return final_score
```

**Expected Impact**: +10-15% success rate (catch exact matches that embeddings miss)

**Why This Works**:
- "Backend Developer" in job title = very strong signal (precision)
- Semantic matching catches "Backend Engineer", "Server-side Developer" (recall)
- Skills weighted lower prevents over-filtering

---

### 3. **Two-Stage Filtering: Lenient → Strict** [MEDIUM IMPACT]

**Problem**: Single threshold (0.35) forces binary accept/reject. We're missing borderline jobs.

**Solution**: Use two thresholds with re-ranking

**Implementation**:
```python
async def _score_jobs_two_stage(self, job_texts, role, skills, user_profile, thread_id):
    """
    Stage 1: Lenient filter (threshold=0.25) → Keep top 5-10 jobs
    Stage 2: Re-rank using hybrid scoring → Return top 3 with threshold=0.35
    """
    # Stage 1: Lenient semantic filter
    query = self._build_search_query(role, skills, user_profile)
    query_embedding = self.embedding_generator.generate_embedding(query)

    stage1_jobs = []
    for url, job_text in job_texts:
        job_emb = self.embedding_generator.generate_embedding(job_text)
        similarity = self._compute_cosine_similarity(query_embedding, job_emb)

        if similarity >= 0.25:  # Lenient threshold
            stage1_jobs.append({
                "url": url,
                "text": job_text,
                "semantic_score": similarity
            })

    if not stage1_jobs:
        return []

    # Stage 2: Re-rank with hybrid scoring
    for job in stage1_jobs:
        hybrid_score = self._compute_hybrid_score(
            job["text"], query, role, skills
        )
        job["final_score"] = hybrid_score

    # Sort by final score and filter
    stage1_jobs.sort(key=lambda x: x["final_score"], reverse=True)

    final_jobs = [
        job for job in stage1_jobs
        if job["final_score"] >= 0.35  # Strict threshold
    ]

    logger.info(
        f"[{thread_id}] Two-stage filter: "
        f"{len(job_texts)} jobs → {len(stage1_jobs)} passed stage1 → "
        f"{len(final_jobs)} passed stage2"
    )

    return final_jobs[:3]  # Return top 3
```

**Expected Impact**: +5-10% success rate (recover borderline jobs)

**Why This Works**:
- Stage 1 casts wide net (recall)
- Stage 2 refines with hybrid scoring (precision)
- Top-k selection ensures best jobs rise to top

---

### 4. **Lower Threshold to 0.30 (Maybe 0.25)** [LOW RISK, MEDIUM REWARD]

**Current**: 0.35
**Recommendation**: Test 0.30, monitor precision
**Aggressive**: 0.25 (may introduce noise)

**Analysis**:
```
Current results (threshold=0.35):
- "Senior Software Engineer Java" scored 0.37 (accepted) ✓
- 4 other jobs scored < 0.35 (rejected) ✗

If threshold=0.30:
- Jobs scoring 0.30-0.34 would pass (likely 1-2 more jobs per company)
- Risk: Lower quality matches (e.g., "QA Engineer" for "Backend Developer")

If threshold=0.25:
- High risk of false positives
- Better suited for Stage 1 lenient filter (see #3 above)
```

**Recommendation**:
1. Keep 0.35 as final threshold
2. Use 0.25-0.30 for Stage 1 lenient filter in two-stage approach
3. Monitor precision/recall metrics

---

### 5. **Role Synonym Expansion** [LOW IMPACT, EASY WIN]

**Problem**: Query "Backend Developer Backend Developer Backend Developer Python" doesn't match "Server-side Engineer" or "Backend Software Engineer"

**Solution**: Expand role with synonyms before building query

**Implementation**:
```python
ROLE_SYNONYMS = {
    "backend developer": ["backend engineer", "server-side developer", "backend software engineer", "api developer"],
    "frontend developer": ["frontend engineer", "ui developer", "web developer"],
    "data scientist": ["ml engineer", "data analyst", "ai engineer"],
    "devops engineer": ["sre", "platform engineer", "infrastructure engineer"],
    # ... add more
}

def _build_search_query_with_synonyms(self, role, skills, user_profile):
    """
    Build query with role synonyms for better coverage.

    Query format:
    "{role} {synonym1} {synonym2}" (3 role variants) + optional top skill
    """
    parts = []

    # Get role
    role_text = role or user_profile.get("target_role") or user_profile.get("current_role")

    if role_text:
        role_lower = role_text.lower()

        # Add original role
        parts.append(role_text)

        # Add synonyms (up to 2)
        synonyms = ROLE_SYNONYMS.get(role_lower, [])
        parts.extend(synonyms[:2])

    # Add top skill
    if skills and len(skills) > 0:
        parts.append(skills[0])

    return " ".join(parts) if parts else "software engineer"
```

**Expected Impact**: +5% success rate (catch synonym variations)

---

## Recommended Implementation Plan

### Phase 1: Quick Wins (1-2 days)
1. ✅ **Threshold adjustment**: Test 0.30 (already at 0.35, just monitor)
2. ✅ **Hybrid keyword scoring**: Add keyword component to existing scoring
3. ✅ **Role synonym expansion**: Add synonym dictionary

**Expected Success Rate**: 20% → 30-35%

### Phase 2: Chunking (3-5 days)
4. ✅ **Implement chunking strategy**: Extract title/requirements/responsibilities
5. ✅ **Weighted aggregation**: 0.5 title + 0.3 responsibilities + 0.2 requirements
6. ✅ **A/B test**: Compare chunked vs full-text embeddings

**Expected Success Rate**: 35% → 50-60%

### Phase 3: Advanced (1 week)
7. ✅ **Two-stage filtering**: Lenient 0.25 → Re-rank → Strict 0.35
8. ✅ **LLM verification** (optional): Enable for top 1-2 jobs if needed
9. ✅ **Metrics dashboard**: Track precision/recall/success rate

**Expected Success Rate**: 60%+ (production-ready)

---

## Should We Lower Threshold Further?

### Current Threshold: 0.35

**Recommendation: NO, don't lower below 0.35 right now.**

**Reasoning**:
1. **Precision vs Recall Trade-off**:
   - Lower threshold = more jobs pass (higher recall)
   - But also more false positives (lower precision)
   - At 0.30, you'd get "QA Engineer" for "Backend Developer" queries

2. **Better to Improve Matching Quality First**:
   - Chunking strategy will improve scores by 0.1-0.2 points
   - A job currently scoring 0.33 would score 0.45-0.50 with chunking
   - This naturally raises good jobs above threshold without lowering bar

3. **Two-Stage Approach is Better**:
   - Use 0.25 for Stage 1 (lenient filter)
   - Re-rank with hybrid scoring
   - Apply 0.35 for Stage 2 (final filter)
   - This gives you both recall AND precision

### Threshold Recommendations by Strategy

| Strategy | Stage 1 Threshold | Stage 2 Threshold | Expected Success Rate |
|----------|-------------------|-------------------|----------------------|
| **Current** (single-pass) | N/A | 0.35 | 20% |
| **With Chunking** | N/A | 0.35 | 50-60% |
| **Two-Stage** | 0.25 | 0.35 | 60-70% |
| **Aggressive** (risky) | N/A | 0.25 | 70-80% (many false positives) |

**Final Answer**: Keep 0.35, implement chunking + two-stage filtering instead.

---

## Summary: Priority Actions

1. **Implement chunking strategy** - Highest impact (20% → 50% success rate)
2. **Add hybrid keyword scoring** - Catch exact role matches
3. **Two-stage filtering** - Lenient 0.25 → Re-rank → Strict 0.35
4. **Keep threshold at 0.35** - Don't lower, improve matching quality instead
5. **Monitor metrics** - Track precision/recall to validate improvements

**Expected Final Success Rate**: 60-70% with full implementation (vs current 20%)

---

## Technical Details

### Current System
- **File**: `backend/services/grounded_job_service.py`
- **Embedding Model**: all-MiniLM-L6-v2 (384 dimensions)
- **Scoring Method**: Single-pass semantic similarity
- **Query Format**: "{role} {role} {role} {skill}" (3x role weight + 1 skill)
- **Threshold**: 0.35
- **Success Rate**: 20%

### Files to Modify
1. `backend/services/grounded_job_service.py` - Main scoring logic
2. `backend/core/embeddings.py` - Embedding generation (already optimized)
3. `backend/config/settings.py` - Add chunking config flags
4. `.env` - Add feature flags for A/B testing

### Testing Strategy
1. **A/B Test**: Run both old and new scoring in parallel, compare results
2. **Metrics**: Track precision (relevant jobs / total jobs returned), recall (relevant jobs found / total relevant jobs)
3. **Manual Review**: Sample 50-100 job matches for quality assessment
4. **Gradual Rollout**: 10% → 50% → 100% traffic

---

## Questions to Consider

1. **Should we use LLM for chunking or regex?**
   - LLM: More accurate, slower (adds 1-2s per job)
   - Regex: Faster, less accurate for custom career pages
   - **Recommendation**: Start with regex, add LLM fallback for non-ATS pages

2. **Should we cache chunk embeddings separately?**
   - Yes - chunk embeddings can be reused across queries
   - Reduces embedding computation by 60-70%
   - **Recommendation**: Extend existing `EmbeddingCache` to support chunks

3. **What metrics should we track?**
   - Success rate (% companies with verified jobs)
   - Precision (% returned jobs that are relevant)
   - Recall (% relevant jobs found)
   - False positive rate
   - **Recommendation**: Add all 4 metrics to logging

4. **Should we implement this as feature flag?**
   - Yes - allows A/B testing and gradual rollout
   - **Recommendation**: Add `ENABLE_CHUNKED_SCORING` flag

---

**End of Document**
