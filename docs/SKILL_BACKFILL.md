# Skill Extraction Backfill — Operator Runbook

The `jobs.extracted_skills` column is the primary skill signal across
the search/ranking pipeline. When it's NULL, every consumer falls back
to PredictLeads `tags` — which a 2026-04 audit found mismatched the
actual job ~50% of the time.

A 2026-05-08 audit found only **0.7%** of jobs (626 / 87,257) had
`extracted_skills` populated. The script ran once on 2026-04-20 and
nothing scheduled it again. This runbook is the playbook for fixing
that and keeping it fixed.

## Step 1 — confirm coverage and credentials

From the repo root:

```bash
cd backend
source ../venv/bin/activate
python scripts/backfill_extracted_skills.py --report
```

Expected output: a table showing total jobs, jobs with
`extracted_skills`, jobs with `tags`, and the count pending backfill.
If the script can't reach Supabase you'll see
`Database not available. Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY` —
fix that before continuing.

You also need `GOOGLE_API_KEY` set (Gemini does the extraction). The
script reads from `backend/.env` automatically.

## Step 2 — initial drain

This is a **one-time large backfill** that processes every existing job
with a NULL `extracted_skills`. At ~1 second per job (Gemini call +
rate-limit pause) the math is roughly: 87,000 jobs × 1s ≈ 24 hours of
wall-clock time, but it's idempotent — safe to interrupt and resume.

```bash
# Dry-run first on a small batch to confirm the prompt/parse still works:
python scripts/backfill_extracted_skills.py --batch-size 5 --dry-run

# Real drain. Use a tmux/screen session — it'll run for hours.
python scripts/backfill_extracted_skills.py --all --batch-size 200
```

The `--all` flag loops batches until the WHERE clause matches zero rows.
Re-running after a Ctrl-C picks up where it left off (the WHERE is
`extracted_skills IS NULL`, so completed jobs are excluded automatically).

When it finishes, the script prints a coverage report. Sanity-check that
"Pending backfill" is near zero.

## Step 3 — set up cron so this stays fixed

PredictLeads syncs new jobs every 3 days at 03:00 UTC. We run the
backfill 2 hours later so newly-synced rows are picked up the same
morning. The wrapper script `backend/scripts/cron_skill_backfill.sh`
handles venv activation, `.env` loading, and `--all` invocation:

```cron
# /etc/cron.d/skill-backfill  (or `crontab -e`)
0 5 */3 * * /path/to/repo/backend/scripts/cron_skill_backfill.sh \
    >> /var/log/skill-backfill.log 2>&1
```

Tunables (set in the cron environment if needed):

| Var | Default | What it controls |
|---|---|---|
| `BATCH_SIZE` | 200 | Jobs per Gemini call burst |
| `MAX_BATCHES` | 50 | Wall-time cap (50 × 200 = 10K jobs / run) |
| `VENV_DIR` | `<repo>/venv` | Override if your venv lives elsewhere |

`MAX_BATCHES=50` keeps a single cron run bounded — at 200 jobs/batch
that's 10,000 jobs per invocation, comfortably under a 1-hour wall
time. After the initial drain in Step 2, each cron run typically
finishes in seconds (only newly-synced jobs are pending).

## Step 4 — verify cron is firing

After the next scheduled run, check the log:

```bash
tail -50 /var/log/skill-backfill.log
```

You should see a starting timestamp, batch summaries, and the
end-of-run coverage table. If "Pending backfill" is still high after
multiple cron cycles, raise `MAX_BATCHES` or run a manual drain.

## When to update this runbook

- If the cron schedule changes — keep the times in sync with the
  PredictLeads sync window (must run AFTER, not before).
- If the upstream PL sync is moved into this codebase: option 3 in the
  original audit is to extract skills at insert time; once that's done
  the cron is no longer required and this runbook can be retired.

## Quick reference

| Command | Purpose |
|---|---|
| `python scripts/backfill_extracted_skills.py --report` | Coverage stats only |
| `python scripts/backfill_extracted_skills.py --batch-size 5 --dry-run` | Smoke test |
| `python scripts/backfill_extracted_skills.py` | One batch (50 jobs) |
| `python scripts/backfill_extracted_skills.py --all --batch-size 200` | Drain everything pending |
| `backend/scripts/cron_skill_backfill.sh` | Cron-safe wrapper |

## Related files

- `backend/scripts/backfill_extracted_skills.py` — the script
- `backend/scripts/cron_skill_backfill.sh` — cron wrapper
- `backend/services/enrichment/skill_extractor.py` — Gemini extraction logic
- `backend/services/search/ranker.py` — primary consumer (`_quality()`,
  `_compute_skill_match_score()`)
