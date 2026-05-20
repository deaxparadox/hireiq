"""
Structural Integrity Diagnostic — catches layer-boundary bugs,
constant mismatches, ILIKE syntax errors, and edge-case scoring failures.

Run:
    source venv/bin/activate && cd backend
    python tests/_diag_integrity.py
"""

import asyncio
import inspect
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

# ---------------------------------------------------------------------------
# Path + env setup
# ---------------------------------------------------------------------------
_BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_BACKEND))

from dotenv import load_dotenv

load_dotenv(_BACKEND / ".env")

# ---------------------------------------------------------------------------
# Imports from codebase
# ---------------------------------------------------------------------------
from services.filtering.constants import LEVEL_ORDER, LEVEL_ALIASES
from services.search.ranker import (
    _sig_location_proximity,
    _sig_salary_match,
    _sig_industry_alignment,
    _sig_skill_overlap,
    _sig_seniority_role,
)
from services.search.normalizer import normalize, _normalize_separators
from services.search import retriever
from services.tiering.company_tiering_service import _is_level_compatible

# ---------------------------------------------------------------------------
# Result helpers
# ---------------------------------------------------------------------------
OK = "OK"
FAIL = "FAIL"
WARN = "WARN"

Results: List[Tuple[str, str, str]] = []  # (id, verdict, detail)


def _record(check_id: str, verdict: str, detail: str) -> None:
    Results.append((check_id, verdict, detail))


# ===================================================================
# Cat 1: Constants Consistency (C1-C6)
# ===================================================================

def check_c1():
    """LEVEL_ALIASES values that don't exist in LEVEL_ORDER."""
    level_set = set(LEVEL_ORDER)
    bad = {v for v in LEVEL_ALIASES.values() if v not in level_set}
    if bad:
        _record("C1", FAIL, f"LEVEL_ALIASES values not in LEVEL_ORDER: {bad}")
    else:
        _record("C1", OK, "All alias values exist in LEVEL_ORDER")


def check_c2():
    """Keys in LEVEL_ALIASES that also appear in LEVEL_ORDER (dual entries)."""
    level_set = set(LEVEL_ORDER)
    dual = {k for k in LEVEL_ALIASES if k in level_set}
    if dual:
        _record("C2", WARN, f"Keys in both LEVEL_ORDER and LEVEL_ALIASES: {dual}")
    else:
        _record("C2", OK, "No dual entries")


def check_c3():
    """Format mismatch: underscore in alias values vs hyphen in LEVEL_ORDER."""
    bad = {v for v in LEVEL_ALIASES.values() if "_" in v}
    if bad:
        _record("C3", FAIL, f"Alias values with underscores (LEVEL_ORDER uses hyphens): {bad}")
    else:
        _record("C3", OK, "No underscore/hyphen mismatch in alias values")


def check_c4():
    """Format mismatch: underscore in LEVEL_ORDER entries."""
    bad = {v for v in LEVEL_ORDER if "_" in v}
    if bad:
        _record("C4", FAIL, f"LEVEL_ORDER entries with underscores: {bad}")
    else:
        _record("C4", OK, "No underscores in LEVEL_ORDER")


def check_c5():
    """LEVEL_ALIASES maps contradictory aliases (same key, different values)."""
    # Check if "executive" and "c-level" aliases point to compatible places
    exec_target = LEVEL_ALIASES.get("executive")
    clevel_target = LEVEL_ALIASES.get("c-level")
    if exec_target and clevel_target and exec_target == clevel_target:
        level_set = set(LEVEL_ORDER)
        if exec_target not in level_set:
            _record("C5", FAIL, f'"executive" and "c-level" both alias to "{exec_target}" which is NOT in LEVEL_ORDER')
        else:
            _record("C5", OK, f'"executive" and "c-level" both map to "{exec_target}" (in LEVEL_ORDER)')
    elif exec_target and clevel_target:
        _record("C5", WARN, f'"executive" maps to "{exec_target}", "c-level" maps to "{clevel_target}" — divergent')
    else:
        _record("C5", OK, "No contradiction detected")


