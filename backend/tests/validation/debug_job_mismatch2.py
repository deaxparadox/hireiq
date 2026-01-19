#!/usr/bin/env python
"""Debug script to investigate why Path B finds more matching jobs."""
import asyncio
import sys
sys.path.insert(0, '/Users/amritabhui/Desktop/career-advisor-bot/backend')

from tests.validation.traffic_generator import TrafficGenerator, SyntheticInput


async def run():
    # Generate same inputs
    generator = TrafficGenerator(seed=42)
    inputs = generator.generate(count=50)

    # Find the problematic input
    for inp in inputs:
        if inp.id == "syn_42_00023":
            print(f"=== Input: {inp.id} ===")
            print(f"Input type: {inp.input_type}")
            print(f"Mode: {inp.mode}")
            print(f"\nExplicit fields: {inp.explicit_fields}")
            print(f"\nRaw fields:")
            for k, v in inp.raw_fields.items():
                if v:
                    print(f"  {k}: {v}")
            print(f"\nUser profile:")
            if inp.user_profile:
                for k, v in inp.user_profile.items():
                    if v:
                        print(f"  {k}: {v}")
            break

    # Now test what query_context Path A receives vs what Path B receives
    from tests.validation.harness_runner import HarnessRunner

    runner = HarnessRunner()
    await runner._init_services()

    for inp in inputs:
        if inp.id == "syn_42_00023":
            # Build query_context as harness does
            user_profile = inp.user_profile or {}
            query_context = {
                **inp.raw_fields,
                "_explicit_fields": list(inp.explicit_fields),
                "_mode": inp.mode,
                "target_role": inp.raw_fields.get("target_role") or user_profile.get("target_role"),
                "career_level": inp.raw_fields.get("career_level") or user_profile.get("career_level"),
                # SCHEMA: user_profiles.resume_skills contains user's skills (NOT "skills")
                "skills": inp.raw_fields.get("skills") or user_profile.get("resume_skills"),
                # SCHEMA: user_profiles.working_language_pref (NOT "working_languages")
                "languages": inp.raw_fields.get("languages") or user_profile.get("working_language_pref"),
                "visa_sponsorship": inp.raw_fields.get("visa_sponsorship") or user_profile.get("visa_sponsorship_required"),
                "work_env_type": inp.raw_fields.get("work_env_type") or user_profile.get("work_env_type"),
                # SCHEMA: user_profiles.target_location (NOT "location")
                "location": inp.raw_fields.get("location") or user_profile.get("target_location"),
            }

            print(f"\n=== Query Context for Path A ===")
            for k, v in query_context.items():
                if v:
                    print(f"  {k}: {v}")

            # Build matching_context for Path B
            matching_context = {
                "origin": inp.mode,
                "query": query_context.get("search_query") or query_context.get("target_industry"),
                "intent": "search",
                "filters": {
                    "target_role": query_context.get("target_role"),
                    "target_industry": query_context.get("target_industry"),
                    "location": query_context.get("location"),
                    "skills": query_context.get("skills"),
                    "career_level": query_context.get("career_level"),
                    "visa_sponsorship": query_context.get("visa_sponsorship"),
                    "work_env_type": query_context.get("work_env_type"),
                    "languages": query_context.get("languages"),
                },
                "user_profile": user_profile,
            }

            print(f"\n=== Matching Context for Path B ===")
            print(f"  filters: {matching_context['filters']}")
            print(f"  user_profile: {matching_context['user_profile']}")
            break


if __name__ == "__main__":
    asyncio.run(run())
