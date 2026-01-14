#!/usr/bin/env python
"""Debug script to investigate JOB_MISMATCH issues."""
import asyncio
import sys
sys.path.insert(0, '/Users/amritabhui/Desktop/career-advisor-bot/backend')

from tests.validation.traffic_generator import TrafficGenerator
from tests.validation.harness_runner import HarnessRunner


async def run():
    # Generate 50 inputs for quick debug
    generator = TrafficGenerator(seed=42)
    inputs = generator.generate(count=50)

    runner = HarnessRunner()
    results = await runner.run(inputs, concurrency=3)

    # Find JOB_MISMATCH results with details
    job_mismatches = [r for r in results if any('JOB_MISMATCH' in d for d in r.diffs)]
    print(f'Total JOB_MISMATCH: {len(job_mismatches)}')

    for r in job_mismatches[:3]:
        print(f'\n=== {r.input_id} ===')
        print(f'Input type: {r.input_type}, mode: {r.mode}')
        print(f'Path A tier dist: {r.path_a.tier_distribution if r.path_a else "N/A"}')
        print(f'Path B tier dist: {r.path_b.tier_distribution if r.path_b else "N/A"}')
        print('Diffs:')
        for d in r.diffs:
            print(f'  - {d}')

        # Show company with diff
        if r.path_a and r.path_b:
            for ca, cb in zip(r.path_a.companies[:10], r.path_b.companies[:10]):
                cid_a = ca.get('id') or ca.get('company_id')
                cid_b = cb.get('id') or cb.get('company_id')
                if cid_a == cid_b:
                    jobs_a = ca.get('matching_job_count', 0)
                    jobs_b = cb.get('matching_job_count', 0)
                    if jobs_a != jobs_b:
                        print(f'  Company: {ca.get("name", cid_a)}')
                        print(f'    Path A: {jobs_a} jobs, tier={ca.get("tier")}')
                        print(f'    Path B: {jobs_b} jobs, tier={cb.get("tier")}')
                        # Show the matching job titles
                        jobs_a_list = ca.get('matching_jobs', []) or []
                        jobs_b_list = cb.get('matching_jobs', []) or []
                        if jobs_a_list:
                            print(f'    A jobs: {[j.get("title", "")[:40] for j in jobs_a_list]}')
                        if jobs_b_list:
                            print(f'    B jobs: {[j.get("title", "")[:40] for j in jobs_b_list]}')
                        break


if __name__ == "__main__":
    asyncio.run(run())