def check_c6():
    """Overall: any alias value with format that doesn't match LEVEL_ORDER entries."""
    level_set = set(LEVEL_ORDER)
    mismatches = []
    for alias_key, alias_val in LEVEL_ALIASES.items():
        if alias_val not in level_set:
            # Check if a hyphen version exists
            hyphen_ver = alias_val.replace("_", "-")
            underscore_ver = alias_val.replace("-", "_")
            if hyphen_ver in level_set or underscore_ver in level_set:
                mismatches.append(f'"{alias_key}"->"{alias_val}" (LEVEL_ORDER has "{hyphen_ver if hyphen_ver in level_set else underscore_ver}")')
    if mismatches:
        _record("C6", FAIL, f"Format mismatches: {'; '.join(mismatches)}")
    else:
        _record("C6", OK, "No format mismatches between aliases and LEVEL_ORDER")


# ===================================================================
# Cat 2: ILIKE Pattern Consistency (I1-I3)
# ===================================================================

def check_i1():
    """Embedded quotes in ILIKE patterns in retriever.py (Path C line 574 bug)."""
    src = inspect.getsource(retriever)
    # Look for patterns like: ilike."% (literal double quote wrapping the ILIKE value)
    # The bug is f'industry.ilike."%{...}%"' which produces industry.ilike."%term%"
    # instead of industry.ilike.%term%
    matches = re.findall(r'ilike\.\\"?%', src)
    # More targeted: find f-string lines that wrap ilike values in literal quotes
    lines = src.split("\n")
    bad_lines = []
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if "ilike." in stripped and '"%' in stripped and '%"' in stripped:
            # Check it's not inside a comment or docstring
            if not stripped.startswith("#") and not stripped.startswith('"""'):
                bad_lines.append(f"line ~{i}: {stripped[:80]}")
    if bad_lines:
        _record("I1", FAIL, f"Embedded quotes in ILIKE patterns ({len(bad_lines)} occurrences): {bad_lines[0]}")
    else:
        _record("I1", OK, "No embedded quotes in ILIKE patterns")


def check_i2():
    """Inconsistent .or_() clause format across paths (some with quotes, some without)."""
    src = inspect.getsource(retriever)
    # Find all ilike clause builders
    quoted = len(re.findall(r'''f'[^']*ilike\.\s*"%''', src))
    unquoted = len(re.findall(r'''f"[^"]*ilike\.%''', src)) + len(re.findall(r'''f'[^']*ilike\.%''', src))
    if quoted > 0 and unquoted > 0:
        _record("I2", WARN, f"Mixed ILIKE formats: {quoted} quoted, {unquoted} unquoted — inconsistency risk")
    elif quoted > 0:
        _record("I2", FAIL, f"All {quoted} ILIKE clauses use embedded quotes — all broken")
    else:
        _record("I2", OK, f"Consistent ILIKE format ({unquoted} unquoted)")


def check_i3():
    """_sanitize_ilike strips dangerous chars — verify it exists and covers basics."""
    src = inspect.getsource(retriever)
    if "_sanitize_ilike" not in src:
        _record("I3", FAIL, "No _sanitize_ilike found in retriever")
        return
    # Check if it strips %
    if 'replace("%"' in src or "replace('%'" in src:
        _record("I3", OK, "_sanitize_ilike strips % (prevents wildcard injection)")
    else:
        _record("I3", WARN, "_sanitize_ilike exists but may not strip wildcards")


# ===================================================================
# Cat 3: Normalizer -> Retriever Key Contract (N1-N3)
# ===================================================================

def check_n1():
    """Keys written by normalizer into normalized_keys."""
    from services.search import normalizer as norm_mod
    norm_src = inspect.getsource(norm_mod)
    # Find all final_nk["..."] = assignments
    written = set(re.findall(r'final_nk\["(\w+)"\]', norm_src))
    if not written:
        _record("N1", FAIL, "No normalized_keys written by normalizer")
    else:
        _record("N1", OK, f"Normalizer writes keys: {sorted(written)}")


