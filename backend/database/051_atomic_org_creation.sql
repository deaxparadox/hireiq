-- Migration 051: Atomic org + team member creation via stored procedure
-- Fixes: org creation was two separate INSERTs with a compensating DELETE on failure.
-- If the DELETE also failed, an orphaned org with no owner persisted permanently.
-- A Postgres function wraps both INSERTs in one implicit transaction — if either
-- fails, both roll back automatically.

CREATE OR REPLACE FUNCTION create_employer_org_atomic(
    p_user_id      uuid,
    p_name         text,
    p_industry     text,
    p_company_size text
)
RETURNS SETOF employer_orgs
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
DECLARE
    v_org_id uuid;
BEGIN
    INSERT INTO employer_orgs (name, industry, company_size)
    VALUES (p_name, p_industry, p_company_size)
    RETURNING id INTO v_org_id;

    INSERT INTO employer_team_members (org_id, user_id, role, invited_by)
    VALUES (v_org_id, p_user_id, 'owner', NULL);

    RETURN QUERY SELECT * FROM employer_orgs WHERE id = v_org_id;
END;
$$;
