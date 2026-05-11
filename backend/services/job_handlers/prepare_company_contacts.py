"""
prepare_company_contacts handler. Audit D2.

When a user saves a company with match_quality >= "skills_match",
companies_routes.save enqueues a `prepare_company_contacts` job here.
The handler pre-warms the contacts cache (Apollo/Prospeo waterfall is
several hundred ms to a few seconds + costs credits) so that when the
user later opens the company's contacts panel the lookup hits the cache
and returns instantly.

Persistence: ContactService.get_contacts_for_company() already stores
results in the `company_contacts` table (see ContactService._store_contact_to_db).
This handler is therefore a thin orchestrator — it just invokes the
service. No new schema needed.

Idempotency: companies_routes.save sets
  idempotency_key = f"contacts:{user_id}:{company_id}"
so a second save of the same company (within the queue's retention
window) does NOT re-enqueue. The handler itself is also safe to re-run
— the cache check inside get_contacts_for_company short-circuits when
fresh contacts already exist.

Failure mode: contact providers may be temporarily unavailable. We
raise on transport/auth errors so the queue's exponential backoff
retries. Permanent failures (e.g. no contacts found for the company)
return normally — the cache will store the empty result and on-demand
calls will see it.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Literal, Optional

from services.job_queue import register_handler

logger = logging.getLogger(__name__)

_VALID_TIERS: tuple[str, ...] = ("A", "B", "C")


@register_handler("prepare_company_contacts")
async def handle_prepare_company_contacts(
    payload: Dict[str, Any],
    user_id: Optional[str],
) -> None:
    """Pre-warm contacts cache for a saved company.

    Required payload keys:
      company_name  (str)
      tier          (str: 'A' | 'B' | 'C')

    Optional payload keys (all forwarded verbatim to the service):
      company_id, company_domain, company_data, target_role,
      target_function, user_location, industry
    """
    company_name = payload.get("company_name")
    tier = payload.get("tier")
    if not company_name:
        raise ValueError("prepare_company_contacts payload missing 'company_name'")
    if tier not in _VALID_TIERS:
        raise ValueError(f"prepare_company_contacts invalid tier={tier!r}")

    # Lazy import — avoids pulling httpx + provider clients at module load
    # time (would slow startup + complicate test isolation).
    from services.contacts.contact_service import get_contact_service

    service = get_contact_service()
    response = await service.get_contacts_for_company(
        company_name=company_name,
        tier=tier,  # type: ignore[arg-type]  # Literal["A","B","C"] guarded above
        company_id=payload.get("company_id"),
        company_domain=payload.get("company_domain"),
        company_data=payload.get("company_data"),
        target_role=payload.get("target_role"),
        target_function=payload.get("target_function"),
        user_location=payload.get("user_location"),
        industry=payload.get("industry"),
    )

    # Successful warm — log structured metrics so SREs can see auto-prep
    # hit rate / contact counts in PostHog or Grafana later.
    contact_count = len(getattr(response, "contacts", []) or [])
    cache_status = getattr(response, "cache_status", "unknown")
    logger.info(
        "PREPARE_CONTACTS_DONE user=%s company=%s tier=%s contacts=%d cache=%s",
        (user_id or "?")[:8],
        company_name,
        tier,
        contact_count,
        cache_status,
    )