def check_n2():
    """Keys read by retriever from ctx.normalized_keys."""
    ret_src = inspect.getsource(retriever)
    read_keys = set(re.findall(r'normalized_keys\.get\("(\w+)"\)', ret_src))
    read_keys |= set(re.findall(r'normalized_keys\["(\w+)"\]', ret_src))
    if not read_keys:
        _record("N2", FAIL, "Retriever reads no normalized_keys")
    else:
        _record("N2", OK, f"Retriever reads keys: {sorted(read_keys)}")


def check_n3():
    """Keys read by retriever but never written by normalizer."""
    from services.search import normalizer as norm_mod
    norm_src = inspect.getsource(norm_mod)
    ret_src = inspect.getsource(retriever)
    written = set(re.findall(r'final_nk\["(\w+)"\]', norm_src))
    read_keys = set(re.findall(r'normalized_keys\.get\("(\w+)"\)', ret_src))
    read_keys |= set(re.findall(r'normalized_keys\["(\w+)"\]', ret_src))
    orphans = read_keys - written
    if orphans:
        _record("N3", WARN, f"Retriever reads keys never written by normalizer: {orphans}")
    else:
        _record("N3", OK, "All keys read by retriever are written by normalizer")


# ===================================================================
# Cat 4: Non-Geographic Location (L1-L5)
# ===================================================================

_NON_GEO_TERMS = ["Remote", "Hybrid", "Flexible", "Worldwide"]


def check_l1_l4():
    """Non-geographic user locations should NOT get the 0.2 mismatch penalty."""
    company = {"location": "Amsterdam, Netherlands"}
    for i, term in enumerate(_NON_GEO_TERMS, start=1):
        profile = {"target_location": term}
        score, neutral = _sig_location_proximity(company, profile)
        check_id = f"L{i}"
        if score <= 0.2:
            _record(check_id, FAIL, f'"{term}" user location got {score} (0.2 penalty) against real company — should be neutral')
        elif neutral:
            _record(check_id, OK, f'"{term}" treated as neutral ({score})')
        elif score >= 0.5:
            _record(check_id, OK, f'"{term}" scored {score} (no penalty)')
        else:
            _record(check_id, WARN, f'"{term}" scored {score} — low but not 0.2 hard penalty')


def check_l5():
    """'Remote, Netherlands' should score high for NL company."""
    company = {"location": "Amsterdam, Netherlands"}
    profile = {"target_location": "Remote, Netherlands"}
    score, neutral = _sig_location_proximity(company, profile)
    if score >= 0.8:
        _record("L5", OK, f'"Remote, Netherlands" scored {score} for NL company')
    elif score >= 0.5:
        _record("L5", WARN, f'"Remote, Netherlands" scored {score} — not great')
    else:
        _record("L5", FAIL, f'"Remote, Netherlands" scored {score} — expected >=0.8')


# ===================================================================
# Cat 5: Compound Industry Protection (CI1-CI3)
# ===================================================================

def _load_industry_canonical_names() -> List[str]:
    """Load all canonical_name values from industries.json."""
    json_path = _BACKEND / "ontologies" / "industries.json"
    if not json_path.exists():
        return []
    data = json.loads(json_path.read_text())
    names = []

    def _extract(obj: Any) -> None:
        if isinstance(obj, dict):
            if "canonical_name" in obj:
                names.append(obj["canonical_name"])
            for v in obj.values():
                _extract(v)
        elif isinstance(obj, list):
            for item in obj:
                _extract(item)

    _extract(data)
    return names


def check_ci1():
    """Count canonical industry names that contain ' and '."""
    names = _load_industry_canonical_names()
    if not names:
        _record("CI1", FAIL, "Could not load industries.json")
        return
    and_names = [n for n in names if " and " in n.lower()]
    _record("CI1", OK if and_names else WARN,
            f"{len(and_names)} canonical names contain ' and ' out of {len(names)} total")


