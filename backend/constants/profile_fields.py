# Canonical user_profiles column names — verified against live Supabase 2026-04-01.
#
# This is the SINGLE SOURCE OF TRUTH for user_profiles field names.
# Code that reads from user_profiles dicts MUST use these names.
#
# Common mistakes (DO NOT USE):
#   "skills"             → use RESUME_SKILLS ("resume_skills")
#   "education"          → use RESUME_EDUCATION ("resume_education")
#   "working_languages"  → use WORKING_LANGUAGE_PREF ("working_language_pref")
#   "current_industry"   → use TARGET_INDUSTRY ("target_industry")
#   "preferred_location" → use TARGET_LOCATION ("target_location")
#   "career_level"       → NOT a DB column; derived at runtime by LLM extraction
#   "experience_level"   → does not exist
#   "technical_background" → does not exist

# Profile identity
CURRENT_ROLE = "current_role"
TARGET_ROLE = "target_role"

# Skills & education
RESUME_SKILLS = "resume_skills"
RESUME_EDUCATION = "resume_education"
RESUME_WORK_EXPERIENCE = "resume_work_experience"

# Preferences
TARGET_INDUSTRY = "target_industry"
TARGET_LOCATION = "target_location"
TARGET_SALARY = "target_salary"
REMOTE_PREFERENCE = "remote_preference"
WORKING_LANGUAGE_PREF = "working_language_pref"
VISA_SPONSORSHIP_REQUIRED = "visa_sponsorship_required"

# Non-existent columns that are commonly confused with real ones.
# These are pipeline/extraction fields, NOT user_profiles columns.
PHANTOM_FIELDS = frozenset({
    "skills",
    "education",
    "working_languages",
    "current_industry",
    "preferred_location",
    "career_level",
    "experience_level",
    "technical_background",
})
