# backend/tests/invariants/test_architecture_boundaries.py
"""
Architecture Boundary Invariant Tests

Enforces: INVARIANTS.md - Layer Boundaries

These tests ensure that architectural layers don't violate their documented contracts:
1. Filtering layer must not depend on tiering
2. Tiering layer must be read-only (no DB writes)
3. Database models must not store tier information
4. Filtering must only use fact fields (language, location)

Implementation Note:
- Uses string matching on source code for simplicity
- Future improvement: Replace with ast.walk() for more resilient detection

NOTE: jobs.description is persisted but NOT used in tiering/scoring.
It exists for future skills extraction. This is documented, not enforced via CI
(no brittle string-based test for usage patterns).

Reference: backend/INVARIANTS.md - Section 5: Layer Boundaries
"""

import inspect
import pytest
from pathlib import Path

BACKEND_ROOT = Path(__file__).parent.parent.parent


class TestLayerBoundaries:
    """Ensure layers don't violate documented boundaries from INVARIANTS.md."""

    def test_filtering_cannot_import_tiering(self):
        """
        INVARIANT: Filtering layer must not depend on tiering.

        Filtering happens BEFORE tiering in the pipeline:
        Search → Filtering → Classification → Tiering

        If filtering imports tiering, it creates circular dependency
        and violates the pipeline order.
        """
        fact_filter_path = BACKEND_ROOT / 'services' / 'filtering' / 'fact_filter_service.py'

        if not fact_filter_path.exists():
            pytest.skip("fact_filter_service.py not found")

        source = fact_filter_path.read_text()

        violations = []
        if "from services.tiering" in source:
            violations.append("Imports 'from services.tiering'")
        if "import tiering" in source:
            violations.append("Imports 'import tiering'")
        if "from ..tiering" in source:
            violations.append("Relative imports from tiering")

        assert not violations, (
            f"Filtering layer imports tiering (INVARIANT VIOLATION):\n" +
            "\n".join(f"  - {v}" for v in violations) +
            "\n\nReference: INVARIANTS.md - Section 5: Layer Boundaries"
        )

    def test_tiering_is_read_only(self):
        """
        INVARIANT: Tiering service must not write to database.

        Tiering receives data FROM search, it never fetches or writes.
        Search handles retrieval. Tiering only classifies.

        Note: Tiering MAY read from DB to fetch jobs for classification,
        but MUST NOT write back any tier results to the database.
        """
        tiering_path = BACKEND_ROOT / 'services' / 'tiering' / 'company_tiering_service.py'

        if not tiering_path.exists():
            pytest.skip("company_tiering_service.py not found")

        source = tiering_path.read_text()

        # Check for write operations (these would violate the invariant)
        write_violations = []

        # Direct write operations
        if ".insert(" in source:
            write_violations.append(".insert() - direct DB insert")
        if ".upsert(" in source:
            write_violations.append(".upsert() - direct DB upsert")
        if ".delete(" in source:
            write_violations.append(".delete() - direct DB delete")

        # Exclude .update() check as it may be used for dict operations
        # Focus on DB write operations specifically

        assert not write_violations, (
            f"Tiering service has write operations (INVARIANT VIOLATION):\n" +
            "\n".join(f"  - {v}" for v in write_violations) +
            "\n\nTiering must be read-only. Tier labels are VIEW-level, not stored." +
            "\nReference: INVARIANTS.md - Section 2: Where Tier A/B/C May Exist"
        )

    def test_filtering_only_uses_fact_fields(self):
        """
        INVARIANT: Filtering must only use documented fact fields.

        Fact fields (from INVARIANTS.md):
        - working_language_pref (language)
        - target_location (location)

        Filtering MUST NOT use:
        - target_role (preference, not fact)
        - resume_skills (preference, not fact)
        - career_level (preference, not fact)
        - skill_ids (scoring accelerator, not fact)
        """
        fact_filter_path = BACKEND_ROOT / 'services' / 'filtering' / 'fact_filter_service.py'

        if not fact_filter_path.exists():
            pytest.skip("fact_filter_service.py not found")

        source = fact_filter_path.read_text()

        # Fields that filtering must NOT read (these are preferences, not facts)
        forbidden_fields = [
            "target_role",      # Preference field - used in tiering, not filtering
            "career_level",     # Preference field - no hard constraint on levels
            "skill_ids",        # Scoring accelerator - not a fact
            # Note: resume_skills is allowed in scoring but not filtering
        ]

        violations = []
        for field in forbidden_fields:
            # Check for dict access patterns
            if f'["{field}"]' in source or f"['{field}']" in source:
                violations.append(f"Dict access: ['{field}']")
            if f'.get("{field}"' in source or f".get('{field}'" in source:
                violations.append(f"Dict get: .get('{field}')")

        assert not violations, (
            f"Filtering uses non-fact fields (INVARIANT VIOLATION):\n" +
            "\n".join(f"  - {v}" for v in violations) +
            "\n\nFiltering may only use FACT fields: working_language_pref, target_location" +
            "\nReference: INVARIANTS.md - Section 1: Table Responsibilities"
        )