def check_ci2():
    """Run _normalize_separators on canonical names with ' and ' — flag any that get split."""
    names = _load_industry_canonical_names()
    and_names = [n for n in names if " and " in n.lower()]
    split_names = []
    for name in and_names:
        result = _normalize_separators(name)
        if result != name:
            split_names.append(f'"{name}" -> "{result}"')
    if split_names:
        _record("CI2", WARN, f"{len(split_names)} compound names split by _normalize_separators: {split_names[:5]}")
    else:
        _record("CI2", OK, "No compound names split by _normalize_separators")


def check_ci3():
    """For names that get split, check if ontology fallback would rescue them."""
    names = _load_industry_canonical_names()
    and_names = [n for n in names if " and " in n.lower()]
    split_and_lost = []
    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
    except Exception:
        _record("CI3", WARN, "Could not load ontology cache — skipping fallback check")
        return

    for name in and_names:
        result = _normalize_separators(name)
        if result != name:
            # Check if the original name is in the ontology
            syns = cache.get_synonyms_for_term(name.lower(), "industry")
            if not syns:
                split_and_lost.append(name)

    if split_and_lost:
        _record("CI3", WARN, f"{len(split_and_lost)} split names not rescued by ontology: {split_and_lost[:5]}")
    else:
        _record("CI3", OK, "All split names rescued by ontology fallback (or none split)")


# ===================================================================
# Cat 6: Ranker Signal Edge Cases (R1-R8)
# ===================================================================

def check_r1():
    """_sig_seniority_role with c_level vs c-level (underscore/hyphen mismatch)."""
    job = {"seniority": "c-level", "onet_code": "11-1011"}
    profile = {"career_level": "c_level"}
    score, neutral = _sig_seniority_role(job, profile, None)
    if score >= 0.8:
        _record("R1", OK, f"c_level vs c-level scored {score}")
    elif score <= 0.3:
        _record("R1", FAIL, f"c_level vs c-level scored {score} — underscore/hyphen mismatch kills scoring")
    else:
        _record("R1", WARN, f"c_level vs c-level scored {score}")


def check_r2():
    """_sig_seniority_role with mid-level vs senior (should be compatible)."""
    job = {"seniority": "senior", "onet_code": "15-1252"}
    profile = {"career_level": "mid-level"}
    score, neutral = _sig_seniority_role(job, profile, None)
    if score >= 0.8:
        _record("R2", OK, f"mid-level vs senior scored {score}")
    elif score <= 0.3:
        _record("R2", FAIL, f"mid-level vs senior scored {score} — should be within 1 level")
    else:
        _record("R2", WARN, f"mid-level vs senior scored {score}")


def check_r3():
    """_sig_seniority_role with executive vs c-level (should match via alias)."""
    job = {"seniority": "c-level", "onet_code": "11-1011"}
    profile = {"career_level": "executive"}
    score, neutral = _sig_seniority_role(job, profile, None)
    if score >= 0.8:
        _record("R3", OK, f"executive vs c-level scored {score}")
    elif score <= 0.3:
        _record("R3", FAIL, f"executive vs c-level scored {score} — should be close")
    else:
        _record("R3", WARN, f"executive vs c-level scored {score}")


def check_r4():
    """_sig_location_proximity with 'Remote' user — should not penalize."""
    company = {"location": "Berlin, Germany"}
    profile = {"target_location": "Remote"}
    score, neutral = _sig_location_proximity(company, profile)
    if score <= 0.2:
        _record("R4", FAIL, f'"Remote" user got {score} penalty against specific location')
    else:
        _record("R4", OK, f'"Remote" user scored {score}')


def check_r5():
    """_sig_salary_match with None salary — should be neutral."""
    job = {"salary_max_usd": 100000}
    score, neutral = _sig_salary_match(job, None)
    if neutral:
        _record("R5", OK, f"None salary -> neutral ({score})")
    else:
        _record("R5", FAIL, f"None salary -> NOT neutral (score={score})")


def check_r6():
    """_sig_salary_match with 0 salary — edge case."""
    job = {"salary_max_usd": 100000}
    score, neutral = _sig_salary_match(job, 0)
    # 0 is falsy so should be treated as no salary
    if neutral:
        _record("R6", OK, f"0 salary treated as neutral ({score})")
    else:
        _record("R6", WARN, f"0 salary NOT neutral (score={score}) — edge case: 0 is falsy but parses to float")


