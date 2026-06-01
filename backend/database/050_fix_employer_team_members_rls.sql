-- Migration 050: Fix infinite recursion in employer_team_members RLS policy
-- Error: "infinite recursion detected in policy for relation employer_team_members" (42P17)
--
-- Root cause: the existing RLS policy on employer_team_members checks org membership
-- by querying employer_team_members itself:
--   USING (org_id IN (SELECT org_id FROM employer_team_members WHERE user_id = auth.uid()))
-- This creates infinite recursion — evaluating the policy requires the policy to run again.
--
-- Fix: replace with a non-recursive policy:
--   - user_id = auth.uid()         → members can see their own row
--   - org created_by = auth.uid()  → org owner can see all members of their org

ALTER TABLE employer_team_members ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS employer_team_members_org_isolation ON employer_team_members;
DROP POLICY IF EXISTS team_members_org_isolation ON employer_team_members;
DROP POLICY IF EXISTS employer_team_members_policy ON employer_team_members;

CREATE POLICY employer_team_members_access ON employer_team_members
  FOR ALL USING (
    user_id = auth.uid()
    OR org_id IN (
      SELECT id FROM employer_orgs WHERE created_by = auth.uid()
    )
  );
