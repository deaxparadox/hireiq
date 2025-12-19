#!/usr/bin/env python3
"""
Backup Ontologies

Creates a timestamped backup of all ontology files before normalization.
Safety measure: no normalization should proceed without backup.
"""

import shutil
from datetime import datetime
from pathlib import Path

ONTOLOGIES_DIR = Path(__file__).parent.parent / "ontologies"
BACKUP_DIR = ONTOLOGIES_DIR / "backups"

# Files to backup (all JSON except reports)
ONTOLOGY_FILES = [
    "professions.json",
    "industries.json",
    "skills.json",
    "career_levels.json",
    "languages.json",
    "locations.json",
    "education.json",
    "profession_to_industries.json",
    "industry_to_professions.json",
    "skill_profession_mappings.json",
    "education_to_professions.json",
    "education_to_industries.json",
]


def create_backup() -> Path:
    """Create timestamped backup directory with all ontology files."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / timestamp

    backup_path.mkdir(parents=True, exist_ok=True)

    backed_up = []
    for fname in ONTOLOGY_FILES:
        src = ONTOLOGIES_DIR / fname
        if src.exists():
            dst = backup_path / fname
            shutil.copy2(src, dst)
            backed_up.append(fname)

    print(f"Backup created: {backup_path}")
    print(f"Files backed up: {len(backed_up)}")
    for f in backed_up:
        print(f"  - {f}")

    # Write manifest
    manifest = backup_path / "MANIFEST.txt"
    manifest.write_text(
        f"Backup created: {timestamp}\n"
        f"Files: {len(backed_up)}\n"
        f"\n".join(backed_up)
    )

    return backup_path


if __name__ == "__main__":
    create_backup()