def check_r7():
    """_sig_industry_alignment with multi-value 'Tech, Finance' against tech company."""
    company = {"industry": "Technology"}
    profile = {"target_industry": "Tech, Finance"}
    score, neutral = _sig_industry_alignment(company, profile)
    if score >= 0.7:
        _record("R7", OK, f"Multi-value 'Tech, Finance' matched tech company: {score}")
    elif score <= 0.3:
        _record("R7", FAIL, f"Multi-value 'Tech, Finance' scored {score} against tech company")
    else:
        _record("R7", WARN, f"Multi-value 'Tech, Finance' scored {score}")


def check_r8():
    """_sig_skill_overlap with single skill — denom floor at 3 affects ratio."""
    job = {"extracted_skills": ["python"]}
    company = {}
    user_skills = {"python"}
    score, neutral = _sig_skill_overlap(job, company, user_skills)
    # denom = max(len(user_skill_terms), 3) = max(1, 3) = 3
    # But _expand_skill_terms may inflate matched count via ontology synonyms
    _record("R8", OK if score >= 0.3 else WARN,
            f"Single skill match: score={score}, denom floor=max(1,3)=3 (ontology expansion may inflate)")


# ===================================================================
# Cat 7: Level Compatibility (LC1-LC6)
# ===================================================================

def check_lc1():
    """mid-level vs senior — should be True (distance 1 via alias)."""
    result = _is_level_compatible("mid-level", "senior")
    _record("LC1", OK if result else FAIL,
            f"_is_level_compatible('mid-level', 'senior') = {result}")


def check_lc2():
    """c_level vs c-level — underscore/hyphen mismatch."""
    result = _is_level_compatible("c_level", "c-level")
    _record("LC2", OK if result else FAIL,
            f"_is_level_compatible('c_level', 'c-level') = {result} — underscore vs hyphen")


def check_lc3():
    """cto vs c-level — alias should be consulted."""
    result = _is_level_compatible("cto", "c-level")
    _record("LC3", OK if result else FAIL,
            f"_is_level_compatible('cto', 'c-level') = {result} — aliases not consulted if False")


def check_lc4():
    """executive vs c-level — should be True (distance 1 in LEVEL_ORDER)."""
    result = _is_level_compatible("executive", "c-level")
    _record("LC4", OK if result else FAIL,
            f"_is_level_compatible('executive', 'c-level') = {result}")


def check_lc5():
    """lead vs senior — should be True (distance 1 in LEVEL_ORDER)."""
    result = _is_level_compatible("lead", "senior")
    _record("LC5", OK if result else FAIL,
            f"_is_level_compatible('lead', 'senior') = {result}")


def check_lc6():
    """manager vs senior — 'manager' not in LEVEL_ORDER."""
    result = _is_level_compatible("manager", "senior")
    if result is False:
        _record("LC6", WARN, '"manager" not in LEVEL_ORDER — falls through to idx=-1')
    else:
        _record("LC6", OK, f"_is_level_compatible('manager', 'senior') = {result}")


# ===================================================================
# Cat 8: Cross-Layer Contract — Live Pipeline (CL1-CL3)
# ===================================================================

async def check_cl1():
    """normalize() with industry='Healthcare' -> normalized_keys has target_industry."""
    try:
        ctx = await normalize(
            mode="browse",
            raw_fields={"target_industry": "Healthcare"},
            user_profile={},
            use_profile_fallback=False,
            thread_id="diag-cl1",
        )
        key = ctx.normalized_keys.get("target_industry")
        if key:
            _record("CL1", OK, f'industry="Healthcare" -> target_industry key="{key}"')
        else:
            _record("CL1", FAIL, 'industry="Healthcare" -> no target_industry in normalized_keys')
    except Exception as e:
        _record("CL1", FAIL, f"normalize() raised: {e}")


