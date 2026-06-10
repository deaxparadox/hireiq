import logging
from datetime import datetime, timezone
from typing import Optional

from employer.models.employer import EmployerRole, EnrichedJD, RolePatchRequest

logger = logging.getLogger(f"{__name__}.RoleService")

# Forward-only status transitions (ISSUE-09 fix)
_VALID_TRANSITIONS: dict[str, set[str]] = {
    "draft":          {"pending_review", "active", "closed"},
    "pending_review": {"active", "draft", "closed"},
    "active":         {"paused", "filled", "closed"},
    "paused":         {"active", "closed"},
    "filled":         set(),
    "closed":         set(),
}


class RoleService:
    async def _client(self):
        from utils.db_auth import get_shared_supabase_service_role
        db, err = await get_shared_supabase_service_role()
        if err or db is None:
            raise RuntimeError(f"Supabase service client unavailable: {err}")
        return db

    def _row_to_role(self, row: dict) -> EmployerRole:
        enriched = row.get("enriched_jd")
        return EmployerRole(
            id=row["id"],
            org_id=row["org_id"],
            created_by=row["created_by"],
            title=row["title"],
            status=row["status"],
            raw_jd=row.get("raw_jd"),
            intake_branch=row.get("intake_branch"),
            enriched_jd=EnrichedJD(**enriched) if enriched else None,
        )

    async def create_role(self, org_id: str, user_id: str, title: str) -> EmployerRole:
        db = await self._client()
        result = await db.table("employer_roles").insert({
            "org_id": org_id,
            "created_by": user_id,
            "title": title,
            "status": "draft",
        }).execute()
        logger.info("employer_role_created role=%s org=%s", result.data[0]["id"], org_id)
        return self._row_to_role(result.data[0])

    async def get_roles_for_org(self, org_id: str) -> list[EmployerRole]:
        db = await self._client()
        result = await db.table("employer_roles") \
            .select("*") \
            .eq("org_id", org_id) \
            .order("created_at", desc=True) \
            .execute()
        return [self._row_to_role(r) for r in result.data]

    async def get_role(self, role_id: str) -> Optional[EmployerRole]:
        db = await self._client()
        result = await db.table("employer_roles") \
            .select("*") \
            .eq("id", role_id) \
            .limit(1) \
            .execute()
        if not result.data:
            return None
        return self._row_to_role(result.data[0])

    async def patch_role(self, role_id: str, patch: RolePatchRequest) -> EmployerRole:
        db = await self._client()
        updates: dict = {}

        if patch.title is not None:
            updates["title"] = patch.title
        if patch.raw_jd is not None:
            updates["raw_jd"] = patch.raw_jd
        if patch.status is not None:
            current = await self.get_role(role_id)
            if current is None:
                raise ValueError("Role not found")
            allowed = _VALID_TRANSITIONS.get(current.status, set())
            if patch.status not in allowed:
                raise ValueError(
                    f"Invalid status transition: {current.status} → {patch.status}. "
                    f"Allowed: {allowed or 'none'}"
                )
            updates["status"] = patch.status

        # Merge enriched_jd field overrides (manual edit — preserves confidence/status)
        if patch.enriched_jd_updates:
            current_for_jd = await self.get_role(role_id)
            if current_for_jd and current_for_jd.enriched_jd:
                existing = current_for_jd.enriched_jd.model_dump()
                existing.update({k: v for k, v in patch.enriched_jd_updates.items() if v is not None})
                updates["enriched_jd"] = existing
            else:
                updates["enriched_jd"] = patch.enriched_jd_updates

        if not updates:
            role = await self.get_role(role_id)
            if role is None:
                raise ValueError("Role not found")
            return role

        updates["updated_at"] = datetime.now(timezone.utc).isoformat()
        result = await db.table("employer_roles") \
            .update(updates) \
            .eq("id", role_id) \
            .execute()
        return self._row_to_role(result.data[0])

    async def update_enriched_jd(self, role_id: str, enriched_jd: EnrichedJD) -> EmployerRole:
        """Write enriched_jd, intake_branch, and status atomically (ISSUE-06 fix)."""
        db = await self._client()

        # Only promote draft → active. Never reactivate closed/filled/paused roles.
        current = await self.get_role(role_id)
        current_status = current.status if current else "draft"
        if current_status == "draft":
            new_status = "active" if enriched_jd.confidence >= 0.7 else "draft"
        else:
            new_status = current_status  # preserve closed/filled/paused/pending_review

        updates: dict = {
            "enriched_jd": enriched_jd.model_dump(),
            "intake_branch": enriched_jd.intake_branch,
            "status": new_status,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        # S2-08: stamp enriched_jd_complete_at on first activation (draft → active)
        if new_status == "active" and current_status == "draft":
            updates["enriched_jd_complete_at"] = updates["updated_at"]

        result = await db.table("employer_roles").update(updates).eq("id", role_id).execute()
        logger.info(
            "employer_role_enriched role=%s status=%s confidence=%.2f",
            role_id, new_status, enriched_jd.confidence,
        )
        return self._row_to_role(result.data[0])



def get_role_service() -> "RoleService":
    """Return a RoleService instance. Follows the same pattern as get_reverse_matching_service()."""
    return RoleService()
