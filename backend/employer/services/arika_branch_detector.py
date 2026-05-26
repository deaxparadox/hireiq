import json
import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)

VALID_BRANCHES = frozenset({"has_jd", "returning", "new_role", "cold_start"})

_PROMPT_TEMPLATE = """\
You are classifying an employer's first message in a job intake conversation.

Org context:
- Name: {org_name}
- Industry: {industry}
- Size: {company_size}

Role ID present: {role_id_present}

Employer's first message:
"{message}"

Choose exactly one branch:

- "has_jd" — employer has a job description (text, link, or attachment mention)
- "returning" — employer references a previous session or wants to update an existing role
  (only valid when role_id is present; if role_id absent use "new_role" instead)
- "new_role" — starting fresh, no existing JD, role_id may or may not be present
- "cold_start" — employer is vague, unsure what they need, or hasn't started thinking about the role

Respond with JSON only:
{{"branch": "<one of: has_jd | returning | new_role | cold_start>"}}
"""


async def detect_branch(
    first_employer_message: str,
    org_context: dict,
    role_id: Optional[str],
) -> str:
    """
    Returns one of: 'has_jd' | 'returning' | 'new_role' | 'cold_start'

    Rule: if role_id is None, 'returning' is never returned —
    falls back to 'new_role'. (ISSUE-07 fix)
    """
    from core.llm import structured_llm

    prompt = _PROMPT_TEMPLATE.format(
        org_name=org_context.get("org_name", "Unknown"),
        industry=org_context.get("industry", "Unknown"),
        company_size=org_context.get("company_size", "Unknown"),
        role_id_present="yes" if role_id else "no",
        message=first_employer_message[:2000],
    )

    try:
        response = await structured_llm.ainvoke(prompt, called_from="arika_branch")
        content = response.content.strip()

        # Strip markdown fences if present
        match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', content, re.DOTALL)
        if match:
            content = match.group(1).strip()

        parsed = json.loads(content)
        branch = parsed.get("branch", "cold_start")
    except Exception as e:
        logger.warning("arika_branch_detector: failed to parse LLM response: %s", e)
        branch = "cold_start"

    if branch not in VALID_BRANCHES:
        logger.warning("arika_branch_detector: unknown branch '%s', falling back to cold_start", branch)
        branch = "cold_start"

    # ISSUE-07 fix: 'returning' requires a known role
    if branch == "returning" and role_id is None:
        branch = "new_role"

    logger.info("arika_branch_detected branch=%s role_id=%s", branch, role_id)
    return branch
