Voice Bot Onboarding - Upwork Job Specification

Project Type: Voice AI Development
Timeline POC: 2 days (8 hours/Day)
Total Project: 60-80 hours (As discussed)
Note: The sooner you are able to finish it with quality, it will give us clear indication of your capabilities to offload some more technical work to you from our project.


PROJECT OVERVIEW

Build a conversational voice bot for user onboarding in a career advisor platform. The bot conducts natural voice conversations to collect user profile information.

Key differentiator: The conversation includes hidden capability assessments (like Mercor.com) to verify user skills - without the user knowing they're being tested.


REFERENCE APPLICATIONS

Please study these before bidding:

- jackandjill.ai - Conversational flow, natural pauses
- meetdex.ai - Voice quality, interruption handling
- mercor.com - Hidden skill assessment approach


CORE REQUIREMENTS

Voice Quality:
- Natural conversation, not robotic scripts
- Barge-in handling - pause when user starts speaking
- Handle "wait", "go back", "repeat that"
- Professional but friendly tone


DATA TO COLLECT (27 Fields)

The bot must collect these fields through natural conversation.


Identity & Contact (2 fields)

Field                  | Type    | Example Question              | Example Value
-----------------------|---------|-------------------------------|------------------
resume_full_name       | varchar | "What's your name?"           | "R Sharma"
resume_email           | varchar | "Best email to reach you?"    | "john@example.com"


Career Goals (4 fields)

Field                  | Type    | Example Question                              | Example Value
-----------------------|---------|-----------------------------------------------|---------------------
target_role            | varchar | "What role are you looking for?"              | "Software Engineer"
target_industry        | varchar | "Which industries interest you?"              | "Artificial Intelligence"
target_company_type    | varchar | "Startup, scaleup, mid-sized, or enterprise?" | "startup"
target_location        | varchar | "Where would you like to work?"               | "London"


Current Situation (1 field)

Field                  | Type    | Example Question              | Example Value
-----------------------|---------|-------------------------------|------------------
current_role           | varchar | "What do you currently do?"   | "Developer"


Compensation & Availability (5 fields)

Field                     | Type    | Example Question                            | Example Value
--------------------------|---------|---------------------------------------------|------------------
min_salary_fulltime       | integer | "What's your minimum annual salary?"        | 83997
min_salary_parttime       | integer | "What's your minimum hourly rate?"          | 50
preferred_hours_per_week  | integer | "How many hours per week?"                  | 40
availability_to_start     | varchar | "When could you start?"                     | "1_month"
visa_sponsorship_required | varchar | "Do you need visa sponsorship?"             | "yes" or "no"

Valid values for availability_to_start: "immediately", "2_weeks", "1_month", "2_months", "3_months"


Language (1 field)

Field                  | Type    | Example Question                       | Example Value
-----------------------|---------|----------------------------------------|------------------
working_language_pref  | varchar | "What's your preferred working language?" | "English"


Career Priorities (6 fields)

Field                          | Type    | Question                                    | Example Value
-------------------------------|---------|---------------------------------------------|---------------------
work_life_balance_priority     | varchar | "How important is work-life balance?"       | "Important"
career_growth_priority         | varchar | "How much do you prioritize career growth?" | "Very important"
tech_stack_priority            | varchar | "Does the tech stack matter to you?"        | "Moderately important"
diversity_inclusion_priority   | varchar | "How important is diversity & inclusion?"   | "Important"
purpose_culture_priority       | varchar | "Do you care about company mission/values?" | "Slightly important"
location_flexibility_priority  | varchar | "How important is remote/hybrid flexibility?"| "Important"

Valid values: "Not important", "Slightly important", "Moderately important", "Important", "Very important"


Soft Skills (4 fields - derive from conversation)

Field                   | Type    | How to Derive              | Example Value
------------------------|---------|----------------------------|--------------------------------
communication_style     | varchar | Infer from conversation    | "Direct and clear, Transparent"
teamwork_leadership     | varchar | Ask behavioral question    | "Lead by example, communication"
adaptability_creativity | varchar | Infer from scenarios       | "Quick to learn new technologies"
personality_type        | varchar | Optional MBTI-style        | "ENFP"


Resume Data (4 fields)

Field                   | Type  | Structure
------------------------|-------|------------------------------------------------------------------
resume_education        | jsonb | [{"degree": "MSc", "field": "CS", "institution": "MIT", "year": 2020}]
resume_work_experience  | jsonb | [{"title": "Engineer", "company": "Google", "years": 3, "highlights": [...]}]
resume_skills           | ARRAY | ["Python", "DevOps", "machine learning", "AI"]
resume_certifications   | jsonb | [{"name": "AWS Solutions Architect", "year": 2023}]


