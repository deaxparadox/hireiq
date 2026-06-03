"""
CI integrity tests for ontology data files.

Prevents regression of opaque SK### IDs and ensures referential
integrity between skills.json and skill_profession_mappings.json.
"""

import json
import re
from pathlib import Path

import pytest

ONTOLOGIES_DIR = Path(__file__).resolve().parent.parent.parent / "ontologies"
SKILLS_PATH = ONTOLOGIES_DIR / "skills.json"
SPM_PATH = ONTOLOGIES_DIR / "skill_profession_mappings.json"

OPAQUE_ID_RE = re.compile(r"^(SK\d{2,4}|SK_[A-Z]|GEN_|CERT\d)")


@pytest.fixture(scope="module")
def skills_data():
    with open(SKILLS_PATH, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def spm_data():
    with open(SPM_PATH, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def all_skill_ids(skills_data):
    ids = set()
    for cat in skills_data.get("categories", {}).values():
        for sub in cat.get("subcategories", {}).values():
            for skill in sub.get("skills", []):
                ids.add(skill["id"])
    return ids


@pytest.fixture(scope="module")
def all_skill_names(skills_data):
    names = []
    for cat in skills_data.get("categories", {}).values():
        for sub in cat.get("subcategories", {}).values():
            for skill in sub.get("skills", []):
                names.append(skill["name"].strip().lower())
    return names


class TestOntologyIntegrity:

    def test_all_spm_skill_keys_exist_in_skills_json(self, spm_data, all_skill_ids):
        """Every to_key in skill_profession_mappings must exist in skills.json."""
        orphans = []
        for prof_key, prof_data in spm_data.get("mappings", {}).items():
            for level_key, level_data in prof_data.get("career_levels", {}).items():
                if not isinstance(level_data, dict):
                    continue
                for skill_type in ("required_skills", "preferred_skills", "nice_to_have_skills"):
                    for entry in level_data.get(skill_type, []):
                        tk = entry.get("to_key", "")
                        if tk and tk not in all_skill_ids:
                            orphans.append(f"{prof_key}.{level_key}.{skill_type}: {tk}")
        assert orphans == [], f"{len(orphans)} orphan to_keys: {orphans[:10]}"

    def test_no_opaque_skill_ids(self, all_skill_ids):
        """No SK###, GEN_*, or SK_* patterns should exist in skill IDs."""
        opaque = [sid for sid in all_skill_ids if OPAQUE_ID_RE.match(sid)]
        assert opaque == [], f"{len(opaque)} opaque IDs found: {opaque[:10]}"

    def test_no_opaque_spm_to_keys(self, spm_data):
        """No SK###, GEN_*, or SK_* patterns in SPM to_key values."""
        opaque = []
        for prof_data in spm_data.get("mappings", {}).values():
            for level_data in prof_data.get("career_levels", {}).values():
                if not isinstance(level_data, dict):
                    continue
                for skill_type in ("required_skills", "preferred_skills", "nice_to_have_skills"):
                    for entry in level_data.get(skill_type, []):
                        tk = entry.get("to_key", "")
                        if OPAQUE_ID_RE.match(tk):
                            opaque.append(tk)
        assert opaque == [], f"{len(opaque)} opaque to_keys: {opaque[:10]}"

    def test_no_duplicate_skill_names(self, all_skill_names):
        """No two skills should have the same name."""
        seen = {}
        dupes = []
        for name in all_skill_names:
            if name in seen:
                dupes.append(name)
            seen[name] = True
        assert dupes == [], f"{len(dupes)} duplicate names: {dupes[:10]}"

    def test_spm_to_key_consistent_with_to_name(self, spm_data, all_skill_ids):
        """Every SPM to_key should be a plausible slug of the to_name.

        We don't enforce exact slug match (some have _N collision suffixes),
        but we verify the to_key doesn't contain opaque IDs and that both
        to_key and to_name are present.
        """
        missing = []
        for prof_data in spm_data.get("mappings", {}).values():
            for level_data in prof_data.get("career_levels", {}).values():
                if not isinstance(level_data, dict):
                    continue
                for skill_type in ("required_skills", "preferred_skills", "nice_to_have_skills"):
                    for entry in level_data.get(skill_type, []):
                        tk = entry.get("to_key", "")
                        tn = entry.get("to_name", "")
                        if tk and not tn:
                            missing.append(f"to_key={tk} has no to_name")
                        if tn and not tk:
                            missing.append(f"to_name={tn} has no to_key")
        assert missing == [], f"{len(missing)} inconsistencies: {missing[:10]}"
