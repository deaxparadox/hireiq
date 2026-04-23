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
- Candidate's key skills: {user_skills}

{style_rules}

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
- Candidate's key skills: {user_skills}

{style_rules}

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
            user_skills=user_skills,
            style_rules=STYLE_RULES,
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
            user_skills=user_skills,
            style_rules=STYLE_RULES,
            banned_phrases=banned_phrases_str,
            tone_instruction=tone_instruction,
        )