async def check_cl2():
    """normalize() with industry='Banking or IT Services' -> target_industry_keys has 2 entries."""
    try:
        ctx = await normalize(
            mode="browse",
            raw_fields={"target_industry": "Banking or IT Services"},
            user_profile={},
            use_profile_fallback=False,
            thread_id="diag-cl2",
        )
        keys = ctx.normalized_keys.get("target_industry_keys")
        single = ctx.normalized_keys.get("target_industry")
        if keys and len(keys) >= 2:
            _record("CL2", OK, f'"Banking or IT Services" -> {len(keys)} industry keys: {keys}')
        elif single:
            _record("CL2", WARN, f'"Banking or IT Services" -> single key "{single}", no multi-key split')
        else:
            _record("CL2", FAIL, '"Banking or IT Services" -> no industry keys at all')
    except Exception as e:
        _record("CL2", FAIL, f"normalize() raised: {e}")


async def check_cl3():
    """normalize() with location='Remote' -> location in context, should be flagged as non-geographic."""
    try:
        ctx = await normalize(
            mode="browse",
            raw_fields={"target_location": "Remote"},
            user_profile={},
            use_profile_fallback=False,
            thread_id="diag-cl3",
        )
        loc_val = ctx.location.value if ctx.location else None
        raw_loc = ctx.raw_location
        if loc_val or raw_loc:
            _record("CL3", OK, f'"Remote" -> location.value="{loc_val}", raw_location="{raw_loc}"')
        else:
            _record("CL3", WARN, '"Remote" -> no location set in context')
    except Exception as e:
        _record("CL3", FAIL, f"normalize() raised: {e}")


# ===================================================================
# Runner
# ===================================================================

def _run_sync_checks():
    # Cat 1
    check_c1()
    check_c2()
    check_c3()
    check_c4()
    check_c5()
    check_c6()
    # Cat 2
    check_i1()
    check_i2()
    check_i3()
    # Cat 3
    check_n1()
    check_n2()
    check_n3()
    # Cat 4
    check_l1_l4()
    check_l5()
    # Cat 5
    check_ci1()
    check_ci2()
    check_ci3()
    # Cat 6
    check_r1()
    check_r2()
    check_r3()
    check_r4()
    check_r5()
    check_r6()
    check_r7()
    check_r8()
    # Cat 7
    check_lc1()
    check_lc2()
    check_lc3()
    check_lc4()
    check_lc5()
    check_lc6()


async def _run_async_checks():
    await check_cl1()
    await check_cl2()
    await check_cl3()


def main():
    print("\n=== SEARCH PIPELINE STRUCTURAL INTEGRITY ===\n")

    _run_sync_checks()
    asyncio.run(_run_async_checks())

    # Print results grouped by category
    categories = {
        "C": "Constants Consistency",
        "I": "ILIKE Pattern Consistency",
        "N": "Normalizer -> Retriever Key Contract",
        "L": "Non-Geographic Location",
        "CI": "Compound Industry Protection",
        "R": "Ranker Signal Edge Cases",
        "LC": "Level Compatibility",
        "CL": "Cross-Layer Contract",
    }

    current_cat = ""
    for check_id, verdict, detail in Results:
        # Determine category prefix
        cat = ""
        for prefix in sorted(categories.keys(), key=len, reverse=True):
            if check_id.startswith(prefix):
                cat = prefix
                break

        if cat != current_cat:
            current_cat = cat
            print(f"\n[{categories.get(cat, cat)}]")

        color = {"OK": "\033[32m", "FAIL": "\033[31m", "WARN": "\033[33m"}.get(verdict, "")
        reset = "\033[0m" if color else ""
        print(f"  {check_id:<6} {color}{verdict:<5}{reset} {detail}")

    # Summary
    ok_count = sum(1 for _, v, _ in Results if v == OK)
    fail_count = sum(1 for _, v, _ in Results if v == FAIL)
    warn_count = sum(1 for _, v, _ in Results if v == WARN)
    total = len(Results)

    print(f"\nSUMMARY: {total} checks, {ok_count} OK, {fail_count} FAIL, {warn_count} WARN")

    return 1 if fail_count > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