class TestTierStorageInvariants:
    """Ensure tier labels are not stored in database models."""

    def test_company_model_has_no_tier_fields(self):
        """
        INVARIANT: Tier A/B/C is a VIEW-level concept, not stored in database.

        The companies table/model must not have fields like:
        - tier
        - tier_label
        - tier_score
        - fit_score
        - relevance

        These are computed at runtime by CompanyTieringService.
        """
        # Check the profile.py which contains CompanyInfo model
        profile_path = BACKEND_ROOT / 'models' / 'profile.py'

        if not profile_path.exists():
            pytest.skip("models/profile.py not found")

        source = profile_path.read_text()

        # Tier-related fields that should NOT be in DB models
        tier_fields = [
            "tier:",           # Field definition like "tier: str"
            "tier_label:",     #
            "tier_score:",     #
            "fit_score:",      #
            "relevance:",      # Relevance is computed, not stored
        ]

        violations = []
        for field in tier_fields:
            # Check for field definitions in Pydantic models
            if field in source:
                # Exclude comments
                lines = source.split('\n')
                for i, line in enumerate(lines, 1):
                    if field in line and not line.strip().startswith('#'):
                        violations.append(f"Line {i}: {line.strip()}")

        assert not violations, (
            f"Company model has tier fields (INVARIANT VIOLATION):\n" +
            "\n".join(f"  - {v}" for v in violations) +
            "\n\nTier labels are VIEW-level, computed at runtime by CompanyTieringService." +
            "\nReference: INVARIANTS.md - Section 2: Where Tier A/B/C May Exist"
        )

    def test_db_schema_has_no_tier_columns(self):
        """
        INVARIANT: Database schema must not have tier columns.

        Check SQL migrations for tier-related columns.
        """
        migrations_dir = BACKEND_ROOT.parent / 'database'

        if not migrations_dir.exists():
            pytest.skip("database/ directory not found")

        tier_patterns = [
            "tier VARCHAR",
            "tier_label VARCHAR",
            "tier_score",
            "fit_score",
            "relevance DECIMAL",
            "relevance FLOAT",
        ]

        violations = []

        for sql_file in migrations_dir.glob('*.sql'):
            content = sql_file.read_text().lower()
            for pattern in tier_patterns:
                if pattern.lower() in content:
                    violations.append(f"{sql_file.name}: contains '{pattern}'")

        assert not violations, (
            f"Database schema has tier columns (INVARIANT VIOLATION):\n" +
            "\n".join(f"  - {v}" for v in violations) +
            "\n\nTier is VIEW-level only, never stored in database." +
            "\nReference: INVARIANTS.md - Section 2: Where Tier A/B/C May Exist"
        )


class TestOntologyKeyUsage:
    """Ensure ontology keys are used correctly per INVARIANTS.md."""

    def test_deprecated_keys_not_queried(self):
        """
        INVARIANT: Deprecated ontology keys should not be queried for filtering.

        Deprecated keys (100% NULL):
        - career_level_key
        - profession_keys

        These may be returned in responses but should NOT be used for:
        - Hard filtering
        - Search queries
        - Tier assignment logic
        """
        tiering_path = BACKEND_ROOT / 'services' / 'tiering' / 'company_tiering_service.py'

        if not tiering_path.exists():
            pytest.skip("company_tiering_service.py not found")

        source = tiering_path.read_text()

        deprecated_keys = ["career_level_key", "profession_keys"]

        violations = []
        for key in deprecated_keys:
            # Check for query usage (not just returning the field)
            if f'.eq("{key}"' in source or f".eq('{key}'" in source:
                violations.append(f"Query filter: .eq('{key}')")
            if f'.contains("{key}"' in source or f".contains('{key}'" in source:
                violations.append(f"Contains filter: .contains('{key}')")
            if f'.in_("{key}"' in source or f".in_('{key}'" in source:
                violations.append(f"In filter: .in_('{key}')")

        assert not violations, (
            f"Deprecated ontology keys used in queries (INVARIANT VIOLATION):\n" +
            "\n".join(f"  - {v}" for v in violations) +
            "\n\nDeprecated keys (100% NULL): career_level_key, profession_keys" +
            "\nReference: INVARIANTS.md - Section 4: Field Classification"
        )


class TestBrowseChatParity:
    """Ensure /browse and /chat converge at tiering."""

    def test_both_endpoints_use_same_tiering_service(self):
        """
        INVARIANT: /browse and /chat must use the same tiering logic.

        Both endpoints should call CompanyTieringService.compute_company_tiers().
        If they use different tiering implementations, that's a bug.
        """
        browse_service_path = BACKEND_ROOT / 'services' / 'user' / 'browse_service.py'

        if not browse_service_path.exists():
            pytest.skip("browse_service.py not found")

        source = browse_service_path.read_text()

        # Check that browse service imports or uses tiering service
        uses_tiering = (
            "CompanyTieringService" in source or
            "compute_company_tiers" in source or
            "from services.tiering" in source or
            "execute_core_search" in source  # Which calls tiering internally
        )

        assert uses_tiering, (
            "Browse service does not use CompanyTieringService (INVARIANT VIOLATION)\n" +
            "\n/browse and /chat must converge at the same tiering logic." +
            "\nReference: INVARIANTS.md - Section 3: How /browse and /chat Differ"
        )
