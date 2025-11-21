# Supabase Companies Table Schema Reference

**Total Fields:** 47 enriched fields

## ✅ Confirmed Existing Columns

Based on your provided schema, these are the ONLY columns that exist:

### Core Company Information (8 fields)
1. `id` - uuid (Primary Key)
2. `name` - text
3. `website` - text
4. `description` - text
5. `location` - text
6. `industry` - text (single, legacy)
7. `industries` - text[] (array, primary)
8. `logo_url` - text

### Company Metrics (6 fields)
9. `employee_count` - integer
10. `headcount_growth_rate` - numeric
11. `year_founded` - integer
12. `company_age_years` - integer
13. `revenue_range` - text
14. `revenue_growth_rate` - numeric

### Work Environment (5 fields)
15. `work_env_type` - text (remote/hybrid/onsite)
16. `remote_work_policy` - text
17. `office_locations` - text[]
18. `primary_office_location` - text
19. `has_multiple_offices` - boolean

### Funding & Financial (5 fields)
20. `funding_status` - jsonb {stage, amount, date, investors}
21. `latest_funding_stage` - text
22. `total_funding_usd` - numeric
23. `last_funding_date` - date
24. `valuation_usd` - numeric

### Technology & Innovation (4 fields)
25. `tech_stack` - text[]
26. `tech_categories` - text[]
27. `ai_adoption_level` - text
28. `uses_ai_ml` - boolean

### Reputation & Culture (5 fields)
29. `review_scores` - jsonb {overall, culture, wlb, compensation, career, management}
30. `glassdoor_rating` - numeric
31. `culture_tags` - text[]
32. `company_values` - text[]
33. `dei_initiatives` - text[]

### Hiring & Careers (6 fields)
34. `active_job_count` - integer
35. `hiring_velocity` - text
36. `common_job_titles` - text[]
37. `career_growth_rating` - numeric
38. `learning_opportunities` - text[]
39. `promotion_rate` - numeric

### Compensation & Benefits (4 fields)
40. `salary_ranges` - jsonb {role: {min, max, currency}}
41. `compensation_competitiveness_score` - numeric
42. `benefits_highlights` - text[]
43. `equity_offering` - text

### Metadata (4 fields)
44. `created_at` - timestamp
45. `updated_at` - timestamp
46. `data_quality_score` - numeric
47. `data_last_updated` - timestamp

---

## ❌ NON-EXISTENT Columns (DO NOT USE)

These columns DO NOT exist in the Supabase schema and will cause errors:

1. **`tags`** - Does not exist (previously used in search queries)
2. **`tags_public`** - Does not exist (attempted replacement for tags)
3. **`product_or_technology_area`** - Does not exist (used in fuzzy/semantic search)
4. **`employees`** - Does not exist (use `employee_count` instead)
5. **`valuation`** - Does not exist (use `valuation_usd` instead)
6. **`funding_stage`** - Does not exist (use `latest_funding_stage` or `funding_status.stage`)
7. **`glassdoor_rating`** - EXISTS but stored in `review_scores.overall`
8. **`remote_policy`** - Does not exist (use `remote_work_policy` instead)
9. **`growth_rate`** - Does not exist (use `headcount_growth_rate` or `revenue_growth_rate`)

---

## 🔄 Field Name Mappings

If code references old field names, map them to new ones:

| Old/Common Name | Correct Supabase Column | Type |
|-----------------|-------------------------|------|
| `employees` | `employee_count` | integer |
| `valuation` | `valuation_usd` | numeric |
| `funding_stage` | `latest_funding_stage` | text |
| `funding_stage` (detailed) | `funding_status.stage` | jsonb field |
| `tags` | ❌ Remove (no replacement) | N/A |
| `product_or_technology_area` | ❌ Remove (no replacement) | N/A |
| `remote_policy` | `remote_work_policy` | text |
| `growth_rate` | `headcount_growth_rate` or `revenue_growth_rate` | numeric |

---

## 📝 Notes for Developers

1. **Array Fields**: `industries`, `tech_stack`, `office_locations`, `culture_tags`, etc. use PostgreSQL array syntax
   - Query with: `industries.cs.{value}` (contains)
   - Or: `industries@>.['value']` (array contains)

2. **JSONB Fields**: `funding_status`, `review_scores`, `salary_ranges`
   - Access with: `funding_status->>'stage'`
   - Or Python: `company['funding_status']['stage']`

3. **Text Search**: Only search these text fields:
   - `name`
   - `description`
   - `industries` (array)
   - `location`
   - `tech_stack` (array)

4. **DO NOT** try to search non-existent fields or you'll get PostgreSQL error 42703

---

Generated: November 21, 2025
