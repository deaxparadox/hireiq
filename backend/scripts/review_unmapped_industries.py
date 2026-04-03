"""
SC-18: Review and resolve unmapped LinkedIn industry strings.

This script helps admins review LinkedIn industry strings that couldn't be
auto-resolved via fuzzy matching, and manually assign them to ontology keys.

Usage:
    cd backend && source venv/bin/activate
    
    # Show top unmapped strings (sorted by hit_count)
    python scripts/review_unmapped_industries.py
    
    # Interactive mode: manually assign keys one by one
    python scripts/review_unmapped_industries.py --resolve
    
    # Auto-map using Gemini LLM (batch mode)
    python scripts/review_unmapped_industries.py --llm-batch
    
Why this matters:
- Unmapped strings = companies with degraded search scores (~20% loss)
- High hit_count = affects many companies → prioritize
- Once mapped, mark resolved=TRUE to remove from queue
"""

import argparse
import json
import logging
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.db_auth import db_auth_manager

logger = logging.getLogger(__name__)

# Valid ontology industry keys (from industries.json)
VALID_KEYS = [
    "agriculture_forestry_fishing",
    "mining_quarrying_oil_gas",
    "utilities",
    "construction",
    "manufacturing",
    "wholesale_trade",
    "retail_trade",
    "transportation_warehousing",
    "information",
    "finance_insurance",
    "real_estate",
    "professional_services",
    "management_companies",
    "administrative_support",
    "educational_services",
    "healthcare_social",
    "arts_entertainment",
    "accommodation_food",
    "other_services",
    "public_administration",
    "nonprofit_social",
    "religious_cultural",
    "energy_oil_gas",
    "fashion_luxury",
]


def show_unmapped():
    """Print top unmapped strings sorted by hit count."""
    if not db_auth_manager.is_available():
        print("❌ Database not available. Check SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.")
        return
    
    sb = db_auth_manager.supabase
    result = sb.table("unmapped_industries").select("*").eq(
        "resolved", False
    ).order("hit_count", desc=True).limit(20).execute()

    rows = result.data or []
    if not rows:
        print("✅ No unmapped industries found. All strings are resolved!")
        return

    print(f"\n{'='*80}")
    print(f"TOP {len(rows)} UNMAPPED LINKEDIN INDUSTRY STRINGS")
    print(f"{'='*80}\n")
    print(f"{'#':<4} {'Hit Count':<12} {'LinkedIn String':<50} {'First Seen'}")
    print("-" * 100)
    
    for i, row in enumerate(rows, 1):
        print(
            f"{i:<4} {row['hit_count']:<12} {row['linkedin_string']:<50} "
            f"{row.get('first_seen', '?')[:10]}"
        )
    
    print("\n" + "="*80)
    print(f"💡 TIP: Run with --resolve to manually map these strings")
    print(f"💡 TIP: Run with --llm-batch to auto-map using Gemini")
    print("="*80 + "\n")


def resolve_interactive():
    """Interactive mode: show each unmapped string, ask for ontology key."""
    if not db_auth_manager.is_available():
        print("❌ Database not available. Check SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.")
        return
    
    sb = db_auth_manager.supabase
    result = sb.table("unmapped_industries").select("*").eq(
        "resolved", False
    ).order("hit_count", desc=True).limit(20).execute()

    rows = result.data or []
    if not rows:
        print("✅ No unmapped industries to resolve. All strings are mapped!")
        return

    print("\n" + "="*80)
    print("INTERACTIVE RESOLUTION MODE")
    print("="*80)
    print(f"\nValid ontology keys: {', '.join(VALID_KEYS[:10])}...")
    print("(Type 'list' to see all valid keys, 'q' to quit)\n")

    for i, row in enumerate(rows, 1):
        s = row["linkedin_string"]
        hit_count = row["hit_count"]
        
        print(f"\n[{i}/{len(rows)}] LinkedIn: '{s}' (affects {hit_count} companies)")
        
        while True:
            key = input("  Ontology key (or 'skip'/'list'/'q'): ").strip().lower()
            
            if key == 'q':
                print("\n✅ Exiting interactive mode.")
                return
            
            if key == 'list':
                print("\n  Valid ontology keys:")
                for k in VALID_KEYS:
                    print(f"    - {k}")
                continue
            
            if key in ['', 'skip']:
                print("  ⏭️ Skipped")
                break
            
            if key not in VALID_KEYS:
                print(f"  ❌ Invalid key '{key}'. Type 'list' to see valid keys.")
                continue
            
            # Valid key provided - write mapping
            try:
                sb.table("industry_mappings").upsert(
                    {
                        "linkedin_string": s,
                        "ontology_key": key,
                        "source": "manual",
                        "confidence": 1.0,
                        "verified": True,
                    },
                    on_conflict="linkedin_string",
                ).execute()
                
                # Mark as resolved
                sb.table("unmapped_industries").update(
                    {"resolved": True}
                ).eq("id", row["id"]).execute()
                
                print(f"  ✅ Mapped '{s}' -> '{key}'")
                break
                
            except Exception as e:
                print(f"  ❌ Failed to write mapping: {e}")
                break

    print("\n" + "="*80)
    print("✅ Interactive resolution complete!")
    print("="*80 + "\n")


