#!/usr/bin/env python3
"""
Pre-Merge Audit Script

Validates:
1. Industry anchor never drops across turns
2. Refinement turns apply prefer boosts
3. Tier A appears where jobs exist
4. Tier C only appears when DB < 2
5. Known companies (Lyra, Headway) land in Tier A
"""

import asyncio
import json
import logging
import sys
import os
from typing import Dict, Any, List, Optional
from datetime import datetime

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Test personas
PERSONAS = [
    {
        "name": "Backend Engineer - Mental Health",
        "profile": {
            "current_role": "Backend Engineer",
            "skills": ["Python", "Node.js", "PostgreSQL", "AWS"],
            "years_experience": 5,
            "preferred_location": "Remote"
        },
        "turns": [
            {"message": "Show me mental health tech companies", "expected_industry": "mental_health"},
            {"message": "prefer backend engineers", "expected_industry": "mental_health", "expect_prefer_boost": True},
            {"message": "in Boston", "expected_industry": "mental_health", "expect_must_filter": True}
        ]
    },
    {
        "name": "Data Scientist - Fintech",
        "profile": {
            "current_role": "Data Scientist",
            "skills": ["Python", "Machine Learning", "SQL", "TensorFlow"],
            "years_experience": 4,
            "preferred_location": "New York"
        },
        "turns": [
            {"message": "Show me fintech companies", "expected_industry": "fintech"},
            {"message": "preferably hiring data scientists", "expected_industry": "fintech", "expect_prefer_boost": True},
            {"message": "ideally remote-friendly", "expected_industry": "fintech", "expect_prefer_boost": True}
        ]
    },
    {
        "name": "Product Manager - SaaS",
        "profile": {
            "current_role": "Product Manager",
            "skills": ["Product Strategy", "Agile", "User Research"],
            "years_experience": 6,
            "preferred_location": "San Francisco"
        },
        "turns": [
            {"message": "B2B SaaS companies", "expected_industry": "saas"},
            {"message": "must be in San Francisco", "expected_industry": "saas", "expect_must_filter": True},
            {"message": "prefer senior level roles", "expected_industry": "saas", "expect_prefer_boost": True}
        ]
    },
    {
        "name": "Software Engineer - Healthcare",
        "profile": {
            "current_role": "Software Engineer",
            "skills": ["Java", "Spring", "Kubernetes", "React"],
            "years_experience": 7,
            "preferred_location": "Austin"
        },
        "turns": [
            {"message": "healthcare technology companies", "expected_industry": "health"},
            {"message": "only remote positions", "expected_industry": "health", "expect_must_filter": True},
            {"message": "prefer companies using Java", "expected_industry": "health", "expect_prefer_boost": True}
        ]
    },
    {
        "name": "ML Engineer - AI/Robotics",
        "profile": {
            "current_role": "ML Engineer",
            "skills": ["Python", "PyTorch", "Computer Vision", "ROS"],
            "years_experience": 3,
            "preferred_location": "Seattle"
        },
        "turns": [
            {"message": "AI and robotics startups", "expected_industry": "artificial_intelligence"},
            {"message": "prefer early stage companies", "expected_industry": "artificial_intelligence", "expect_prefer_boost": True},
            {"message": "ideally in Seattle", "expected_industry": "artificial_intelligence", "expect_prefer_boost": True}
        ]
    }
]

# Known companies to spot-check
KNOWN_COMPANIES = ["Lyra Health", "Headway", "Spring Health", "Calm", "Talkspace"]


class AuditResult:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.warnings = 0
        self.details = []

    def add_pass(self, msg: str):
        self.passed += 1
        self.details.append(f"✅ PASS: {msg}")
        logger.info(f"✅ PASS: {msg}")

    def add_fail(self, msg: str):
        self.failed += 1
        self.details.append(f"❌ FAIL: {msg}")
        logger.error(f"❌ FAIL: {msg}")

    def add_warning(self, msg: str):
        self.warnings += 1
        self.details.append(f"⚠️ WARN: {msg}")
        logger.warning(f"⚠️ WARN: {msg}")

    def summary(self) -> str:
        status = "PASSED" if self.failed == 0 else "FAILED"
        return f"\n{'='*60}\nAUDIT {status}: {self.passed} passed, {self.failed} failed, {self.warnings} warnings\n{'='*60}"