System Fields (DO NOT COLLECT - Auto-generated)

Field                | Type
---------------------|----------
id                   | uuid
user_id              | uuid
created_at           | timestamp
updated_at           | timestamp
last_active          | timestamp
last_sync            | timestamp
sync_version         | integer
role                 | text
profile_completeness | numeric
confidence_scores    | jsonb


HIDDEN ASSESSMENT

Make assessments feel like natural conversation, NOT a test:

1. Communication Quality - Automatically measure clarity, confidence, filler words
2. Skill Verification - "Tell me about a challenging project" -> Assess depth
3. Consistency - Ask similar questions differently, flag inconsistencies


INTEGRATION

Database: Supabase (PostgreSQL)
Table: user_profiles

API Endpoint (We Provide):

PUT /api/user/profile
Authorization: Bearer <supabase_jwt>
Content-Type: application/json

{
  "current_role": "Software Engineer",
  "target_role": "Senior Engineer",
  "target_industry": "Fintech",
  "min_salary_fulltime": 85000,
  ...
  "assessment_scores": {
    "communication_clarity": 0.85,
    "technical_depth": 0.72,
    "overall_credibility": 0.79
  }
}

Storage approach: Real-time upsert (save each field as captured, not at end)


CONVERSATION EXAMPLE

BOT: "Hi! Let's find your next opportunity. What do you currently do?"

USER: "I'm a software engineer at a startup"

BOT: "Great! What kind of role are you looking for next?"

USER: "I want to move into machine learning"

BOT: "Nice pivot. What draws you to ML? Any projects you've worked on?"
     [HIDDEN: Assessing genuine interest and depth]

USER: "Yeah I built a recommendation system..."

BOT: "Interesting! What approach - collaborative filtering or content-based?"
     [HIDDEN: Verifying ML knowledge claim]


DELIVERABLES

Must Have:
1. Working voice bot collecting all profile fields
2. Supabase integration with real-time saves
3. Barge-in and interruption handling
4. Hidden assessment scoring (save in assessment_scores JSON)
5. Conversation transcripts saved
6. Setup documentation

Nice to Have:
1. Conversation resume if user disconnects
2. Multiple language support
3. Accent adaptation


WHAT WE PROVIDE

1. Supabase credentials
2. API endpoint for profile updates
3. Test user accounts
4. Feedback iterations


VOICE PLATFORM OPTIONS

Recommend one of these (explain your choice in proposal):

Platform             | Notes
---------------------|----------------------------------
Vapi.ai              | Great barge-in, easy integration
Retell.ai            | Excellent voice quality
ElevenLabs + Custom  | Best voice quality, more work


SUCCESS CRITERIA

- Completion rate > 80% of users finish onboarding
- Natural feel - users don't realize they're being assessed
- Data quality - all required fields captured accurately
- Response latency < 500ms

DEFITINTION OF DONE (MVP):

- Working voice bot that collects all fields conversationally,

- Real‑time upsert to user_profiles via your /api/user/profile endpoint,

- Barge‑in handling and commands like “wait / go back / repeat”,

- Hidden assessment scores saved into assessment_scores,

- Conversation transcripts stored,

- Basic setup docs to run locally and in your chosen environment.
​

QUALITY BAR (coding):

- Clear separation: voice platform integration, conversation logic, assessment logic, and Supabase API calls in different modules.

- Error handling around every external call (voice API, Supabase), with logged errors and user‑safe fallbacks.

- No single “god file”; max X lines per file or clear layering.

- Variable and function names must be descriptive; no data1, temp, x etc.

- Comments on any non‑obvious logic (e.g., assessment scoring, resume parsing).
​

Time vs quality clause:

“Payment is tied to meeting the above functional and quality criteria. If rework is required because of missing requirements, poor error handling, or unreadable structure, those hours are not billable. Extra hours must be pre‑approved in writing.”



Important: Do not generate sloppy or unreviewed code using AI. While AI tools may be used, you must thoroughly review and understand every line of your submission. We expect the code to be maintainable—with clear naming, comments where needed, and easy readability; reliable—with proper error handling, attention to edge cases, and no silent failures; and scalable—capable of handling growth without requiring a rewrite. Ensure separation of concerns, keeping business logic independent from API calls and user interface components.

Verification process: Your code will undergo a detailed code review (line by line), an architecture review where you must explain your structural choices, and comprehensive edge case testing to examine behaviors such as empty input, disconnections, or unintelligible user input. You must also be able to walk through your code in a live call.
Red flags leading to rejection: Submissions containing copy-pasted boilerplate code without customization, missing error handling, monolithic single-file implementations, poorly named variables (e.g., “data1,” “temp,” “x”), lack of comments on complex logic, or an inability to explain your own code will be rejected.  




