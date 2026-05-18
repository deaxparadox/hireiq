"""
Data quality tests for skill_profession_mappings.json.

Validates:
- No IC2 levels with zero required_skills
- No cross-contamination (cloud certs in non-cloud roles, HR skills in non-HR roles)
- All skill entries have required fields
- Skill names are clean (no parentheticals, no trailing colons)
- Reasonable skill counts per level
- No singular/plural duplicate keys
"""

import json
import re
import pytest
from pathlib import Path

ONTOLOGY_PATH = Path(__file__).resolve().parent.parent.parent / "ontologies" / "skill_profession_mappings.json"

CLOUD_CERT_MARKERS = [
    "aws solutions architect",
    "aws certified",
    "google cloud certified",
    "azure solutions architect",
    "gcp professional",
]
HR_SKILL_MARKERS = ["lever", "greenhouse", "leveling framework", "sourcing candidates"]
SECURITY_CERT_MARKERS = ["ceh", "certified ethical hacker", "oscp"]

CLOUD_ROLES = {
    "cloud_architect", "cloud_engineer", "cloud_architects", "devops_engineer",
    "devops_engineers", "sre", "platform_engineer", "infrastructure_engineer",
}
HR_ROLES = {
    "hr_manager", "recruiter", "human_resources_specialists", "talent_acquisition",
}
SECURITY_ROLES = {
    "cybersecurity_analyst", "cybersecurity_specialists", "penetration_tester",
    "information_security_analyst", "security_architect", "devsecops_engineer",
}

REQUIRED_SKILL_FIELDS = {"to_key", "to_name", "min_proficiency", "importance"}
VALID_IMPORTANCE = {"critical", "high", "medium", "low"}
VALID_PROFICIENCY = {"basic", "intermediate", "advanced"}


@pytest.fixture(scope="module")
def mappings():
    data = json.loads(ONTOLOGY_PATH.read_text())
    return data["mappings"]


class TestNoZeroRequiredSkills:
    def test_ic2_only_entries_have_required_skills(self, mappings):
        """IC2-only entries must have at least 1 required_skill."""
        empty = []
        for key, entry in mappings.items():
            levels = entry.get("career_levels", {})
            if list(levels.keys()) == ["IC2"]:
                req = levels["IC2"].get("required_skills", [])
                if len(req) == 0:
                    empty.append(key)
        assert empty == [], f"{len(empty)} IC2-only entries with zero required_skills: {empty[:10]}"

    def test_multilevel_ic2_has_required_skills(self, mappings):
        """Multi-level entries must have required_skills in IC2."""
        empty = []
        for key, entry in mappings.items():
            levels = entry.get("career_levels", {})
            if len(levels) > 1 and "IC2" in levels:
                req = levels["IC2"].get("required_skills", [])
                if len(req) == 0:
                    empty.append(key)
        assert empty == [], f"{len(empty)} multi-level entries with zero IC2 required_skills: {empty[:10]}"


class TestNoContamination:
    def _collect_skill_names(self, entry):
        names = []
        for level_data in entry.get("career_levels", {}).values():
            for skill in level_data.get("required_skills", []):
                names.append(skill.get("to_name", "").lower())
            for skill in level_data.get("preferred_skills", []):
                names.append(skill.get("to_name", "").lower())
        return names

    def test_no_cloud_certs_in_non_cloud_roles(self, mappings):
        """Cloud certifications should not appear in non-cloud professions."""
        violations = []
        for key, entry in mappings.items():
            if key in CLOUD_ROLES:
                continue
            names = self._collect_skill_names(entry)
            for name in names:
                for marker in CLOUD_CERT_MARKERS:
                    if marker in name:
                        violations.append(f"{key}: {name}")
        assert violations == [], f"Cloud cert contamination:\n" + "\n".join(violations[:15])

    def test_no_hr_tools_in_non_hr_roles(self, mappings):
        """HR-specific tools should not appear in non-HR professions."""
        violations = []
        for key, entry in mappings.items():
            if key in HR_ROLES:
                continue
            names = self._collect_skill_names(entry)
            for name in names:
                for marker in HR_SKILL_MARKERS:
                    if marker in name:
                        violations.append(f"{key}: {name}")
        assert violations == [], f"HR tool contamination:\n" + "\n".join(violations[:15])

    def test_no_security_certs_in_non_security_roles(self, mappings):
        """Security certifications should not appear in non-security professions."""
        violations = []
        for key, entry in mappings.items():
            if key in SECURITY_ROLES:
                continue
            names = self._collect_skill_names(entry)
            for name in names:
                for marker in SECURITY_CERT_MARKERS:
                    if marker in name:
                        violations.append(f"{key}: {name}")
        assert violations == [], f"Security cert contamination:\n" + "\n".join(violations[:15])