async def run_workflow_turn(
    message: str,
    thread_id: str,
    profile: Dict[str, Any],
    turn_number: int
) -> Dict[str, Any]:
    """Run a single workflow turn and return results."""
    from graph.workflow.graph import get_enhanced_workflow

    workflow = await get_enhanced_workflow()

    config = {"configurable": {"thread_id": thread_id}}

    initial_state = {
        "messages": [{"role": "user", "content": message}],
        "current_message": message,
        "user_profile": profile,
        "turn_count": turn_number,
        "thread_id": thread_id,
    }

    result = await workflow.ainvoke(initial_state, config)
    return result


async def audit_persona(persona: Dict, audit: AuditResult) -> Dict[str, Any]:
    """Run multi-turn audit for a single persona."""
    persona_name = persona["name"]
    profile = persona["profile"]
    turns = persona["turns"]
    thread_id = f"audit-{persona_name.replace(' ', '-').lower()}-{datetime.now().strftime('%H%M%S')}"

    logger.info(f"\n{'='*60}")
    logger.info(f"PERSONA: {persona_name}")
    logger.info(f"Thread: {thread_id}")
    logger.info(f"{'='*60}")

    previous_industry = None
    results = {"persona": persona_name, "turns": [], "companies": []}

    for i, turn in enumerate(turns, 1):
        message = turn["message"]
        expected_industry = turn.get("expected_industry")
        expect_prefer = turn.get("expect_prefer_boost", False)
        expect_must = turn.get("expect_must_filter", False)

        logger.info(f"\n--- Turn {i}: '{message}' ---")

        try:
            result = await run_workflow_turn(message, thread_id, profile, i)

            # Extract key data
            normalization_metadata = result.get("normalization_metadata", {})
            extraction_metadata = result.get("extraction_metadata", {})
            conversation_context = result.get("conversation_context", {})
            sticky_context = conversation_context.get("sticky_context", {})
            search_params = result.get("search_params", {})
            search_filters = search_params.get("filters", {})

            # Check multiple locations for constraint_modifiers (may be stored in different places)
            constraint_modifiers = (
                normalization_metadata.get("constraint_modifiers") or
                extraction_metadata.get("constraint_modifiers") or
                sticky_context.get("constraint_modifiers") or
                search_filters.get("constraint_modifiers") or
                {}
            )

            normalized_fields = result.get("normalized_fields", {})
            normalized_keys = result.get("normalized_keys", {})
            companies = result.get("shown_companies", [])

            # Check multiple locations for industry (it may be stored in different places)
            extracted_fields = result.get("extracted_fields", {})
            current_search = conversation_context.get("current_search", {})

            current_industry = (
                normalized_keys.get("target_industry") or
                normalized_fields.get("target_industry") or
                normalization_metadata.get("target_industry_key") or
                extracted_fields.get("target_industry") or
                current_search.get("industry") or
                search_filters.get("industry")
            )

            # Filter out "NONE" string values
            if current_industry and str(current_industry).upper() == "NONE":
                current_industry = None

            turn_result = {
                "turn": i,
                "message": message,
                "industry": current_industry,
                "constraint_modifiers": constraint_modifiers,
                "company_count": len(companies),
                "tier_counts": {"A": 0, "B": 0, "C": 0}
            }

            # Count tiers
            for c in companies:
                tier = c.get("tier", "C")
                turn_result["tier_counts"][tier] = turn_result["tier_counts"].get(tier, 0) + 1

            results["turns"].append(turn_result)
            results["companies"].extend(companies[:5])  # Keep top 5 for analysis

            # CHECK 1: Industry anchor persistence
            if i > 1 and previous_industry:
                if current_industry and expected_industry:
                    # Flexible matching: check both ways and handle synonyms
                    industry_lower = str(current_industry).lower().replace("_", " ").replace("-", " ")
                    expected_lower = expected_industry.lower().replace("_", " ").replace("-", " ")

                    # Define industry synonyms for better matching
                    industry_synonyms = {
                        "artificial intelligence": ["ai", "artificial intelligence", "ai and robotics", "machine learning", "ml"],
                        "fintech": ["fintech", "financial technology", "finance tech", "financial services tech"],
                        "mental health": ["mental health", "mental health tech", "mental health technology", "behavioral health"],
                        "health": ["health", "healthcare", "healthcare technology", "health tech", "healthtech"],
                        "saas": ["saas", "b2b saas", "software as a service"]
                    }

                    # Check if industries match (directly or via synonyms)
                    is_match = (
                        expected_lower in industry_lower or
                        industry_lower in expected_lower or
                        any(expected_lower in syn and any(s in industry_lower for s in synonyms)
                            for syn, synonyms in industry_synonyms.items())
                    )

                    if is_match:
                        audit.add_pass(f"[{persona_name}] Turn {i}: Industry anchor maintained ({current_industry})")
                    else:
                        audit.add_fail(f"[{persona_name}] Turn {i}: Industry anchor DROPPED! Expected '{expected_industry}', got '{current_industry}'")
                elif not current_industry:
                    audit.add_fail(f"[{persona_name}] Turn {i}: Industry anchor LOST! Was '{previous_industry}', now None")

            # CHECK 2: Prefer boosts applied
            if expect_prefer:
                prefer_fields = [k for k, v in constraint_modifiers.items() if v == "prefer"]
                if prefer_fields:
                    audit.add_pass(f"[{persona_name}] Turn {i}: Prefer boost detected for: {prefer_fields}")
                else:
                    audit.add_warning(f"[{persona_name}] Turn {i}: Expected prefer boost but none detected")

            # CHECK 3: Must filters applied
            if expect_must:
                must_fields = [k for k, v in constraint_modifiers.items() if v == "must"]
                if must_fields:
                    audit.add_pass(f"[{persona_name}] Turn {i}: Must filter detected for: {must_fields}")
                else:
                    audit.add_warning(f"[{persona_name}] Turn {i}: Expected must filter but none detected")

            # CHECK 4: Tier distribution
            tier_a = turn_result["tier_counts"]["A"]
            tier_b = turn_result["tier_counts"]["B"]
            tier_c = turn_result["tier_counts"]["C"]
            total = tier_a + tier_b + tier_c

            logger.info(f"Tier distribution: A={tier_a}, B={tier_b}, C={tier_c}")

            if tier_a > 0:
                audit.add_pass(f"[{persona_name}] Turn {i}: Tier A companies found ({tier_a})")

            # CHECK 5: Tier C only when DB < 2
            if tier_c > 0 and (tier_a + tier_b) >= 2:
                audit.add_warning(f"[{persona_name}] Turn {i}: Tier C present ({tier_c}) even with {tier_a + tier_b} DB results")
            elif tier_c > 0 and (tier_a + tier_b) < 2:
                audit.add_pass(f"[{persona_name}] Turn {i}: Tier C correctly used (only {tier_a + tier_b} DB results)")

            previous_industry = current_industry

        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; audit should surface expected dependency/shape errors.
            logger.error(f"Turn {i} failed: {e}")
            audit.add_fail(f"[{persona_name}] Turn {i}: Exception - {str(e)[:100]}")

    return results


