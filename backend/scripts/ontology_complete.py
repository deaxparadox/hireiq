"""
Ontology completion script — fixes ALL 6 structural gaps in one pass.

Gaps:
  1. 197 thin professions (< 3 synonyms) → generate 5-8 synonyms via Gemini
  2. 164 professions missing ISCO-08 codes → assign via Gemini
  3. 14 industries missing linkedin_labels → query companies table + Gemini fallback
  4. 124 phantom I2P keys → map to parent industries as subcategories
  5. 629 skills missing synonyms → generate 3 synonyms via Gemini
  6. 4 orphan professions in P2I but not professions.json → add them

Usage:
    source venv/bin/activate
    cd backend
    python scripts/ontology_complete.py              # Full run
    python scripts/ontology_complete.py --dry-run     # Analysis only, no file writes
    python scripts/ontology_complete.py --gap 1       # Fix only gap 1
    python scripts/ontology_complete.py --gap 1,2,6   # Fix gaps 1, 2, and 6
"""

import argparse
import asyncio
import json
import logging
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import google.generativeai as genai
from config.settings import settings

genai.configure(api_key=settings.google_api_key)
_model = genai.GenerativeModel("gemini-2.5-flash")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

ONTOLOGY_DIR = Path(__file__).resolve().parent.parent / "ontologies"

# Rate limiting
_CALLS_PER_MINUTE = 25
_CALL_DELAY = 60.0 / _CALLS_PER_MINUTE  # ~2.4s between calls


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_json(name: str) -> dict:
    path = ONTOLOGY_DIR / name
    with open(path) as f:
        return json.load(f)


