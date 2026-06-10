"""
Company auto-enrichment service — S1-08.

On employer signup, queries the local companies table (populated by PredictLeads cron)
to pre-fill company context on employer_orgs. Arika uses this context at session start
so she doesn't ask about the company from scratch.
"""

import logging
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, Optional

logger = logging.getLogger(f"{__name__}.CompanyEnrichmentService")


def _size_band(employees_min: Optional[int], employees_max: Optional[int]) -> Optional[str]:
    """Convert employees_min/max to a readable band."""
    lo = employees_min or 0
    hi = employees_max or 0
    mid = (lo + hi) // 2 if hi else lo
    if mid == 0:
        return None
    if mid <= 10:   return "1–10"
    if mid <= 50:   return "11–50"
    if mid <= 200:  return "51–200"
    if mid <= 500:  return "201–500"
    return "500+"


async def enrich_org_by_domain(org_id: str, domain: str) -> bool:
    """
    Look up company in local DB by website domain, extract key fields,
    and store on employer_orgs.enriched_company.

    Returns True on success, False if no company found or DB unavailable.
    Falls back gracefully — never raises.
    """
    try:
        from utils.db_auth import db_auth_manager
        if not db_auth_manager.is_available():
            return False

        db = db_auth_manager.supabase

        # 1. Find company by website domain
        company_result = await (
            db.table("companies")
            .select("id, name, website, employees_min, employees_max, industry, "
                    "funding_stage, location, specialties, company_type")
            .ilike("website", f"%{domain}%")
            .limit(1)
            .execute()
        )
        if not company_result.data:
            logger.info("company_enrichment: no match for domain=%s org=%s", domain, org_id[:8])
            return False

        company = company_result.data[0]
        company_id = company["id"]

        # 2. Extract tech stack from recent open job postings
        tech_stack: list[str] = []
        try:
            jobs_result = await (
                db.table("jobs")
                .select("extracted_skills")
                .eq("company_id", company_id)
                .eq("status", "open")
                .limit(20)
                .execute()
            )
            skill_counts: Counter = Counter()
            for job in (jobs_result.data or []):
                for skill in (job.get("extracted_skills") or []):
                    if skill and isinstance(skill, str):
                        skill_counts[skill.strip()] += 1
            tech_stack = [s for s, _ in skill_counts.most_common(5)]
        except Exception as _je:
            logger.debug("company_enrichment: tech stack query failed: %s", _je)

        # 3. Build enriched_company payload
        enriched: Dict[str, Any] = {
            "source": "predictleads_db",
            "enriched_at": datetime.now(timezone.utc).isoformat(),
        }
        size = _size_band(company.get("employees_min"), company.get("employees_max"))
        if size:
            enriched["size_band"] = size
        if company.get("industry"):
            enriched["industry"] = company["industry"]
        if company.get("funding_stage"):
            enriched["funding_stage"] = company["funding_stage"]
        if company.get("location"):
            enriched["location"] = company["location"]
        if company.get("specialties"):
            enriched["specialties"] = company["specialties"]
        if tech_stack:
            enriched["tech_stack"] = tech_stack

        # 4. Store on employer_orgs
        await (
            db.table("employer_orgs")
            .update({"enriched_company": enriched})
            .eq("id", org_id)
            .execute()
        )
        logger.info(
            "company_enrichment: org=%s matched company=%s size=%s stage=%s skills=%s",
            org_id[:8], company_id[:8], size, company.get("funding_stage"), tech_stack[:3],
        )
        return True

    except Exception as e:
        logger.warning("company_enrichment: failed org=%s domain=%s: %s", org_id[:8], domain, e)
        return False