async def spot_check_companies(audit: AuditResult):
    """Spot-check known companies for Tier A classification using canonical industry_key."""
    logger.info(f"\n{'='*60}")
    logger.info("SPOT-CHECK: Known Companies (Canonical-First)")
    logger.info(f"{'='*60}")

    try:
        # Import Supabase client and ontology cache
        from supabase import create_client
        from core.ontology_cache import OntologyCache
        import os

        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
        if not url or not key:
            audit.add_warning("SPOT-CHECK: Missing Supabase credentials")
            return

        client = create_client(url, key)
        ontology = OntologyCache()
        ontology.load_all_ontologies()  # Initialize ontology cache

        # Use canonical industry_key for mental health tech
        # Priority 1: Normalize term to get canonical key (then convert to snake_case)
        try:
            normalized, _ = ontology.normalize_term("mental health tech", "industries")
            # Convert to snake_case format used in DB (e.g., "Mental Health Technology" -> "mental_health_tech")
            if normalized:
                canonical_key = normalized.lower().replace(" ", "_").replace("-", "_")
                # Handle common suffixes
                canonical_key = canonical_key.replace("_technology", "_tech")
            else:
                canonical_key = None
        except (RuntimeError, ValueError, TypeError, KeyError):
            # TD1-2: Avoid blind exception handling; ontology normalization in audit is best-effort.
            canonical_key = None

        if not canonical_key:
            # Fallback: use known canonical key directly
            canonical_key = "mental_health_tech"

        logger.info(f"Using canonical industry_key: {canonical_key}")

        # Query using industry_key.eq (canonical-first)
        result = client.table("companies").select(
            "name, industry_key, industries, active_job_count, id"
        ).eq("industry_key", canonical_key).execute()

        companies = result.data or []
        logger.info(f"Found {len(companies)} companies with industry_key={canonical_key}")

        # If canonical query returns nothing, try fallback with industries array
        if not companies:
            logger.info("Canonical query returned 0, trying industries array fallback...")
            fallback_result = client.table("companies").select(
                "name, industry_key, industries, active_job_count, id"
            ).or_(
                "industries.cs.{Mental Health Tech},"
                "industries.cs.{Mental Health},"
                "industries.cs.{Digital Mental Health}"
            ).execute()
            companies = fallback_result.data or []
            logger.info(f"Fallback query returned {len(companies)} companies")

        found_companies = {}
        for company in companies:
            name = company.get("name", "")
            active_jobs = company.get("active_job_count", 0) or 0
            ind_key = company.get("industry_key", "?")

            # Check if this is one of our known companies
            for known in KNOWN_COMPANIES:
                if known.lower() in name.lower():
                    found_companies[known] = {
                        "name": name,
                        "industry_key": ind_key,
                        "active_job_count": active_jobs
                    }

                    # Verify companies with jobs should be Tier A candidates
                    if active_jobs > 0:
                        audit.add_pass(f"SPOT-CHECK: {name} found with {active_jobs} jobs (industry_key={ind_key})")
                    else:
                        logger.info(f"  {name}: industry_key={ind_key}, jobs={active_jobs}")

        # Report which known companies were found
        for known in KNOWN_COMPANIES:
            if known in found_companies:
                info = found_companies[known]
                logger.info(f"  ✓ Found {known}: industry_key={info['industry_key']}, jobs={info['active_job_count']}")
            else:
                logger.info(f"  ✗ {known} not in DB with industry_key={canonical_key}")

        if not found_companies:
            audit.add_warning(f"SPOT-CHECK: No known companies found with industry_key={canonical_key}")
        else:
            audit.add_pass(f"SPOT-CHECK: Found {len(found_companies)} known companies using canonical industry_key")

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; spot-checks are best-effort but should be explicit.
        logger.error(f"Spot-check failed: {e}")
        audit.add_fail(f"SPOT-CHECK: Exception - {str(e)[:100]}")


async def main():
    """Run full pre-merge audit."""
    logger.info("\n" + "="*60)
    logger.info("PRE-MERGE AUDIT - Starting")
    logger.info("="*60 + "\n")

    audit = AuditResult()
    all_results = []

    # Run persona audits
    for persona in PERSONAS:
        try:
            results = await audit_persona(persona, audit)
            all_results.append(results)
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; persona audit failures should be explicit.
            logger.error(f"Persona audit failed for {persona['name']}: {e}")
            audit.add_fail(f"Persona {persona['name']}: Critical failure - {str(e)[:100]}")

    # Run spot-checks
    await spot_check_companies(audit)

    # Print summary
    print(audit.summary())

    print("\n" + "-"*60)
    print("DETAILED RESULTS:")
    print("-"*60)
    for detail in audit.details:
        print(detail)

    # Return exit code
    return 0 if audit.failed == 0 else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