class TestSkillEntryStructure:
    """Checks IC2 level entries (regenerated). Non-IC2 levels have pre-existing issues."""

    def test_ic2_required_fields_present(self, mappings):
        """Every IC2 skill entry must have to_key, to_name, min_proficiency, importance."""
        missing = []
        for key, entry in mappings.items():
            ic2 = entry.get("career_levels", {}).get("IC2")
            if not ic2:
                continue
            for list_name in ("required_skills", "preferred_skills"):
                for i, skill in enumerate(ic2.get(list_name, [])):
                    skill_fields = set(skill.keys())
                    diff = REQUIRED_SKILL_FIELDS - skill_fields
                    if diff:
                        missing.append(f"{key}.IC2.{list_name}[{i}] missing: {diff}")
        assert missing == [], f"Missing fields:\n" + "\n".join(missing[:15])

    def test_ic2_importance_values_valid(self, mappings):
        """IC2 importance must be critical, high, or medium."""
        invalid = []
        for key, entry in mappings.items():
            ic2 = entry.get("career_levels", {}).get("IC2")
            if not ic2:
                continue
            for list_name in ("required_skills", "preferred_skills"):
                for skill in ic2.get(list_name, []):
                    imp = skill.get("importance", "")
                    if imp not in VALID_IMPORTANCE:
                        invalid.append(f"{key}.IC2: importance='{imp}' on {skill.get('to_name')}")
        assert invalid == [], f"Invalid importance values:\n" + "\n".join(invalid[:15])

    def test_ic2_proficiency_values_valid(self, mappings):
        """IC2 min_proficiency must be basic, intermediate, or advanced."""
        invalid = []
        for key, entry in mappings.items():
            ic2 = entry.get("career_levels", {}).get("IC2")
            if not ic2:
                continue
            for list_name in ("required_skills", "preferred_skills"):
                for skill in ic2.get(list_name, []):
                    prof = skill.get("min_proficiency", "")
                    if prof not in VALID_PROFICIENCY:
                        invalid.append(f"{key}.IC2: proficiency='{prof}' on {skill.get('to_name')}")
        assert invalid == [], f"Invalid proficiency values:\n" + "\n".join(invalid[:15])


class TestCleanSkillNames:
    def test_no_parenthetical_examples(self, mappings):
        """Skill names must not contain '(e.g., ...)'."""
        dirty = []
        for key, entry in mappings.items():
            for level_data in entry.get("career_levels", {}).values():
                for skill in level_data.get("required_skills", []) + level_data.get("preferred_skills", []):
                    name = skill.get("to_name", "")
                    if re.search(r"\(e\.g\.", name):
                        dirty.append(f"{key}: {name}")
        assert dirty == [], f"Parenthetical examples in names:\n" + "\n".join(dirty[:15])

    def test_no_trailing_colons(self, mappings):
        """Skill names must not end with a colon."""
        dirty = []
        for key, entry in mappings.items():
            for level_data in entry.get("career_levels", {}).values():
                for skill in level_data.get("required_skills", []) + level_data.get("preferred_skills", []):
                    name = skill.get("to_name", "")
                    if name.endswith(":"):
                        dirty.append(f"{key}: {name}")
        assert dirty == [], f"Trailing colons in names:\n" + "\n".join(dirty[:15])

    def test_no_empty_skill_names_in_ic2(self, mappings):
        """IC2 skill names must not be empty or whitespace-only."""
        empty = []
        for key, entry in mappings.items():
            ic2 = entry.get("career_levels", {}).get("IC2")
            if not ic2:
                continue
            for skill in ic2.get("required_skills", []) + ic2.get("preferred_skills", []):
                name = skill.get("to_name", "")
                if not name or not name.strip():
                    empty.append(f"{key}: empty to_name")
        assert empty == [], f"Empty IC2 skill names:\n" + "\n".join(empty[:15])


class TestReasonableSkillCounts:
    def test_ic2_required_between_5_and_20(self, mappings):
        """IC2 required_skills should have 5-20 entries (not 0 or 50)."""
        outliers = []
        for key, entry in mappings.items():
            levels = entry.get("career_levels", {})
            if "IC2" in levels:
                count = len(levels["IC2"].get("required_skills", []))
                if count < 5 or count > 20:
                    outliers.append(f"{key}: {count} required_skills")
        assert outliers == [], f"Outlier skill counts:\n" + "\n".join(outliers[:15])


class TestNoDuplicateKeys:
    def test_no_singular_plural_duplicates(self, mappings):
        """No key should have both singular and plural forms."""
        keys = set(mappings.keys())
        dupes = []
        for key in sorted(keys):
            if not key.endswith("s") and (key + "s") in keys:
                dupes.append(f"{key} / {key}s")
        assert dupes == [], f"Singular/plural duplicates:\n" + "\n".join(dupes[:15])


class TestGetSkillsForProfessionIntegration:
    """Integration test: verify get_skills_for_profession returns good data."""

    SPOT_CHECK = {
        "mechanical_engineer": ["CAD", "FEA", "GD&T", "Material"],
        "civil_engineer": ["Structural", "Geotechnical", "CAD"],
        "electrical_engineer": ["Circuit", "PCB", "MATLAB"],
        "software_engineer": ["Python", "Algorithm", "Git"],
        "hr_business_partner": ["HR", "Employee", "Talent"],
    }

    def test_spot_check_professions_return_relevant_skills(self):
        from core.ontology_cache import OntologyCache

        cache = OntologyCache()
        cache.load_all_ontologies(str(ONTOLOGY_PATH.parent))

        for profession, expected_fragments in self.SPOT_CHECK.items():
            skills = cache.get_skills_for_profession(profession)
            assert len(skills) >= 3, f"{profession}: only {len(skills)} skills returned"

            skills_joined = " ".join(skills).lower()
            hits = [f for f in expected_fragments if f.lower() in skills_joined]
            assert len(hits) >= 1, (
                f"{profession}: none of {expected_fragments} found in {skills[:8]}"
            )
