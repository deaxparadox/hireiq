"""
SC-1: Extract real skills from job descriptions using Gemini structured output.

Why not use jobs.tags?
- tags contains PredictLeads keyword categories, NOT skills
- 13/31 sampled jobs have tags; most are wrong (e.g. "Nette Framework" on a CISO role)
- descriptions are rich: every job has one, and they list actual requirements

Usage:
    from services.enrichment.skill_extractor import extract_job_skills
    skills = await extract_job_skills(description, job_title)
"""

import logging
from typing import List

from core.llm import structured_llm

logger = logging.getLogger(__name__)


async def extract_job_skills(
    description: str,
    job_title: str = "",
    max_skills: int = 15,
) -> List[str]:
    """
    Extract normalized skill names from a job description.

    Uses Gemini structured output to return a clean list of skills
    (technologies, tools, methodologies, domain expertise).

    Args:
        description: Full job description text.
        job_title: Job title for context.
        max_skills: Maximum skills to extract (default: 15).

    Returns:
        List of lowercase normalized skill strings.
        Empty list on error (graceful degradation).
    """
    if not description or len(description.strip()) < 50:
        logger.debug("Skipping skill extraction: description too short or empty")
        return []

    # Simpler, more explicit prompt to avoid truncation
    prompt = f"""Job title: {job_title}

Description:
{description[:2000]}

Extract up to {max_skills} specific technical skills, tools, or domain expertise from this job.
Return ONLY a valid JSON object with a "skills" array.

Example: {{"skills": ["python", "sql", "project management"]}}

Rules:
- Include ONLY hard skills (technologies, tools, methodologies, certifications)
- Exclude soft skills (communication, teamwork, leadership)
- Always return skill names in English (translate if the description is in another language)
- Keep skill names short and specific
- Return valid JSON ONLY, no markdown formatting"""

    try:
        # IMPORTANT: structured_llm is a LangChain _LLMProxy (core/llm.py:161).
        # It exposes .ainvoke(), NOT a callable with response_schema.
        # Established pattern: ainvoke → json.loads (see extraction_llm.py:860-861).
        import json
        import re
        from langchain_google_genai import ChatGoogleGenerativeAI
        from config.settings import settings
        
        # Use direct ChatGoogleGenerativeAI with explicit max_tokens to avoid truncation
        # structured_llm might have conservative token limits
        llm_for_extraction = ChatGoogleGenerativeAI(
            model=settings.llm_model,
            temperature=0.2,  # Lower temperature for more consistent JSON
            google_api_key=settings.google_api_key,
            max_output_tokens=500,  # Ensure enough tokens for complete JSON (default might be too low)
        )
        
        response = await llm_for_extraction.ainvoke(prompt)
        
        # Clean response: Gemini often wraps JSON in markdown code fences (```json ... ```)
        content = response.content.strip()
        
        # Remove markdown code fences if present
        if content.startswith("```"):
            # Extract JSON between code fences
            match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', content, re.DOTALL)
            if match:
                content = match.group(1).strip()
            else:
                # Fallback: remove first and last lines if they're code fences
                lines = content.split('\n')
                if lines[0].startswith('```'):
                    lines = lines[1:]
                if lines and lines[-1].startswith('```'):
                    lines = lines[:-1]
                content = '\n'.join(lines).strip()
        
        # Handle truncated JSON: if it ends with incomplete string/array, try to fix
        if content and not content.endswith('}'):
            # Try to close unterminated strings and arrays
            if content.count('"') % 2 == 1:  # Odd number of quotes = unterminated string
                content += '"'
            if content.count('[') > content.count(']'):  # Unclosed array
                content += ']'
            if content.count('{') > content.count('}'):  # Unclosed object
                content += '}'
            logger.warning(
                "Detected incomplete JSON for '%s', attempting to fix: %s",
                job_title[:60], content[-100:]
            )
        
        result = json.loads(content)
        raw_skills = result.get("skills", [])
        
        # Normalize: lowercase, strip, dedupe, cap at max_skills
        seen = set()
        normalized = []
        for s in raw_skills:
            s_lower = str(s).strip().lower()
            if s_lower and s_lower not in seen and len(s_lower) > 1:
                seen.add(s_lower)
                normalized.append(s_lower)
                if len(normalized) >= max_skills:
                    break
        
        logger.info(
            "Extracted %d skills for job '%s': %s",
            len(normalized), job_title[:50], normalized[:5]
        )
        return normalized
        
    except json.JSONDecodeError as e:
        error_msg = str(e).lower()
        is_truncation = any(phrase in error_msg for phrase in [
            'unterminated string', 'expecting value', 'expecting property name'
        ])
        
        if is_truncation:
            logger.warning(
                "⚠️ TRUNCATED RESPONSE for job '%s' (Gemini stopped mid-generation)\n"
                "   This usually means the response hit a token limit.\n"
                "   Error: %s at position %s\n"
                "   Content length: %d chars\n"
                "   Last 100 chars: %s",
                job_title[:60], str(e), e.pos if hasattr(e, 'pos') else 'unknown',
                len(content) if 'content' in locals() else 0,
                content[-100:] if 'content' in locals() else 'N/A'
            )
        else:
            response_preview = response.content[:300] if 'response' in locals() else 'N/A'
            logger.error(
                "❌ JSON PARSE ERROR for job '%s'\n"
                "   Error: %s at position %s\n"
                "   Raw response (first 300 chars): %s\n"
                "   Cleaned content (first 300 chars): %s",
                job_title[:60], str(e), e.pos if hasattr(e, 'pos') else 'unknown',
                response_preview, content[:300] if 'content' in locals() else 'N/A'
            )
        return []
    except Exception as e:
        logger.error(
            "❌ EXTRACTION ERROR for job '%s': %s (type: %s)",
            job_title[:60], str(e), type(e).__name__
        )
        return []