def llm_batch_resolve():
    """Use Gemini to auto-map all unmapped strings in one call."""
    if not db_auth_manager.is_available():
        print("❌ Database not available. Check SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.")
        return
    
    sb = db_auth_manager.supabase
    result = sb.table("unmapped_industries").select("*").eq(
        "resolved", False
    ).order("hit_count", desc=True).limit(50).execute()

    rows = result.data or []
    if not rows:
        print("✅ No unmapped industries to resolve. All strings are mapped!")
        return

    strings = [row["linkedin_string"] for row in rows]
    print(f"\n{'='*80}")
    print(f"LLM BATCH RESOLUTION MODE")
    print(f"{'='*80}")
    print(f"\nSending {len(strings)} strings to Gemini for mapping...")
    print("This may take 10-30 seconds...\n")

    import asyncio
    from core.llm import structured_llm

    prompt = f"""Map each LinkedIn industry string to the closest ontology industry key.

Valid ontology keys: {json.dumps(VALID_KEYS)}

LinkedIn strings to map:
{json.dumps(strings, indent=2)}

Respond with JSON only:
{{"mappings": [{{"linkedin_string": "...", "ontology_key": "...", "confidence": 0.0-1.0}}]}}

Rules:
- Choose the BEST matching ontology key for each string
- confidence: 1.0 = perfect match, 0.5 = weak match, 0.0 = no good match
- If no good match exists, use "other_services" with low confidence
"""

    async def _run():
        response = await structured_llm.ainvoke(prompt)
        content = response.content.strip()
        
        # Remove markdown code fences if present
        if content.startswith("```"):
            import re
            match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', content, re.DOTALL)
            if match:
                content = match.group(1).strip()
        
        return json.loads(content)

    try:
        result_data = asyncio.run(_run())
        mappings = result_data.get("mappings", [])
    except Exception as e:
        print(f"❌ Gemini call failed: {e}")
        return

    print(f"✅ Received {len(mappings)} mappings from Gemini\n")

    written = 0
    skipped = 0
    
    for m in mappings:
        ls = m.get("linkedin_string", "")
        ok = m.get("ontology_key", "")
        conf = m.get("confidence", 0.0)
        
        if not ls or not ok:
            print(f"  ⚠️ SKIP: Missing linkedin_string or ontology_key")
            skipped += 1
            continue
        
        if ok not in VALID_KEYS:
            print(f"  ⚠️ SKIP: '{ls}' -> '{ok}' (invalid key)")
            skipped += 1
            continue
        
        # Find the corresponding row ID for marking resolved
        row = next((r for r in rows if r["linkedin_string"] == ls), None)
        if not row:
            print(f"  ⚠️ SKIP: '{ls}' not found in unmapped queue")
            skipped += 1
            continue
        
        try:
            sb.table("industry_mappings").upsert(
                {
                    "linkedin_string": ls,
                    "ontology_key": ok,
                    "source": "llm_batch",
                    "confidence": conf,
                    "verified": False,  # Needs human review
                },
                on_conflict="linkedin_string",
            ).execute()
            
            sb.table("unmapped_industries").update(
                {"resolved": True}
            ).eq("id", row["id"]).execute()
            
            written += 1
            print(f"  ✅ '{ls}' -> '{ok}' (conf={conf:.2f})")
            
        except Exception as e:
            print(f"  ❌ Failed to write '{ls}': {e}")
            skipped += 1

    print("\n" + "="*80)
    print(f"✅ LLM batch resolution complete!")
    print(f"   Written: {written}/{len(mappings)}")
    print(f"   Skipped: {skipped}/{len(mappings)}")
    print("="*80)
    print("\n💡 TIP: Review LLM-generated mappings:")
    print("   SELECT * FROM industry_mappings WHERE source='llm_batch' AND NOT verified;")
    print("   Verify correct mappings by setting verified=TRUE\n")


def main():
    parser = argparse.ArgumentParser(
        description="Review unmapped LinkedIn industries",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Show top unmapped strings
  python scripts/review_unmapped_industries.py
  
  # Interactive mode: manually assign keys
  python scripts/review_unmapped_industries.py --resolve
  
  # Auto-map with Gemini (needs GOOGLE_API_KEY)
  python scripts/review_unmapped_industries.py --llm-batch
        """
    )
    parser.add_argument(
        "--resolve",
        action="store_true",
        help="Interactive resolution mode"
    )
    parser.add_argument(
        "--llm-batch",
        action="store_true",
        help="Auto-map with Gemini (needs GOOGLE_API_KEY)"
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s'
    )

    if args.llm_batch:
        llm_batch_resolve()
    elif args.resolve:
        resolve_interactive()
    else:
        show_unmapped()


if __name__ == "__main__":
    main()
