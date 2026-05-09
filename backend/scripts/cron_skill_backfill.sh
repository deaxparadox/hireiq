#!/usr/bin/env bash
# cron_skill_backfill.sh — wrapper for backfill_extracted_skills.py.
#
# Cron-safe: idempotent (--all drains until 0 rows), explicit venv
# activation, and exit-on-error so failures show up in `mailto`-style
# cron output. See docs/SKILL_BACKFILL.md for the recommended crontab
# entry.
#
# Usage from cron:
#   0 5 */3 * * /path/to/repo/backend/scripts/cron_skill_backfill.sh \
#                   >> /var/log/skill-backfill.log 2>&1
#
# Required environment (loaded from backend/.env if present):
#   SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, GOOGLE_API_KEY

set -euo pipefail

# Resolve repo paths from the script's own location so cron can call us
# from anywhere without a hardcoded $HOME.
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(dirname -- "$SCRIPT_DIR")"
REPO_DIR="$(dirname -- "$BACKEND_DIR")"
VENV_DIR="${VENV_DIR:-$REPO_DIR/venv}"

if [[ ! -x "$VENV_DIR/bin/python" ]]; then
    echo "[cron_skill_backfill] venv not found at $VENV_DIR — set VENV_DIR or create the venv" >&2
    exit 1
fi

# Load .env if present so we get SUPABASE_*, GOOGLE_API_KEY etc.
# (cron's environment is minimal, so skipping this guarantees a 'database
# not available' exit.)
if [[ -f "$BACKEND_DIR/.env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$BACKEND_DIR/.env"
    set +a
fi

cd "$BACKEND_DIR"

# Larger batch + drain mode is the recommended cron config:
# - 200 jobs/batch keeps each Gemini bucket-fill brief
# - --all loops until 0 jobs remain
# - --max-batches caps wall time so cron doesn't run unbounded
echo "[cron_skill_backfill] starting at $(date -u +%FT%TZ)"
"$VENV_DIR/bin/python" scripts/backfill_extracted_skills.py \
    --all \
    --batch-size "${BATCH_SIZE:-200}" \
    --max-batches "${MAX_BATCHES:-50}"
echo "[cron_skill_backfill] finished at $(date -u +%FT%TZ)"