def save_json(name: str, data: dict):
    path = ONTOLOGY_DIR / name
    with open(path, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    logger.info(f"Saved {path.name}")


def gemini_call(prompt: str, retries: int = 3) -> str:
    for attempt in range(retries):
        try:
            resp = _model.generate_content(prompt)
            time.sleep(_CALL_DELAY)
            return resp.text.strip()
        except Exception as e:
            if attempt < retries - 1:
                wait = 2 ** (attempt + 1)
                logger.warning(f"Gemini error (attempt {attempt+1}): {e}, retrying in {wait}s")
                time.sleep(wait)
            else:
                logger.error(f"Gemini failed after {retries} attempts: {e}")
                raise


def parse_json_response(text: str) -> Any:
    """Extract JSON from Gemini response, handling markdown fences."""
    cleaned = text.strip()
    cleaned = re.sub(r'^```(?:json)?\s*', '', cleaned)
    cleaned = re.sub(r'\s*```$', '', cleaned)
    cleaned = cleaned.strip()
    return json.loads(cleaned)


def batch_items(items: list, size: int) -> list:
    """Split list into batches."""
    return [items[i:i + size] for i in range(0, len(items), size)]


# ---------------------------------------------------------------------------
# Gap 1: Generate synonyms for thin professions
# ---------------------------------------------------------------------------

def find_thin_professions(profs: dict) -> List[str]:
    return [k for k, v in profs["professions"].items()
            if len(v.get("synonyms", [])) < 3]


def fix_gap1_synonyms(profs: dict, dry_run: bool = False) -> int:
    thin = find_thin_professions(profs)
    logger.info(f"Gap 1: {len(thin)} thin professions (< 3 synonyms)")
    if not thin:
        logger.info("  No thin professions found — skipping")
        return 0

    if dry_run:
        for k in thin[:10]:
            syns = profs["professions"][k].get("synonyms", [])
            logger.info(f"  {k}: {len(syns)} synonyms → {syns}")
        if len(thin) > 10:
            logger.info(f"  ... and {len(thin) - 10} more")
        return 0

    fixed = 0
    for i, batch in enumerate(batch_items(thin, 15)):
        items = []
        for k in batch:
            name = profs["professions"][k]["canonical_name"]
            existing = profs["professions"][k].get("synonyms", [])
            items.append({"key": k, "canonical_name": name, "existing": existing})

        prompt = f"""For each profession below, generate 5-8 common job title variations that people use when searching for this role.

Include:
- Full title variations (e.g., "Digital Marketing Manager" → "online marketing manager", "digital marketer")
- Abbreviations (e.g., "FP&A Manager" → "FPA", "financial planning analyst")
- Informal terms people actually type in job searches
- Do NOT include the canonical_name itself or any existing synonyms listed

Return ONLY valid JSON (no markdown fences), as an object mapping each key to an array of new synonyms:
{{
  "profession_key_1": ["synonym1", "synonym2", ...],
  "profession_key_2": ["synonym1", "synonym2", ...]
}}

Professions:
{json.dumps(items, indent=2)}"""

        logger.info(f"  Batch {i+1}/{len(batch_items(thin, 15))}: {len(batch)} professions")
        try:
            text = gemini_call(prompt)
            result = parse_json_response(text)
            for k in batch:
                new_syns = result.get(k, [])
                if new_syns:
                    existing = set(s.lower() for s in profs["professions"][k].get("synonyms", []))
                    added = [s for s in new_syns if s.lower() not in existing]
                    profs["professions"][k].setdefault("synonyms", []).extend(added)
                    fixed += 1
        except Exception as e:
            logger.error(f"  Batch {i+1} failed: {e}")

    logger.info(f"  Fixed {fixed}/{len(thin)} professions")
    return fixed


# ---------------------------------------------------------------------------
# Gap 2: Assign ISCO-08 codes
# ---------------------------------------------------------------------------

def find_no_isco(profs: dict) -> List[str]:
    return [k for k, v in profs["professions"].items()
            if not v.get("isco_code")]


def fix_gap2_isco(profs: dict, dry_run: bool = False) -> int:
    no_isco = find_no_isco(profs)
    logger.info(f"Gap 2: {len(no_isco)} professions missing ISCO-08 codes")
    if not no_isco:
        logger.info("  All professions have ISCO codes — skipping")
        return 0

    if dry_run:
        for k in no_isco[:10]:
            name = profs["professions"][k]["canonical_name"]
            logger.info(f"  {k}: {name}")
        if len(no_isco) > 10:
            logger.info(f"  ... and {len(no_isco) - 10} more")
        return 0

    # Also assign profession_id for those missing it
    existing_ids = set()
    max_id = 0
    for k, v in profs["professions"].items():
        pid = v.get("profession_id", "")
        if pid and pid.startswith("PROF"):
            existing_ids.add(pid)
            try:
                num = int(pid.replace("PROF", ""))
                max_id = max(max_id, num)
            except ValueError:
                pass

    next_id = max_id + 1
    fixed = 0

    for i, batch in enumerate(batch_items(no_isco, 20)):
        items = [{"key": k, "canonical_name": profs["professions"][k]["canonical_name"]}
                 for k in batch]

        prompt = f"""For each profession below, provide the most appropriate ISCO-08 (International Standard Classification of Occupations) code.

ISCO-08 codes are 4-digit codes. Return the most specific code available.

Return ONLY valid JSON (no markdown fences):
{{
  "profession_key_1": "2512",
  "profession_key_2": "1213"
}}

Professions:
{json.dumps(items, indent=2)}"""

        logger.info(f"  Batch {i+1}/{len(batch_items(no_isco, 20))}: {len(batch)} professions")
        try:
            text = gemini_call(prompt)
            result = parse_json_response(text)
            for k in batch:
                code = result.get(k, "")
                if code and re.match(r'^\d{4}$', str(code)):
                    profs["professions"][k]["isco_code"] = str(code)
                    if not profs["professions"][k].get("profession_id"):
                        profs["professions"][k]["profession_id"] = f"PROF{next_id:03d}"
                        next_id += 1
                    fixed += 1
                else:
                    logger.warning(f"  Invalid ISCO code for {k}: {code}")
        except Exception as e:
            logger.error(f"  Batch {i+1} failed: {e}")

    logger.info(f"  Fixed {fixed}/{len(no_isco)} professions")
    return fixed


# ---------------------------------------------------------------------------
# Gap 3: Generate linkedin_labels for 14 industries
# ---------------------------------------------------------------------------

def find_no_linkedin(inds: dict) -> List[str]:
    return [k for k, v in inds["industries"].items()
            if not v.get("linkedin_labels")]


def query_db_industry_labels(keyword: str) -> List[str]:
    """Query companies.industry for actual label values matching a keyword."""
    try:
        from utils.db_auth import get_shared_supabase
        client, err = get_shared_supabase()
        if not client:
            logger.warning(f"  DB not available: {err}")
            return []

        result = (
            client.table("companies")
            .select("industry")
            .not_.is_("industry", "null")
            .neq("industry", "")
            .ilike("industry", f"%{keyword}%")
            .limit(1000)
            .execute()
        )
        rows = result.data or []
        labels = set()
        for r in rows:
            val = r.get("industry", "")
            if val and val.strip():
                labels.add(val.strip())
        return sorted(labels)[:10]
    except Exception as e:
        logger.warning(f"  DB query failed for '{keyword}': {e}")
        return []


# Industry keyword hints for DB queries
_INDUSTRY_QUERY_HINTS = {
    "professional_scientific": ["consulting", "professional services", "scientific", "legal", "accounting", "engineering services"],
    "creator_economy_digital": ["content", "creator", "digital media", "influencer", "streaming"],
    "social_media_platforms": ["social media", "social network", "social platform"],
    "mining_metals": ["mining", "metals", "mineral", "ore"],
    "aviation_management": ["aviation", "airline", "airport", "aerospace"],
    "maritime_shipping": ["maritime", "shipping", "port", "marine", "logistics"],
    "sports_business": ["sports", "athletics", "sporting", "fitness"],
    "entertainment_media": ["entertainment", "media production", "film", "television", "movie", "broadcast"],
    "hospitality_tourism": ["hospitality", "tourism", "hotel", "travel", "resort"],
    "retail_banking_wealth": ["retail banking", "wealth management", "private banking", "banking"],
    "telecom_connectivity": ["telecom", "telecommunications", "wireless", "network operator"],
    "agribusiness_food": ["agribusiness", "food production", "food processing", "agriculture"],
    "battery_energy_storage": ["battery", "energy storage", "lithium", "electric vehicle"],
    "government": ["government", "public sector", "federal", "municipal", "public administration"],
}


def fix_gap3_linkedin_labels(inds: dict, dry_run: bool = False) -> int:
    missing = find_no_linkedin(inds)
    logger.info(f"Gap 3: {len(missing)} industries missing linkedin_labels")
    if not missing:
        logger.info("  All industries have linkedin_labels — skipping")
        return 0

    if dry_run:
        for k in missing:
            logger.info(f"  {k}: {inds['industries'][k]['canonical_name']}")
        return 0

    fixed = 0
    for k in missing:
        ind = inds["industries"][k]
        name = ind["canonical_name"]
        logger.info(f"  Processing: {k} ({name})")

        # Step 1: Query DB with keyword hints
        db_labels = set()
        hints = _INDUSTRY_QUERY_HINTS.get(k, [name.split(",")[0].strip().lower()])
        for hint in hints:
            found = query_db_industry_labels(hint)
            db_labels.update(found)

        if db_labels:
            logger.info(f"    DB labels found: {len(db_labels)}")
            ind["linkedin_labels"] = sorted(db_labels)[:8]
            fixed += 1
        else:
            # Step 2: Gemini fallback — generate plausible LinkedIn industry labels
            prompt = f"""For the industry "{name}", provide 5-7 LinkedIn company industry labels that would appear in LinkedIn company profiles for businesses in this sector.

LinkedIn uses specific industry labels in company profiles (e.g., "Information Technology & Services", "Computer Software", "Financial Services"). Provide the most common labels that companies in "{name}" would use.

Return ONLY a JSON array of strings (no markdown fences):
["Label 1", "Label 2", "Label 3", ...]"""

            try:
                text = gemini_call(prompt)
                labels = parse_json_response(text)
                if isinstance(labels, list) and labels:
                    ind["linkedin_labels"] = labels
                    fixed += 1
                    logger.info(f"    Gemini labels: {labels}")
            except Exception as e:
                logger.error(f"    Failed for {k}: {e}")

    logger.info(f"  Fixed {fixed}/{len(missing)} industries")
    return fixed


# ---------------------------------------------------------------------------
# Gap 4: Map phantom I2P keys to parent industries
# ---------------------------------------------------------------------------

def find_phantom_i2p_keys(inds: dict, i2p: dict) -> Set[str]:
    valid_keys = set(inds["industries"].keys())
    for k, v in inds["industries"].items():
        for sk in v.get("subcategories", {}).keys():
            valid_keys.add(sk)
    return set(i2p["mappings"].keys()) - valid_keys


def fix_gap4_phantoms(inds: dict, i2p: dict, dry_run: bool = False) -> int:
    phantoms = sorted(find_phantom_i2p_keys(inds, i2p))
    logger.info(f"Gap 4: {len(phantoms)} phantom I2P keys")
    if not phantoms:
        logger.info("  No phantom keys — skipping")
        return 0

    if dry_run:
        for k in phantoms[:15]:
            entry = i2p["mappings"][k]
            logger.info(f"  {k}: \"{entry.get('canonical_name', '')}\"")
        if len(phantoms) > 15:
            logger.info(f"  ... and {len(phantoms) - 15} more")
        return 0

    parent_keys = sorted(inds["industries"].keys())
    parent_names = {k: inds["industries"][k]["canonical_name"] for k in parent_keys}

    fixed = 0
    for i, batch in enumerate(batch_items(phantoms, 20)):
        items = []
        for k in batch:
            entry = i2p["mappings"][k]
            items.append({
                "key": k,
                "description": entry.get("canonical_name", k.replace("_", " ").title()),
            })

        prompt = f"""Map each niche industry key below to the MOST appropriate parent industry from this list.

Parent industries (use these EXACT keys):
{json.dumps(parent_names, indent=2)}

For each niche key, return the parent industry key it belongs under.

Return ONLY valid JSON (no markdown fences):
{{
  "niche_key_1": "parent_industry_key",
  "niche_key_2": "parent_industry_key"
}}

Niche industries to map:
{json.dumps(items, indent=2)}"""

        logger.info(f"  Batch {i+1}/{len(batch_items(phantoms, 20))}: {len(batch)} phantoms")
        try:
            text = gemini_call(prompt)
            result = parse_json_response(text)
            for k in batch:
                parent = result.get(k, "")
                if parent and parent in inds["industries"]:
                    entry = i2p["mappings"][k]
                    desc = entry.get("canonical_name", k.replace("_", " ").title())
                    # Add as subcategory under parent
                    inds["industries"][parent].setdefault("subcategories", {})[k] = {
                        "canonical_name": desc,
                        "description": desc,
                        "synonyms": [k.replace("_", " ")],
                    }
                    fixed += 1
                else:
                    logger.warning(f"  No valid parent for {k}: got '{parent}'")
        except Exception as e:
            logger.error(f"  Batch {i+1} failed: {e}")

    logger.info(f"  Fixed {fixed}/{len(phantoms)} phantom keys")
    return fixed


# ---------------------------------------------------------------------------
# Gap 5: Generate synonyms for skills without them
# ---------------------------------------------------------------------------

def find_skills_no_synonyms(skills: dict) -> List[Tuple[str, str, str, int]]:
    """Returns list of (category_key, subcategory_key, skill_index, skill_name)."""
    results = []
    for cat_key, cat_val in skills["categories"].items():
        for sub_key, sub_val in cat_val.get("subcategories", {}).items():
            for idx, skill in enumerate(sub_val.get("skills", [])):
                if not skill.get("synonyms"):
                    results.append((cat_key, sub_key, idx, skill["name"]))
    return results


def fix_gap5_skill_synonyms(skills: dict, dry_run: bool = False) -> int:
    no_syn = find_skills_no_synonyms(skills)
    logger.info(f"Gap 5: {len(no_syn)} skills missing synonyms")
    if not no_syn:
        logger.info("  All skills have synonyms — skipping")
        return 0

    if dry_run:
        for cat, sub, idx, name in no_syn[:10]:
            logger.info(f"  {cat}/{sub}[{idx}]: {name}")
        if len(no_syn) > 10:
            logger.info(f"  ... and {len(no_syn) - 10} more")
        return 0

    # Build a name-only list for batching
    skill_names = [name for _, _, _, name in no_syn]
    fixed = 0

    for i, batch_names in enumerate(batch_items(skill_names, 30)):
        batch_start = i * 30
        batch_entries = no_syn[batch_start:batch_start + len(batch_names)]

        prompt = f"""For each professional/technical skill below, provide 3 common alternative names, abbreviations, or variations that people use to refer to the same skill.

Rules:
- Include abbreviations (e.g., "JavaScript" → "JS")
- Include common variations (e.g., "Machine Learning" → "ML", "machine learning")
- Keep synonyms concise (1-3 words each)
- Do NOT include the original skill name

Return ONLY valid JSON (no markdown fences):
{{
  "Skill Name 1": ["alt1", "alt2", "alt3"],
  "Skill Name 2": ["alt1", "alt2", "alt3"]
}}

Skills:
{json.dumps(batch_names)}"""

        logger.info(f"  Batch {i+1}/{len(batch_items(skill_names, 30))}: {len(batch_names)} skills")
        try:
            text = gemini_call(prompt)
            result = parse_json_response(text)
            for cat, sub, idx, name in batch_entries:
                syns = result.get(name, [])
                if syns and isinstance(syns, list):
                    skills["categories"][cat]["subcategories"][sub]["skills"][idx]["synonyms"] = syns
                    fixed += 1
        except Exception as e:
            logger.error(f"  Batch {i+1} failed: {e}")

    logger.info(f"  Fixed {fixed}/{len(no_syn)} skills")
    return fixed


# ---------------------------------------------------------------------------
# Gap 6: Add orphan professions
# ---------------------------------------------------------------------------

_ORPHAN_DEFS = {
    "bartenders": {
        "canonical_name": "Bartenders",
        "synonyms": ["bartender", "barkeeper", "barman", "barmaid", "mixologist", "bar staff"],
        "isco_code": "5132",
        "profession_id": None,  # assigned dynamically
    },
    "policy_analyst": {
        "canonical_name": "Policy Analyst",
        "synonyms": ["policy analyst", "policy advisor", "policy researcher", "public policy analyst", "government analyst"],
        "isco_code": "2422",
        "profession_id": None,
    },
    "refuse_workers": {
        "canonical_name": "Refuse Workers & Other Elementary Workers",
        "synonyms": ["refuse worker", "waste collector", "garbage collector", "sanitation worker", "waste management worker"],
        "isco_code": "9611",
        "profession_id": None,
    },
    "social_media_manager": {
        "canonical_name": "Social Media Manager",
        "synonyms": ["social media manager", "social media specialist", "social media coordinator", "community manager", "social media strategist", "SMM"],
        "isco_code": "2431",
        "profession_id": None,
    },
}


def fix_gap6_orphans(profs: dict, dry_run: bool = False) -> int:
    orphans = [k for k in _ORPHAN_DEFS if k not in profs["professions"]]
    logger.info(f"Gap 6: {len(orphans)} orphan professions to add")
    if not orphans:
        logger.info("  No orphans — skipping")
        return 0

    if dry_run:
        for k in orphans:
            logger.info(f"  {k}: {_ORPHAN_DEFS[k]['canonical_name']}")
        return 0

    # Find next available PROF ID
    max_id = 0
    for k, v in profs["professions"].items():
        pid = v.get("profession_id", "")
        if pid and pid.startswith("PROF"):
            try:
                num = int(pid.replace("PROF", ""))
                max_id = max(max_id, num)
            except ValueError:
                pass
    next_id = max_id + 1

    for k in orphans:
        entry = dict(_ORPHAN_DEFS[k])
        entry["profession_id"] = f"PROF{next_id:03d}"
        next_id += 1
        profs["professions"][k] = entry
        logger.info(f"  Added {k} as {entry['profession_id']}")

    logger.info(f"  Added {len(orphans)} orphan professions")
    return len(orphans)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def update_metadata(profs: dict, inds: dict, skills: dict):
    """Update schema_metadata counts."""
    total_profs = len(profs["professions"])
    total_syns = sum(len(v.get("synonyms", [])) for v in profs["professions"].values())
    profs["schema_metadata"]["total_professions"] = total_profs
    profs["schema_metadata"]["total_synonyms"] = total_syns
    profs["schema_metadata"]["last_updated"] = time.strftime("%Y-%m-%d")

    total_subcats = sum(
        len(v.get("subcategories", {})) for v in inds["industries"].values()
    )
    inds["schema_metadata"]["total_subcategories"] = total_subcats
    inds["schema_metadata"]["last_updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    total_skills = 0
    for cat_val in skills["categories"].values():
        for sub_val in cat_val.get("subcategories", {}).values():
            total_skills += len(sub_val.get("skills", []))
    skills["schema_metadata"]["total_skills"] = total_skills


def main():
    parser = argparse.ArgumentParser(description="Complete ontology gaps")
    parser.add_argument("--dry-run", action="store_true", help="Analysis only, no file writes")
    parser.add_argument("--gap", type=str, default="", help="Comma-separated gap numbers to fix (e.g., '1,2,6')")
    args = parser.parse_args()

    gaps_to_fix = set()
    if args.gap:
        gaps_to_fix = {int(g.strip()) for g in args.gap.split(",")}
    else:
        gaps_to_fix = {1, 2, 3, 4, 5, 6}

    logger.info("=" * 70)
    logger.info("ONTOLOGY COMPLETION SCRIPT")
    logger.info(f"Mode: {'DRY RUN' if args.dry_run else 'LIVE'}")
    logger.info(f"Gaps to fix: {sorted(gaps_to_fix)}")
    logger.info("=" * 70)

    # Load all files
    profs = load_json("professions.json")
    inds = load_json("industries.json")
    skills = load_json("skills.json")
    i2p = load_json("industry_to_professions.json")

    # Before counts
    before = {
        "thin_profs": len(find_thin_professions(profs)),
        "no_isco": len(find_no_isco(profs)),
        "no_linkedin": len(find_no_linkedin(inds)),
        "phantom_i2p": len(find_phantom_i2p_keys(inds, i2p)),
        "no_skill_syn": len(find_skills_no_synonyms(skills)),
        "orphans": len([k for k in _ORPHAN_DEFS if k not in profs["professions"]]),
    }
    logger.info(f"\nBEFORE:")
    logger.info(f"  Gap 1 — Thin professions: {before['thin_profs']}")
    logger.info(f"  Gap 2 — No ISCO code: {before['no_isco']}")
    logger.info(f"  Gap 3 — No linkedin_labels: {before['no_linkedin']}")
    logger.info(f"  Gap 4 — Phantom I2P keys: {before['phantom_i2p']}")
    logger.info(f"  Gap 5 — Skills no synonyms: {before['no_skill_syn']}")
    logger.info(f"  Gap 6 — Orphan professions: {before['orphans']}")
    logger.info("")

    results = {}
    start = time.time()

    if 6 in gaps_to_fix:
        results[6] = fix_gap6_orphans(profs, args.dry_run)
        logger.info("")

    if 1 in gaps_to_fix:
        results[1] = fix_gap1_synonyms(profs, args.dry_run)
        logger.info("")

    if 2 in gaps_to_fix:
        results[2] = fix_gap2_isco(profs, args.dry_run)
        logger.info("")

    if 3 in gaps_to_fix:
        results[3] = fix_gap3_linkedin_labels(inds, args.dry_run)
        logger.info("")

    if 4 in gaps_to_fix:
        results[4] = fix_gap4_phantoms(inds, i2p, args.dry_run)
        logger.info("")

    if 5 in gaps_to_fix:
        results[5] = fix_gap5_skill_synonyms(skills, args.dry_run)
        logger.info("")

    elapsed = time.time() - start

    # After counts
    after = {
        "thin_profs": len(find_thin_professions(profs)),
        "no_isco": len(find_no_isco(profs)),
        "no_linkedin": len(find_no_linkedin(inds)),
        "phantom_i2p": len(find_phantom_i2p_keys(inds, i2p)),
        "no_skill_syn": len(find_skills_no_synonyms(skills)),
        "orphans": len([k for k in _ORPHAN_DEFS if k not in profs["professions"]]),
    }

    logger.info("=" * 70)
    logger.info("RESULTS")
    logger.info("=" * 70)
    logger.info(f"  Gap 1 — Thin professions:  {before['thin_profs']} → {after['thin_profs']}")
    logger.info(f"  Gap 2 — No ISCO code:      {before['no_isco']} → {after['no_isco']}")
    logger.info(f"  Gap 3 — No linkedin_labels: {before['no_linkedin']} → {after['no_linkedin']}")
    logger.info(f"  Gap 4 — Phantom I2P keys:   {before['phantom_i2p']} → {after['phantom_i2p']}")
    logger.info(f"  Gap 5 — Skills no synonyms: {before['no_skill_syn']} → {after['no_skill_syn']}")
    logger.info(f"  Gap 6 — Orphan professions: {before['orphans']} → {after['orphans']}")
    logger.info(f"\n  Elapsed: {elapsed:.1f}s")

    if not args.dry_run:
        update_metadata(profs, inds, skills)
        save_json("professions.json", profs)
        save_json("industries.json", inds)
        save_json("skills.json", skills)
        # Note: i2p is NOT modified — phantom keys remain in i2p but are now
        # valid because we added them as subcategories in industries.json
        logger.info("\nAll files saved. Run ontology_flow_audit.py to verify.")
    else:
        logger.info("\nDRY RUN — no files modified.")


if __name__ == "__main__":
    main()
