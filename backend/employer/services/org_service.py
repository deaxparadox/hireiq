import logging
from typing import Optional

from employer.models.employer import EmployerOrg

logger = logging.getLogger(f"{__name__}.OrgService")


class OrgService:
    async def _client(self):
        from utils.db_auth import get_shared_supabase_service_role
        db, err = await get_shared_supabase_service_role()
        if err or db is None:
            raise RuntimeError(f"Supabase service client unavailable: {err}")
        return db

    async def create_org(
        self,
        user_id: str,
        name: str,
        industry: str,
        company_size: str,
    ) -> EmployerOrg:
        db = await self._client()

        # Atomic: both INSERTs run in one Postgres transaction via RPC.
        # If either fails, both roll back — no orphaned org rows possible.
        result = await db.rpc("create_employer_org_atomic", {
            "p_user_id": user_id,
            "p_name": name,
            "p_industry": industry,
            "p_company_size": company_size,
        }).execute()

        if not result.data:
            raise RuntimeError("create_employer_org_atomic returned no data")

        org = result.data[0]
        logger.info("employer_org_created org_id=%s user=%s", org["id"], user_id[:8])
        return EmployerOrg(**org)

    async def find_org_by_domain(self, domain: str) -> Optional[EmployerOrg]:
        """Return the first org whose verified_domain matches, or None."""
        db = await self._client()
        result = await db.table("employer_orgs") \
            .select("*") \
            .eq("verified_domain", domain) \
            .limit(1) \
            .execute()
        if not result.data:
            return None
        return EmployerOrg(**result.data[0])

    async def get_org_for_user(self, user_id: str) -> Optional[EmployerOrg]:
        db = await self._client()

        result = await db.table("employer_team_members") \
            .select("org_id") \
            .eq("user_id", user_id) \
            .limit(1) \
            .execute()
        if not result.data:
            return None

        org_id = result.data[0]["org_id"]
        org_result = await db.table("employer_orgs") \
            .select("*") \
            .eq("id", org_id) \
            .limit(1) \
            .execute()
        if not org_result.data:
            return None
        return EmployerOrg(**org_result.data[0])

    async def update_org(
        self,
        org_id: str,
        user_id: str,
        updates: dict,
    ) -> EmployerOrg:
        db = await self._client()

        member_result = await db.table("employer_team_members") \
            .select("role") \
            .eq("org_id", org_id) \
            .eq("user_id", user_id) \
            .limit(1) \
            .execute()
        if not member_result.data or member_result.data[0]["role"] not in ("owner", "admin"):
            raise PermissionError("Only org owners and admins can update org details")

        allowed = {"name", "industry", "company_size", "website", "logo_url"}
        safe_updates = {k: v for k, v in updates.items() if k in allowed}
        if not safe_updates:
            raise ValueError("No valid fields to update")

        from datetime import datetime, timezone
        safe_updates["updated_at"] = datetime.now(timezone.utc).isoformat()

        result = await db.table("employer_orgs") \
            .update(safe_updates) \
            .eq("id", org_id) \
            .execute()
        return EmployerOrg(**result.data[0])



def get_org_service() -> "OrgService":
    """Return an OrgService instance. Follows the same pattern as get_reverse_matching_service()."""
    return OrgService()
