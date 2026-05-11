#!/usr/bin/env python3
"""Drift check between backend/config/settings.py and .env.example.

A new env var added to settings.py without a matching entry in
.env.example is invisible to the deploy checklist — the prod env is
likely missing it, and users hit a runtime error far from where the
config was added.

Exits non-zero (and prints a list) when settings.py references env
vars that .env.example does not document. Intended to run in CI.

Usage:
    python backend/scripts/check_env_drift.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SETTINGS = ROOT / "backend" / "config" / "settings.py"
ENV_EXAMPLE = ROOT / ".env.example"

# Vars that are read by settings.py but legitimately don't need to be in
# .env.example — e.g. they have safe defaults and are only set on prod
# platforms (Railway/Vercel/etc.). Add to this set with a justification.
WHITELIST: set[str] = {
    # Platform-injected (set by Railway/Render/Vercel, not by humans):
    "RAILWAY_ENVIRONMENT",
    "RAILWAY_PROJECT_ID",
    "RENDER",
    "DYNO",
    "VERCEL",
    "FLY_APP_NAME",
    # Computed at runtime from server timezone, not user-configured:
    "TZ",
}

ENV_PATTERN = re.compile(
    r"""os\.(?:getenv|environ\.get|environ\[)\(?\s*["']([A-Z][A-Z0-9_]+)["']""",
    re.VERBOSE,
)


def env_vars_referenced(path: Path) -> set[str]:
    if not path.exists():
        return set()
    src = path.read_text(encoding="utf-8")
    return set(ENV_PATTERN.findall(src))


def env_vars_documented(path: Path) -> set[str]:
    """Parse .env.example. Counts both `KEY=value` and commented `# KEY=`.

    The commented form is how we leave a slot for a secret without baking
    a default into the example — still counts as 'documented'."""
    if not path.exists():
        return set()
    out: set[str] = set()
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        # Strip optional leading comment marker so `# FOO=` matches too.
        if line.startswith("#"):
            line = line[1:].lstrip()
        if not line or "=" not in line:
            continue
        key = line.split("=", 1)[0].strip()
        if re.fullmatch(r"[A-Z][A-Z0-9_]+", key):
            out.add(key)
    return out


def main() -> int:
    referenced = env_vars_referenced(SETTINGS)
    documented = env_vars_documented(ENV_EXAMPLE)

    missing = sorted(referenced - documented - WHITELIST)
    if not missing:
        print(f"OK: all {len(referenced)} env vars referenced in settings.py are in .env.example")
        return 0

    print("FAIL: env-var drift detected.")
    print(f"  settings.py references {len(referenced)} env vars")
    print(f"  .env.example documents {len(documented)} env vars")
    print(f"  {len(missing)} undocumented:")
    for name in missing:
        print(f"    - {name}")
    print()
    print("Either add each to .env.example (with a sensible default or a")
    print("commented placeholder) or add it to WHITELIST in this script")
    print("with a one-line justification for why it stays undocumented.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
