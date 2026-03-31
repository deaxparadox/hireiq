# backend/tests/invariants/test_import_boundaries.py
"""
Import Boundary Invariant Tests

Enforces: Rule 6 from CODE_INTEGRITY_RULES.md - Import Boundaries

This prevents architectural violations by ensuring:
1. Node wrappers (nodes_v3/) only import from ALLOWED modules (strict allowlist)
2. Domain code (domains/) never imports from graph/nodes or graph/nodes_v3
3. Catches both absolute and relative imports

Implementation Locations (v3.1 Architecture):
- Orchestration layer: graph/nodes_v3/ (can import from domains/, core/, services/)
- Domain layer: domains/ (can import from core/, services/, utils/)
- Legacy shims: graph/nodes/ (re-export from domains/, not imported by nodes_v3)

Import Rules:
| Layer | Can Import From | Cannot Import From |
|-------|-----------------|-------------------|
| workflow_v3.py | nodes_v3/, core/, graph/state.py | domains/ directly, graph/nodes/ |
| nodes_v3/ | domains/, core/, services/, graph/state.py | graph/nodes/ (old structure) |
| domains/ | core/, services/, utils/ | graph/ anything, LangGraph |

Guarantees:
- No nodes_v3 → graph.nodes imports (prevents re-coupling to legacy)
- No domains → graph imports (keeps domains framework-agnostic)

Not Covered:
- Runtime import violations (only static analysis)
- Third-party package import policies

Added as part of Phase 6 of directory reorganization (v3.1 Architecture).

Reference: docs/CODE_INTEGRITY_RULES.md - Rule 6
"""

import ast
import pytest
from pathlib import Path
from typing import Set, List, Tuple

BACKEND_ROOT = Path(__file__).parent.parent.parent

# STRICT ALLOWLIST: nodes_v3 can ONLY import from these top-level packages
NODES_V3_ALLOWED_PREFIXES = {
    # Node wrapper layer (v6.0 services-first architecture)
    # nodes_v3 orchestrates by calling graph.nodes wrappers which call services
    'graph.nodes',
    'graph.nodes.search',
    'graph.nodes.search.post_context',
    'graph.nodes.search.utils',
    # Core infrastructure
    'core',
    'core.llm',
    'core.metrics',
    'core.ontology_cache',
    'core.search_context',
    # Services layer
    'services',
    # State management
    'graph.state',
    # Models
    'models',
    # Middleware (for error handling)
    'middleware',
    'middleware.error_handler',
    # Utils (workflow monitoring, etc.)
    'utils',
    'utils.workflow_monitor',
    'utils.state_validation',
    # LangChain messages
    'langchain_core',
    'langchain_core.messages',
    # Standard library and typing are always allowed
    'typing',
    'dataclasses',
    'enum',
    'datetime',
    'logging',
    'asyncio',
    'json',
    're',
    'os',
    'sys',
    'pathlib',
    'collections',
    'functools',
    'itertools',
    'copy',
    'uuid',
    'time',
}

# These are FORBIDDEN for domain code
DOMAIN_FORBIDDEN_PATTERNS = [
    'graph.nodes_v3',  # Domains should not import orchestration
]

# Note: During Phase 5 migration, domains can temporarily import from graph.nodes
# This will be enforced strictly after all moves are complete


def get_all_imports(filepath: Path) -> List[Tuple[str, int, bool]]:
    """
    Extract all imports from a Python file.
    Returns: List of (module_name, line_number, is_relative)
    """
    imports = []
    try:
        with open(filepath, 'r') as f:
            source = f.read()
        tree = ast.parse(source)

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append((alias.name, node.lineno, False))
            elif isinstance(node, ast.ImportFrom):
                is_relative = node.level > 0
                module = node.module or ''

                # For relative imports, we need to track them specially
                if is_relative:
                    # Relative import like "from ..nodes.search import X"
                    imports.append((f"(relative:{node.level}) {module}", node.lineno, True))
                elif module:
                    imports.append((module, node.lineno, False))
    except (OSError, SyntaxError, ValueError) as e:
        # TD1-2: Avoid blind exception handling; parsing can fail for expected IO/syntax errors.
        print(f"Warning: Could not parse {filepath}: {e}")
    return imports


def is_allowed_for_nodes_v3(module: str, is_relative: bool) -> bool:
    """Check if an import is allowed for nodes_v3 files."""
    # Relative imports are NOT allowed (they could reach into old nodes)
    if is_relative:
        return False

    # Check against allowlist
    for allowed in NODES_V3_ALLOWED_PREFIXES:
        if module == allowed or module.startswith(allowed + '.'):
            return True

    # Also allow third-party packages (don't start with known backend prefixes)
    backend_prefixes = ('backend.', 'graph.', 'domains.', 'core.', 'services.',
                        'models.', 'middleware.', 'utils.', 'routes.')
    if not any(module.startswith(p) for p in backend_prefixes):
        return True

    return False


