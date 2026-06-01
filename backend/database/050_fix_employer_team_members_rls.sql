-- Migration 050: Fix infinite recursion in employer_team_members RLS policy
-- Error: "infinite recursion detected in policy for relation employer_team_members" (42P17)
--
-- Root cause: the existing RLS policy on employer_team_members checks org membership
-- by querying employer_team_members itself:
--   USING (org_id IN (SELECT org_id FROM employer_team_members WHERE user_id = auth.uid()))
-- This creates infinite recursion — evaluating the policy requires the policy to run again.
--
-- Fix: replace with a non-recursive policy.
-- employer_orgs has no created_by column; org ownership is tracked via
-- employer_team_members.role = 'owner' — but using that here is recursive.
-- Solution: scope to user_id = auth.uid() for RLS.
-- The backend service key bypasses RLS for admin-level queries (listing all members).

-- Drop ALL policies on employer_team_members (unknown name would survive IF EXISTS drops)
DO $$
DECLARE
  r RECORD;
BEGIN
  FOR r IN (SELECT policyname FROM pg_policies WHERE tablename = 'employer_team_members') LOOP
    EXECUTE 'DROP POLICY ' || quote_ident(r.policyname) || ' ON employer_team_members';
  END LOOP;
END
$$;

ALTER TABLE employer_team_members ENABLE ROW LEVEL SECURITY;

CREATE POLICY employer_team_members_access ON employer_team_members
  FOR ALL USING (user_id = auth.uid());
