-- SC-1: Add extracted_skills column to jobs table
-- Migration: 011_add_extracted_skills.sql
-- Date: 2026-03-31
-- 
-- Why: The jobs.tags column contains PredictLeads keyword categories 
-- (e.g. "Internship", "Nette Framework"), not actual skill requirements.
-- This migration adds a new column to store REAL skills extracted from 
-- job descriptions via Gemini structured output.
--
-- Usage: Run this migration in Supabase SQL editor or via migration tool

-- Add extracted_skills column to jobs table
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS extracted_skills TEXT[];

-- Index for array queries (same pattern as categories GIN index)
-- GIN (Generalized Inverted Index) is optimal for array containment queries
CREATE INDEX IF NOT EXISTS idx_jobs_extracted_skills
  ON jobs USING GIN (extracted_skills);

-- Add helpful column comment
COMMENT ON COLUMN jobs.extracted_skills IS
  'Skills extracted from job description via Gemini structured output. '
  'Unlike tags (PredictLeads keywords), these are real technical/domain skills. '
  'Updated by backfill_extracted_skills.py script (runs via cron after PL sync).';
