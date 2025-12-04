# Extraction Fields vs Profile Fields Comparison

## ✅ IMPORTANT CLARIFICATION

**Extraction fields and Profile fields serve DIFFERENT purposes:**

1. **Extraction Fields**: Used for search context and conversation memory (NOT saved to database)
2. **Profile Fields**: User's saved profile data in database (27 fields)

---

## EXTRACTION FIELDS (Search Context Only)

**Location**: `backend/graph/nodes/extraction/extraction.py` lines 768-779

### Fields Extracted from User Queries:
```json
{
  "intent": "string",
  "confidence": "number",
  "entities": {
    "target_industry": "string or null",
    "location": "string or null",
    "target_company_type": "string or null",
    "current_role": "string or null",
    "target_role": "string or null",
    "years_experience": "string or null",
    "skills": "array or null",
    "education": "string or null",
    "current_company": "string or null",
    "company": "string or null"
  }
}
```

**Total**: ~10 searchable fields

**Purpose**:
- Extract search criteria from natural language queries
- Build search context for company matching
- Store in conversation state (memory)
- **NOT automatically saved to user profile database**

---

## PROFILE FIELDS (User's Saved Profile - 27 Fields)

**Locations**:
- Frontend: `components/profile/ProfileModal.tsx` line 23
- Backend Pydantic: `models/profile.py` lines 219-260
- Database: `user_profiles` table

### Essential Info (10 fields):
1. target_role
2. target_industry
3. target_company_type
4. target_location
5. min_salary_fulltime
6. min_salary_parttime
7. availability_to_start
8. preferred_hours_per_week
9. visa_sponsorship_required
10. working_language_pref

### Career Priorities (6 fields):
11. purpose_culture_priority
12. diversity_inclusion_priority
13. career_growth_priority
14. work_life_balance_priority
15. tech_stack_priority
16. location_flexibility_priority

### Soft Skills (4 fields):
17. communication_style
18. teamwork_leadership
19. adaptability_creativity
20. personality_type

### Resume Data (7 fields):
21. current_role
22. resume_full_name
23. resume_email
24. resume_education
25. resume_work_experience
26. resume_skills
27. resume_certifications

**Purpose**:
- User's permanent profile data
- Saved to database via ProfileModal
- Used for portfolio generation
- **Only updated via manual save in ProfileModal**

---

## FIELD OVERLAP ANALYSIS

### ✅ Fields That Match (Used in Both)

| Extraction Field | Profile Field | Match | Notes |
|-----------------|---------------|-------|-------|
| `target_industry` | `target_industry` | ✅ | Same name, same purpose |
| `target_role` | `target_role` | ✅ | Same name, same purpose |
| `target_company_type` | `target_company_type` | ✅ | Same name, same purpose (company size/stage) |
| `current_role` | `current_role` | ✅ | Same name, same purpose |
| `skills` | `resume_skills` | ⚠️ | Different names but same concept |
| `education` | `resume_education` | ⚠️ | Different names/formats |

### ❌ Extraction-Only Fields (NOT in Profile)

| Field | Why Not in Profile | Purpose |
|-------|-------------------|---------|
| `location` | Profile has `target_location` instead | Search context |
| `years_experience` | Not in 27-field profile | Search ranking |
| `current_company` | Not in 27-field profile | Context only |
| `company` | Not in 27-field profile | Specific company search |

### ❌ Profile-Only Fields (NOT Extracted)

These 17 fields are ONLY in profile, never extracted from chat:

**Essential (6):**
- `target_location` (extraction uses `location`)
- `min_salary_fulltime`
- `min_salary_parttime`
- `availability_to_start`
- `preferred_hours_per_week`
- `visa_sponsorship_required`
- `working_language_pref`

**Career Priorities (6):**
- All 6 priority fields (user must use sliders in ProfileModal)

**Soft Skills (4):**
- All 4 soft skill fields (user must fill in ProfileModal)

**Resume (1):**
- `resume_certifications` (not extracted from chat)

---

## DATA FLOW CLARIFICATION

### ❌ OLD (REMOVED) - Auto-Save from Chat:
```
User chat → LLM extraction → pending_profile_suggestions → approval → database
                ↑
         REMOVED in commit 5200b3c
```

### ✅ CURRENT - Manual Profile Save Only:
```
User fills ProfileModal (27 fields)
  → Clicks Save
    → PUT /user/profile
      → Database saves 27 fields

Separately:
User chat query
  → LLM extracts search fields (~10 fields)
    → Used for search context
      → Stored in conversation state (memory)
        → NOT saved to profile database
```

---

## VERIFICATION QUESTIONS & ANSWERS

### Q: "Should extraction fields match profile fields?"

**A: NO - They serve different purposes:**

1. **Extraction fields**:
   - Extract search intent from natural language
   - Build search context
   - Temporary (conversation memory only)
   - ~10 fields focused on search criteria

2. **Profile fields**:
   - User's permanent profile
   - Manually filled in ProfileModal
   - Saved to database
   - 27 comprehensive fields

### Q: "Why doesn't extraction have all 27 profile fields?"

**A: Because users don't mention all profile details in chat queries!**

Users say:
- ✅ "Show me fintech companies in Amsterdam" → Extracts `target_industry`, `location`
- ❌ They don't say: "My work-life balance priority is 4/5 and my communication style is collaborative"

Those detailed profile fields are filled in the ProfileModal, not extracted from chat.

### Q: "Why do some fields have different names?"

**A: Different contexts:**
- Extraction `location` vs Profile `target_location` - same concept, different naming
- Extraction `skills` vs Profile `resume_skills` - distinguishes resume skills from search keywords

---

## ✅ ALIGNMENT VERIFICATION

### Extraction → Search Context:
✅ Extraction fields are correctly used for:
- Building search queries
- Filtering company results
- Conversation memory
- Contextual understanding

### Profile → Database/Portfolio:
✅ Profile fields are correctly used for:
- User's permanent profile
- Portfolio generation
- Profile completeness tracking
- Manual profile management

### No Auto-Save Pollution:
✅ Extraction does NOT automatically save to profile
✅ Profile is ONLY updated via ProfileModal save button
✅ Clean separation of concerns

---

## CONCLUSION

**Status**: ✅ **CORRECTLY SEPARATED**

The extraction fields and profile fields are **intentionally different** because they serve different purposes:

1. **Extraction**: ~10 search-focused fields for conversation context
2. **Profile**: 27 comprehensive fields for user's permanent profile

**This is the correct design.** They should NOT match 1:1.

**No changes needed.**