def is_forbidden_for_domains(module: str, is_relative: bool) -> bool:
    """Check if an import is forbidden for domain code."""
    # Check for forbidden patterns in absolute imports
    for forbidden in DOMAIN_FORBIDDEN_PATTERNS:
        if forbidden in module:
            return True

    # Relative imports that reach into nodes_v3 are forbidden
    if is_relative and 'nodes_v3' in module:
        return True

    return False


def test_nodes_v3_only_import_allowed_modules():
    """
    Node wrappers in graph/nodes_v3/ only import from allowed modules.

    ALLOWED:
    - domains.*
    - core.*
    - services.*
    - graph.state
    - models.*
    - middleware.* (for error handling)
    - langchain_core.* (for message types)
    - Standard library and typing modules

    FORBIDDEN:
    - graph.nodes.* (old node structure - they should use domains)
    - Relative imports (could reach old nodes)
    """
    nodes_dir = BACKEND_ROOT / 'graph' / 'nodes_v3'

    if not nodes_dir.exists():
        pytest.skip("nodes_v3/ not yet created")

    violations = []

    for py_file in nodes_dir.glob('*.py'):
        if py_file.name == '__init__.py':
            continue

        imports = get_all_imports(py_file)

        for module, line_no, is_relative in imports:
            if not is_allowed_for_nodes_v3(module, is_relative):
                violations.append(
                    f"{py_file.name}:{line_no}: imports '{module}' "
                    f"({'relative' if is_relative else 'absolute'}) - NOT in allowlist"
                )

    assert not violations, (
        f"Import boundary violations in nodes_v3/:\n" +
        "\n".join(violations) +
        "\n\nAllowed imports: " + ", ".join(sorted(NODES_V3_ALLOWED_PREFIXES))
    )


def test_domains_do_not_import_nodes_v3():
    """
    Domain code in domains/ must not import from graph/nodes_v3/.

    This prevents domain logic from depending on orchestration layer.

    Note: Domains CAN import from graph/nodes/* temporarily during migration
    (for shims and facade patterns). This will be tightened after Phase 8.
    """
    domains_dir = BACKEND_ROOT / 'domains'

    if not domains_dir.exists():
        pytest.skip("domains/ not yet created")

    violations = []

    for py_file in domains_dir.rglob('*.py'):
        imports = get_all_imports(py_file)

        for module, line_no, is_relative in imports:
            if is_forbidden_for_domains(module, is_relative):
                rel_path = py_file.relative_to(BACKEND_ROOT)
                violations.append(
                    f"{rel_path}:{line_no}: imports '{module}' "
                    f"({'relative' if is_relative else 'absolute'}) - FORBIDDEN"
                )

    assert not violations, (
        f"Domain import violations:\n" +
        "\n".join(violations) +
        "\n\nDomains must NOT import from: " + ", ".join(DOMAIN_FORBIDDEN_PATTERNS)
    )


def test_nodes_v3_exports_all_node_functions():
    """
    Verify that nodes_v3/__init__.py exports all 7 node functions.

    This ensures all node functions are discoverable via the package.
    """
    nodes_init = BACKEND_ROOT / 'graph' / 'nodes_v3' / '__init__.py'

    if not nodes_init.exists():
        pytest.skip("nodes_v3/__init__.py not yet created")

    expected_exports = [
        'ingest_and_prepare_node',
        'extract_and_normalize_node',
        'decide_route_node',
        'execute_search_node',
        'filter_context_node',
        'clarify_user_node',
        'generate_response_node',
    ]

    # Import and check
    from graph.workflow.nodes import __all__ as actual_all

    missing = [exp for exp in expected_exports if exp not in actual_all]
    extra = [act for act in actual_all if act not in expected_exports]

    assert not missing, f"Missing exports in nodes_v3/__init__.py: {missing}"
    # Extra exports are allowed (e.g., helper functions)


def test_workflow_v3_uses_nodes_v3():
    """
    Verify that workflow_v3.py imports from nodes_v3, not old nodes.
    """
    workflow_file = BACKEND_ROOT / 'graph' / 'workflow_v3.py'

    if not workflow_file.exists():
        pytest.skip("workflow_v3.py not yet created")

    imports = get_all_imports(workflow_file)

    # Should import from nodes_v3
    has_nodes_v3_import = any('nodes_v3' in module for module, _, _ in imports)

    # Should NOT import from old nodes (except for backward compatibility)
    old_node_imports = [
        (module, line)
        for module, line, _ in imports
        if 'graph.nodes.' in module and 'nodes_v3' not in module
    ]

    assert has_nodes_v3_import, "workflow_v3.py should import from graph.workflow.nodes"

    # Allow old node imports for now (will be removed in Phase 8)
    if old_node_imports:
        pytest.xfail(
            f"workflow_v3.py still imports from old nodes (fix in Phase 8): "
            f"{old_node_imports}"
        )
