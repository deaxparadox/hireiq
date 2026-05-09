"""
Prompt templates for email draft generation.

Contains only prompt strings - no business logic.
All formatting uses string placeholders for context injection.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .draft_context import DraftContext


# Phrases that make emails sound generic, templated, or AI-generated
BANNED_PHRASES = [
    # Classic email clichés
    "I hope this email finds you well",
    "I hope this finds you well",
    "I wanted to reach out",
    "I came across",
    "I noticed",
    "reach out",
    "touch base",
    "circle back",
    # AI-sounding enthusiasm
    "I'm excited",
    "I'm passionate",
    "I'm thrilled",
    "I would be thrilled",
    "truly excited",
    "incredibly impressed",
    "I was impressed",
    "deeply interested",
    # Corporate buzzwords
    "leverage",
    "synergy",
    "cutting-edge",
    "game-changer",
    "dynamic environment",
    "fast-paced environment",
    "hit the ground running",
    # Generic fit language
    "perfect fit",
    "great fit",
    "a great fit",
    "perfectly aligned",
    "align with",
    "aligns well",
    "great opportunity",
    "unique opportunity",
    "exciting opportunity",
    "mutually beneficial",
    # Overly confident claims
    "I believe I would be",
    "I am confident",
    "I'm certain",
    "value I can bring",
    "value you bring",
    # AI giveaways
    "caught my attention",
    "piqued my interest",
    "resonates with",
    "compelling",
    # Placeholder markers - never include these
    "[Your Company Name]",
    "[Your Name]",
    "[your company]",
    "[company name]",
]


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


STYLE_RULES = """
STYLE RULES (CRITICAL - follow exactly):
- Max 70-120 words total
- Structure: 1 opener + 1 credibility sentence + 1 clear ask + brief close
- NO cliches, NO buzzwords, NO bullet points, NO exclamation marks

SOUND HUMAN (not AI):
- Use contractions naturally (I'm, I'd, you're, don't)
- Vary sentence length - mix short and medium sentences
- Don't start every sentence with "I" - vary your sentence starters
- Be direct, not overly polite or formal
- Write like you're texting a professional acquaintance
- One specific detail only - don't list multiple things
- Skip the flattery - get to the point

OPENER RULES:
- Never start with "I hope this email finds you well"
- Never start with "I wanted to reach out" or "I came across"
- Start with context or a direct statement instead
"""


JOB_EMAIL_TEMPLATE = """Write a brief, natural-sounding outreach email for a job inquiry.

CONTEXT:
- To: {contact_name}, {contact_title} at {company_name}
- Role: {job_title}
- Key detail to mention: {anchor_detail}
- From: {user_name} (currently: {user_current_role})
- Candidate's elevator pitch (their own words): {user_pitch}
- Candidate's key skills: {user_skills}
- Skills that overlap with THIS job (lead with these): {user_matched_skills}
- Candidate achievements (use ONE if relevant — prefer one with a number): {user_achievements}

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


EXPLORATORY_EMAIL_TEMPLATE = """Write a brief, natural-sounding networking email (exploratory, no specific job posting).

CONTEXT:
- To: {contact_name}, {contact_title} at {company_name}
- Industry: {industry}
- Key detail to mention: {anchor_detail}
- From: {user_name} (exploring: {target_role} roles)
- Candidate's elevator pitch (their own words): {user_pitch}
- Candidate's key skills: {user_skills}
- Candidate achievements (use ONE if relevant — prefer one with a number): {user_achievements}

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


TONE_INSTRUCTIONS = {
    "direct": "Be concise and professional. Get to the point quickly. Use straightforward language.",
    "warm": "Be friendly and conversational while remaining professional. Show genuine interest.",
}


def get_prompt(context: "DraftContext") -> str:
    """
    Build LLM prompt from DraftContext.

    Selects template based on tier and fills in all placeholders.

    Args:
        context: DraftContext object with all email parameters

    Returns:
        Formatted prompt string ready for LLM
    """
    tone_instruction = TONE_INSTRUCTIONS.get(context.tone, TONE_INSTRUCTIONS["warm"])
    # Pass all banned phrases so LLM knows to avoid them all
    banned_phrases_str = ", ".join(f'"{p}"' for p in BANNED_PHRASES)

    # Sprint 3c Story 3: never pass real name to the draft LLM (GDPR / third-party)
    user_name = "[CANDIDATE]"
    user_current_role = context.user.current_role if context.user.current_role else "a professional in the field"
    contact_title = context.contact.title if context.contact.title else ""

    skills_list = list(context.user.skills) if context.user.skills else []
    user_skills = ", ".join(skills_list[:6]) if skills_list else "not specified"

    # Audit fix #4 — render achievements correctly whether the row is the
    # legacy plain-string format OR the new structured-dict format from
    # the voicebot pipeline (dicts carry an enriched_text / text key).
    # The earlier `"; ".join(...)` produced "{'text': ...}; {'text': ...}"
    # gibberish for dict-shape rows, which the LLM then reproduced
    # verbatim in the body of the email.
    def _achievement_text(item: object) -> str:
        if isinstance(item, dict):
            return str(item.get("enriched_text") or item.get("text") or "").strip()
        return str(item).strip()

    _ach_strs = [
        _achievement_text(a)
        for a in (context.user.quantified_achievements or [])
    ]
    _ach_strs = [s for s in _ach_strs if s][:3]
    user_achievements = "; ".join(_ach_strs) if _ach_strs else "none provided"

    # Audit fix #4 — persona pitch from voice onboarding. Empty string
    # when the user hasn't done voice yet; the prompt template renders
    # "not provided" so the LLM doesn't try to hallucinate one.
    user_pitch = (context.user.recruiter_pitch or "").strip() or "not provided"

    # Audit fix #4 — skills that overlap with THIS specific job.
    # Computed by email_draft_service._build_context. Empty tuple →
    # falls back to telling the LLM to use the general skills list.
    matched_skills_list = list(context.user.matched_skills or [])
    user_matched_skills = (
        ", ".join(matched_skills_list[:6])
        if matched_skills_list
        else "(no specific overlap — use the general skills list above)"
    )

    if context.tier in ("A", "B") and context.job:
        # Job-specific email
        return JOB_EMAIL_TEMPLATE.format(
            contact_name=context.contact.name,
            contact_title=contact_title,
            company_name=context.company.name,
            job_title=context.job.job_title,
            anchor_detail=context.anchor_detail,
            user_name=user_name,
            user_current_role=user_current_role,
            user_pitch=user_pitch,
            user_skills=user_skills,
            user_matched_skills=user_matched_skills,
            user_achievements=user_achievements,
            style_rules=STYLE_RULES,
            email_examples=EMAIL_EXAMPLES,
            banned_phrases=banned_phrases_str,
            tone_instruction=tone_instruction,
        )
    else:
        # Exploratory/networking email (Tier C or no job)
        target_role = context.user.target_role if context.user.target_role else "similar"
        return EXPLORATORY_EMAIL_TEMPLATE.format(
            contact_name=context.contact.name,
            contact_title=contact_title,
            company_name=context.company.name,
            anchor_detail=context.anchor_detail,
            industry=context.company.industry or "the industry",
            user_name=user_name,
            target_role=target_role,
            user_pitch=user_pitch,
            user_skills=user_skills,
            user_achievements=user_achievements,
            style_rules=STYLE_RULES,
            email_examples=EMAIL_EXAMPLES,
            banned_phrases=banned_phrases_str,
            tone_instruction=tone_instruction,
        )
