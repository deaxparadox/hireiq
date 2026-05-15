# backend/utils/db_auth.py
"""
Database authentication helpers for user management and session association.
Profile sync uses 20 profile fields (post 012 profile schema migration).
"""

import logging
from contextvars import ContextVar
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta, timezone
from supabase import create_client, Client
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from config.settings import settings
from middleware.auth import get_request_access_token, is_request_context_active

# Story 9: optional ClientOptions for timeout (supabase-py)
try:
    from supabase.lib.client_options import ClientOptions
except ImportError:
    ClientOptions = None

logger = logging.getLogger(__name__)


def _legacy_debug_print(*args: Any, **kwargs: Any) -> None:
    """Legacy print calls are now routed to logger.debug.

    P1.3: Previously this function was a no-op and the module re-bound `print`
    to it, silencing ALL print output in this privacy-sensitive module. That
    made production debugging impossible. We now route to logger.debug instead
    so the calls are preserved at DEBUG level and visible when needed.

    Rather than rewriting every legacy call site to use logger directly, we
    keep the `print` shadow but route to logger.debug so output is preserved
    in structured logs (suppressed at INFO+ by default).
    """
    try:
        message = " ".join(str(a) for a in args)
        if message:
            logger.debug("db_auth legacy print: %s", message)
    except Exception:  # noqa: BLE001 — never raise from a logging shim
        pass


# P1.3: Legacy `print()` calls in this module route to logger.debug.
# They're preserved (visible at DEBUG level) rather than silently dropped.
print = _legacy_debug_print  # type: ignore[assignment]

# TD1-4: Share a single Supabase client (and underlying httpx AsyncClient) across backend operations.
_shared_supabase_client: Optional[Client] = None
_shared_supabase_init_error: Optional[str] = None
_shared_supabase_service_client: Optional[Client] = None
_shared_supabase_service_init_error: Optional[str] = None
_request_scoped_supabase_client: ContextVar[tuple[Optional[str], Optional[Client]]] = ContextVar(
    "request_scoped_supabase_client",
    default=(None, None),
)


def _build_supabase_client(api_key: str, bearer_token: Optional[str] = None) -> Client:
    """Create a Supabase client and optionally scope PostgREST to a user JWT."""
    opts = ClientOptions(postgrest_client_timeout=30) if ClientOptions else None
    client = (
        create_client(settings.supabase_url, api_key, options=opts)
        if opts
        else create_client(settings.supabase_url, api_key)
    )
    if bearer_token:
        client.postgrest.auth(bearer_token)
    return client


def get_shared_supabase() -> tuple[Optional[Client], Optional[str]]:
    """Get or create the shared anon-key Supabase client singleton."""
    global _shared_supabase_client, _shared_supabase_init_error
    if _shared_supabase_client is not None or _shared_supabase_init_error is not None:
        return _shared_supabase_client, _shared_supabase_init_error

    try:
        if settings.supabase_url and settings.supabase_key:
            _shared_supabase_client = _build_supabase_client(settings.supabase_key)
            return _shared_supabase_client, None

        _shared_supabase_init_error = "Supabase anon credentials not available"
        return None, _shared_supabase_init_error
    except (ValueError, TypeError, AttributeError, PostgrestAPIError, httpx.HTTPError) as e:
        # TD1-2: Avoid blind exception handling; init failures are usually config/transport issues.
        _shared_supabase_init_error = str(e)
        logger.error("Failed to initialize shared Supabase client: %s", e)
        return None, _shared_supabase_init_error


def get_shared_supabase_service_role() -> tuple[Optional[Client], Optional[str]]:
    """Get or create a shared Supabase client using the service role key (admin operations)."""
    global _shared_supabase_service_client, _shared_supabase_service_init_error
    if _shared_supabase_service_client is not None or _shared_supabase_service_init_error is not None:
        return _shared_supabase_service_client, _shared_supabase_service_init_error

    try:
        if settings.supabase_url and settings.supabase_service_key:
            _shared_supabase_service_client = _build_supabase_client(settings.supabase_service_key)
            return _shared_supabase_service_client, None

        _shared_supabase_service_init_error = "Supabase service role credentials not available"
        return None, _shared_supabase_service_init_error
    except (ValueError, TypeError, AttributeError, PostgrestAPIError, httpx.HTTPError) as e:
        # TD1-2: Avoid blind exception handling; init failures are usually config/transport issues.
        _shared_supabase_service_init_error = str(e)
        logger.error("Failed to initialize shared Supabase service-role client: %s", e)
        return None, _shared_supabase_service_init_error


def get_request_scoped_supabase(access_token: str) -> tuple[Optional[Client], Optional[str]]:
    """Create or reuse a per-request anon client authenticated as the current user."""
    cached_token, cached_client = _request_scoped_supabase_client.get()
    if cached_client is not None and cached_token == access_token:
        return cached_client, None

    try:
        if settings.supabase_url and settings.supabase_key:
            client = _build_supabase_client(settings.supabase_key, bearer_token=access_token)
            _request_scoped_supabase_client.set((access_token, client))
            return client, None

        return None, "Supabase anon credentials not available"
    except (ValueError, TypeError, AttributeError, PostgrestAPIError, httpx.HTTPError) as e:
        logger.error("Failed to initialize request-scoped Supabase client: %s", e)
        return None, str(e)


# Priority rating mappings for career priorities (1-5 scale)
# Frontend sends numbers, we convert to text before saving to database
PRIORITY_LABELS = {
    1: "Not important",
    2: "Slightly important",
    3: "Moderately important",
    4: "Important",
    5: "Very important"
}

def convert_priority_to_text(value: Any) -> Optional[str]:
    """
    Convert priority rating from number to text label for database storage.
    Frontend sends numbers (1-5), database stores text.
    """
    if value is None:
        return None
    if isinstance(value, int):
        return PRIORITY_LABELS.get(value)
    if isinstance(value, str):
        # Already text, return as-is
        return value
    return None

class DatabaseAuthManager:
    """Manages authentication-related database operations (ENHANCED for expanded schema)"""
    
    def __init__(self):
        self._supabase_override: Optional[Client] = None
        self._anon_supabase: Optional[Client] = None
        self._service_supabase: Optional[Client] = None
        self._initialize_client()

    @property
    def supabase(self) -> Optional[Client]:
        """Return the least-privileged client suitable for the current execution context."""
        if self._supabase_override is not None:
            return self._supabase_override

        access_token = get_request_access_token()
        if access_token:
            request_client, err = get_request_scoped_supabase(access_token)
            if request_client:
                return request_client
            logger.warning("Falling back from request-scoped Supabase client: %s", err)

        if is_request_context_active():
            return self._anon_supabase

        return self._service_supabase or self._anon_supabase

    @supabase.setter
    def supabase(self, value: Optional[Client]) -> None:
        """Allow tests to override the resolved Supabase client."""
        self._supabase_override = value
    
    def _initialize_client(self):
        """Initialize Supabase client (PRESERVED)"""
        try:
            print(f"🔍 DEBUG DB: Initializing Supabase client...")
            print(f"🔍 DEBUG DB: Supabase URL: {settings.supabase_url[:30]}..." if settings.supabase_url else "None")
            print(f"🔍 DEBUG DB: Supabase anon key: {'✓ Set' if settings.supabase_key else '✗ Missing'}")

            # Use anon-key clients for request-scoped RLS, and a service-role fallback for
            # trusted background/backend jobs that run outside an authenticated request context.
            anon_client, anon_err = get_shared_supabase()
            service_client, service_err = get_shared_supabase_service_role()
            self._anon_supabase = anon_client
            self._service_supabase = service_client

            if self._anon_supabase or self._service_supabase:
                print("✅ DB: Supabase clients initialized for request-aware auth operations")
                logger.info("Supabase clients initialized for request-aware auth operations")
            else:
                print("❌ DB: Supabase credentials not available - auth operations will be skipped")
                logger.warning(
                    "Supabase clients unavailable - auth operations will be skipped: anon=%s service=%s",
                    anon_err,
                    service_err,
                )
        except (ValueError, TypeError, AttributeError, PostgrestAPIError, httpx.HTTPError) as e:
            # TD1-2: Avoid blind exception handling; init failures are usually config/transport issues.
            print(f"❌ DB: Failed to initialize Supabase client: {e}")
            logger.error(f"Failed to initialize Supabase client: {e}")
    
    async def migrate_anonymous_session(self, thread_id: str, user_id: str) -> bool:
        """Migrate an anonymous session to an authenticated user (PRESERVED)"""
        print(f"🔄 DB: migrate_anonymous_session called: {thread_id} -> {user_id}")
        
        if not self.supabase:
            print(f"❌ DB: Skipping session migration - no Supabase client")
            logger.warning(f"Skipping session migration - no Supabase client")
            return False
        
        try:
            print(f"🔄 DB: Migrating session {thread_id} to user {user_id}")
            logger.info(f"Migrating session {thread_id} to user {user_id}")
            
            # Call the database function we created in the migration
            result = self.supabase.rpc('migrate_anonymous_session', {
                'p_thread_id': thread_id,
                'p_user_id': user_id
            }).execute()
            
            print(f"🔍 DB: Migration result: {result.data}")
            
            if result.data:
                print(f"✅ DB: Successfully migrated session {thread_id}")
                logger.info(f"Successfully migrated session {thread_id}")
                return True
            else:
                print(f"⚠️ DB: Session {thread_id} not found or already associated")
                logger.warning(f"Session {thread_id} not found or already associated")
                return False
                
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            print(f"❌ DB: Failed to migrate session {thread_id}: {e}")
            logger.error(f"Failed to migrate session {thread_id}: {e}")
            return False
    
    async def create_user_session(self, thread_id: str, user_id: str) -> bool:
        """Create a new authenticated user session (PRESERVED)"""
        print(f"📝 DB: create_user_session called: {thread_id} for user {user_id}")
        
        if not self.supabase:
            print(f"❌ DB: Skipping session creation - no Supabase client")
            logger.warning(f"Skipping session creation - no Supabase client")
            return False
        
        try:
            print(f"📝 DB: Creating session {thread_id} for user {user_id}")
            logger.info(f"Creating session {thread_id} for user {user_id}")
            
            session_data = {
                'thread_id': thread_id,
                'user_id': user_id,
                'is_anonymous': False,
                'migrated_from_anonymous': False,
                'started_at': datetime.now(timezone.utc).isoformat(),
                'last_activity': datetime.now(timezone.utc).isoformat()
            }
            
            print(f"🔍 DB: Session data: {session_data}")
            
            result = self.supabase.table('conversation_sessions').insert(session_data).execute()
            
            print(f"🔍 DB: Insert result: {result.data}")
            
            if result.data:
                print(f"✅ DB: Successfully created session {thread_id}")
                logger.info(f"Successfully created session {thread_id}")
                return True
            else:
                print(f"❌ DB: Failed to create session {thread_id} - no data returned")
                logger.error(f"Failed to create session {thread_id}")
                return False
                
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            print(f"❌ DB: Failed to create session {thread_id}: {e}")
            logger.error(f"Failed to create session {thread_id}: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _correct_name_if_needed(self, profile: Dict[str, Any], user_id: str) -> Dict[str, Any]:
        """Self-heal spaCy false-positive names stored before SPEC-031.

        If raw_cv_text produces a different name than stored resume_full_name,
        return the corrected profile and write the correction back to DB.
        Only fires when there is a genuine mismatch — correct names are untouched.
        """
        stored_name = (profile.get("resume_full_name") or "").strip()
        raw_cv_text = (profile.get("raw_cv_text") or "").strip()

        if not stored_name or not raw_cv_text:
            return profile

        try:
            from utils.cv_pii import extract_name_from_header
            heuristic_name = extract_name_from_header(raw_cv_text)
        except Exception:
            return profile

        if not heuristic_name:
            return profile

        if stored_name.lower() == heuristic_name.lower():
            return profile

        logger.info(
            "get_user_profile: correcting resume_full_name %r → %r for user=%s",
            stored_name, heuristic_name, (user_id or "")[:8],
        )
        profile = dict(profile)
        profile["resume_full_name"] = heuristic_name

        # Best-effort write-back so the correction persists; never blocks the return.
        try:
            self.supabase.table("user_profiles").update(
                {"resume_full_name": heuristic_name}
            ).eq("user_id", user_id).execute()
        except Exception:
            pass

        return profile

    async def get_user_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user profile from database"""
        print(f"🔍 DB: get_user_profile called for user {user_id}")

        if not self.supabase:
            print(f"❌ DB: No Supabase client for profile fetch")
            return None

        try:
            result = self.supabase.table('user_profiles').select('*').eq('user_id', user_id).execute()

            if result.data and len(result.data) > 0:
                print(f"✅ DB: Found profile for user {user_id}")
                profile = result.data[0]
                return self._correct_name_if_needed(profile, user_id)
            # No row yet is normal for new users (e.g. before voice onboarding) — not an error
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f"DB: No profile yet for user {user_id} (normal for first-time users)")
            return None

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            print(f"❌ DB: Failed to get user profile {user_id}: {e}")
            logger.error("Failed to get user profile: %s", e)
            return None
    
    async def get_user_assessments(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Fetch latest assessment scores for a user from user_assessments table.
        Returns None if no assessment row exists."""
        if not self.supabase:
            return None

        try:
            result = (
                self.supabase.table('user_assessments')
                .select('*')
                .eq('user_id', user_id)
                .order('created_at', desc=True)
                .limit(1)
                .execute()
            )

            if result.data and len(result.data) > 0:
                logger.info(f"Found assessment for user {user_id}")
                return result.data[0]
            return None

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            logger.error(f"Failed to get user assessments for {user_id}: {e}")
            return None

    async def upsert_user_profile(self, user_id: str, email: str, profile_data: Dict[str, Any]) -> bool:
        """
        FIXED: Removed email field from database insert, fixed field mappings
        Create or update user profile with ALL 27+ fields support
        """
        # SEC: log user_id slice (UUID, not PII) at INFO; per-call detail at
        # DEBUG only. Previous print() statements bypassed log config and
        # leaked the email + profile values to stdout (captured by Docker /
        # systemd / log aggregators).
        logger.info("DB: upsert_user_profile called for user=%s", (user_id or "")[:8])
        logger.debug("DB: profile data keys: %s", list(profile_data.keys()))

        if not self.supabase:
            logger.warning("Skipping profile sync - no Supabase client")
            return False
        
        try:
            print(f"🔄 DB: Syncing expanded profile for user {email}")
            logger.info("Syncing expanded profile for authenticated user")
            
            # Map profile_data to DB columns (post 012 profile schema: 20 profile fields + user_id)
            db_profile_data = {
                'user_id': user_id,

                # Essential
                'target_role': profile_data.get('target_role'),
                'target_industry': profile_data.get('target_industry'),
                'target_company_type': profile_data.get('target_company_type'),
                'target_location': profile_data.get('target_location'),
                'min_salary_fulltime': profile_data.get('min_salary_fulltime'),
                'target_salary': profile_data.get('target_salary'),
                'availability_to_start': profile_data.get('availability_to_start'),
                'remote_preference': profile_data.get('remote_preference'),
                'visa_sponsorship_required': profile_data.get('visa_sponsorship_required'),
                'working_language_pref': profile_data.get('working_language_pref'),
                'career_priority': profile_data.get('career_priority'),
                'deal_breakers': profile_data.get('deal_breakers'),
                'quantified_achievements': profile_data.get('quantified_achievements'),
                'professional_summary': profile_data.get('professional_summary'),

                # CA.4: Years of experience (extracted by LLM / voice agent,
                # persisted via 20260414_add_years_experience_column.sql).
                'years_experience': profile_data.get('years_experience'),

                # Resume
                'current_role': profile_data.get('current_role'),
                'resume_full_name': profile_data.get('resume_full_name'),
                'resume_email': profile_data.get('resume_email'),
                'resume_phone': profile_data.get('resume_phone'),
                'resume_linkedin': profile_data.get('resume_linkedin'),
                'resume_file_name': profile_data.get('resume_file_name'),
                'resume_education': profile_data.get('resume_education'),
                'resume_work_experience': profile_data.get('resume_work_experience'),
                'resume_skills': profile_data.get('resume_skills', []),
                'raw_cv_text': profile_data.get('raw_cv_text'),
                'raw_cv_filename': profile_data.get('raw_cv_filename'),

                # Story 7: PrivateFactSheet (never shared with employers)
                'other_applications': profile_data.get('other_applications'),
                'negotiation_notes': profile_data.get('negotiation_notes'),
                'urgency_level': profile_data.get('urgency_level'),
                'personal_context': profile_data.get('personal_context'),
                'rejection_history': profile_data.get('rejection_history'),
            }
            
            # NO MORE ENUM MAPPINGS - Users can type whatever they want!
            
            # Clean the data - remove None values but keep empty strings and empty arrays
            cleaned_profile_data = {}
            for key, value in db_profile_data.items():
                if value is not None:
                    # PostgreSQL array (resume_skills) and JSONB list (deal_breakers, quantified_achievements)
                    if key == 'resume_skills':
                        if isinstance(value, list):
                            clean_items = [str(item).strip() for item in value if item and str(item).strip() not in ('', 'None', 'null', 'undefined')]
                            cleaned_profile_data[key] = clean_items if clean_items else None
                        elif isinstance(value, str) and value.strip():
                            cleaned_profile_data[key] = [s.strip() for s in value.split(',') if s.strip()]
                        else:
                            cleaned_profile_data[key] = None
                    elif key == 'deal_breakers':
                        # Store as JSONB array of strings
                        if isinstance(value, list):
                            clean_items = [str(item).strip() for item in value if item and str(item).strip()]
                            cleaned_profile_data[key] = clean_items if clean_items else None
                        else:
                            cleaned_profile_data[key] = None
                    elif key == 'quantified_achievements':
                        # Store as JSONB array of structured dicts (new format) or strings (legacy)
                        if isinstance(value, list):
                            clean_items = [item for item in value if item]
                            cleaned_profile_data[key] = clean_items if clean_items else None
                        else:
                            cleaned_profile_data[key] = None
                    elif key in ('other_applications', 'rejection_history'):
                        # Story 7: PrivateFactSheet JSONB (list of dicts or list of strings)
                        if isinstance(value, list):
                            cleaned_profile_data[key] = value if value else None
                        else:
                            cleaned_profile_data[key] = None
                    elif key in ('min_salary_fulltime', 'target_salary') and value is not None:
                        try:
                            v = int(value) if not isinstance(value, int) else value
                            if v >= 0:
                                cleaned_profile_data[key] = v
                        except (TypeError, ValueError):
                            pass
                    elif key == 'years_experience' and value is not None:
                        # CA.4: Coerce to int within 0-50 bounds to match the
                        # DB CHECK constraint. LLM may extract "5" or "5 years"
                        # as a string; strip non-digits then convert.
                        try:
                            if isinstance(value, str):
                                digits = ''.join(c for c in value if c.isdigit())
                                v = int(digits) if digits else None
                            else:
                                v = int(value)
                            if v is not None and 0 <= v <= 50:
                                cleaned_profile_data[key] = v
                        except (TypeError, ValueError):
                            pass
                    elif isinstance(value, str):
                        cleaned_profile_data[key] = value.strip() if value.strip() else None
                    else:
                        cleaned_profile_data[key] = value
            
            print(f"🔍 DB: Cleaned profile data ({len(cleaned_profile_data)} fields): {list(cleaned_profile_data.keys())}")
            
            # FIXED: Use direct upsert instead of RPC function
            # First, check if profile exists. Pull target_role/_industry +
            # the existing LMR cache so we can invalidate on relevant
            # changes (audit fix #7: cached_lmr_industries was never
            # invalidated when the user changed their target on the
            # profile page, so search kept boosting industries derived
            # from the OLD role until the next voice session).
            existing = self.supabase.table('user_profiles').select(
                'user_id, target_role, target_industry, cached_lmr_industries, updated_at'
            ).eq('user_id', user_id).execute()

            if existing.data and len(existing.data) > 0:
                # LMR invalidation: if the new payload changes target_role
                # or target_industry AND the existing row has a cached LMR
                # list, null the cache so the next ranker call doesn't
                # apply the stale boost. Cache repopulates on the next
                # voice session via post_voice_tasks._generate_lmr.
                _existing_row = existing.data[0]
                _old_role = _existing_row.get("target_role")
                _old_industry = _existing_row.get("target_industry")
                _has_cached_lmr = bool(_existing_row.get("cached_lmr_industries"))
                _existing_updated_at = _existing_row.get("updated_at")
                _new_role = cleaned_profile_data.get("target_role", _old_role)
                _new_industry = cleaned_profile_data.get("target_industry", _old_industry)
                _role_changed = "target_role" in cleaned_profile_data and _new_role != _old_role
                _industry_changed = (
                    "target_industry" in cleaned_profile_data and _new_industry != _old_industry
                )
                if (_role_changed or _industry_changed) and _has_cached_lmr:
                    cleaned_profile_data["cached_lmr_industries"] = None
                    logger.info(
                        "Invalidating cached_lmr_industries for user=%s (role_changed=%s, industry_changed=%s)",
                        user_id[:8] if user_id else "?",
                        _role_changed, _industry_changed,
                    )

                # Update existing profile.
                # Soft optimistic lock: only apply if row hasn't been updated
                # since we read it. If 0 rows returned, a concurrent write
                # landed first — log and let the more recent write win.
                print(f"🔄 DB: Updating existing profile for {email}")
                update_query = self.supabase.table('user_profiles').update(
                    cleaned_profile_data
                ).eq('user_id', user_id)
                if _existing_updated_at:
                    update_query = update_query.eq('updated_at', _existing_updated_at)
                result = update_query.execute()
                if _existing_updated_at and not result.data:
                    logger.warning(
                        "profile update skipped — concurrent modification detected for user=%s",
                        (user_id or "")[:8],
                    )
            else:
                # Insert new profile
                print(f"🔄 DB: Creating new profile for {email}")
                result = self.supabase.table('user_profiles').insert(
                    cleaned_profile_data
                ).execute()
            
            print(f"🔍 DB: Upsert result: {result.data}")
            
            if result.data and len(result.data) > 0:
                print(f"✅ DB: Successfully synced expanded profile for {email}")
                print(f"   - Fields updated: {len(cleaned_profile_data)}")
                logger.info(
                    "Successfully synced expanded profile with %s fields",
                    len(cleaned_profile_data),
                )
                return True
            else:
                print(f"❌ DB: Failed to sync profile for {email} - no data returned")
                logger.error("Failed to sync profile")
                return False
                
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            print(f"❌ DB: Failed to sync expanded profile for {email}: {e}")
            logger.error("Failed to sync expanded profile: %s", e)
            import traceback
            traceback.print_exc()
            return False
    
    async def get_user_conversations(self, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get user's recent conversations (PRESERVED)"""
        print(f"🔍 DB: get_user_conversations called for user {user_id}")
        
        if not self.supabase:
            print(f"❌ DB: No Supabase client for conversations fetch")
            return []
        
        try:
            result = self.supabase.table('conversation_sessions')\
                .select('thread_id, started_at, last_activity, total_turns')\
                .eq('user_id', user_id)\
                .order('last_activity', desc=True)\
                .limit(limit)\
                .execute()
            
            print(f"🔍 DB: Conversations result: {result.data}")
            return result.data if result.data else []
            
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            print(f"❌ DB: Failed to get conversations for user {user_id}: {e}")
            logger.error(f"Failed to get conversations for user {user_id}: {e}")
            return []
    
    async def associate_interaction_with_user(self, thread_id: str, user_id: str) -> bool:
        """Associate existing interaction logs with a user (PRESERVED)"""
        print(f"🔗 DB: associate_interaction_with_user called: {thread_id} -> {user_id}")
        
        if not self.supabase:
            print(f"❌ DB: No Supabase client for interaction association")
            return False
        
        try:
            # Update interaction logs that don't have a user_id
            result = self.supabase.table('interaction_logs')\
                .update({'user_id': user_id})\
                .eq('thread_id', thread_id)\
                .is_('user_id', 'null')\
                .execute()
            
            print(f"🔍 DB: Association result: {result.data}")
            
            if result.data:
                print(f"✅ DB: Associated {len(result.data)} interactions with user {user_id}")
                logger.info(f"Associated {len(result.data)} interactions with user {user_id}")
                return True
            else:
                print(f"⚠️ DB: No unassociated interactions found for thread {thread_id}")
                logger.info(f"No unassociated interactions found for thread {thread_id}")
                return True  # Not an error
                
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            print(f"❌ DB: Failed to associate interactions: {e}")
            logger.error(f"Failed to associate interactions: {e}")
            return False
    
    async def create_interaction_log(self, interaction_data: Dict[str, Any]) -> bool:
        """Create an interaction log entry (PRESERVED)"""
        print(f"📝 DB: create_interaction_log called")
        print(f"🔍 DB: Interaction data: {interaction_data}")
        
        if not self.supabase:
            print(f"❌ DB: No Supabase client for interaction log")
            return False
        
        try:
            result = self.supabase.table('interaction_logs').insert(interaction_data).execute()
            
            print(f"🔍 DB: Interaction log result: {result.data}")
            
            if result.data:
                print(f"✅ DB: Created interaction log")
                return True
            else:
                print(f"❌ DB: Failed to create interaction log")
                return False
            
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            print(f"❌ DB: Failed to create interaction log: {e}")
            logger.error(f"Failed to create interaction log: {e}")
            return False
    
    async def update_conversation_session(
        self,
        thread_id: str,
        user_id: str,
        updates: Dict[str, Any]
    ) -> bool:
        """Update conversation session with rich context data.

        Audit fix #43: scopes the UPDATE to (thread_id, user_id) so a user
        with another user's thread_id can't overwrite their session. The
        thread_id is a server-generated UUID so brute-force is infeasible,
        but a leaked URL or log line shouldn't be a write primitive on
        someone else's data. user_id is a required positional argument —
        callers must supply it from get_current_user(request).id.
        """
        print(f"🔄 DB: update_conversation_session called for {thread_id}")

        if not self.supabase:
            print(f"❌ DB: No Supabase client for session update")
            return False

        try:
            # Prepare update data with proper field handling
            update_data = {}

            # Handle JSONB fields
            if 'user_profile' in updates and updates['user_profile']:
                update_data['user_profile'] = updates['user_profile']

            if 'conversation_context' in updates and updates['conversation_context']:
                update_data['conversation_context'] = updates['conversation_context']

            # Handle string fields
            for field in ['first_message', 'last_message_preview', 'conversation_summary', 'conversation_title']:
                if field in updates and updates[field]:
                    update_data[field] = updates[field]

            # Handle numeric fields
            for field in ['total_turns', 'successful_turns', 'searches_performed', 'companies_explored', 'message_count']:
                if field in updates and updates[field] is not None:
                    update_data[field] = updates[field]

            # Handle boolean fields
            for field in ['has_companies', 'is_pinned']:
                if field in updates and updates[field] is not None:
                    update_data[field] = updates[field]

            # Always update last_activity
            update_data['last_activity'] = datetime.now(timezone.utc).isoformat()

            print(f"🔍 DB: Updating session {thread_id} with {len(update_data)} fields")
            print(f"🔍 DB: Update fields: {list(update_data.keys())}")

            result = self.supabase.table('conversation_sessions')\
                .update(update_data)\
                .eq('thread_id', thread_id)\
                .eq('user_id', user_id)\
                .execute()

            if result.data:
                print(f"✅ DB: Successfully updated session {thread_id}")
                return True
            else:
                # Empty result here means either the session doesn't exist
                # or the user_id didn't match — the latter is the
                # ownership-check denial path. Don't disclose which.
                print(f"❌ DB: Update matched 0 rows for session {thread_id} (not found or not owned)")
                return False

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            print(f"❌ DB: Failed to update session {thread_id}: {e}")
            logger.error(f"Failed to update session {thread_id}: {e}")
            return False

    async def end_conversation_session(self, thread_id: str, user_id: str, summary: str = None) -> bool:
        """Mark conversation session as ended with optional summary.

        Audit fix #43: same ownership scoping as update_conversation_session.
        Both the started_at lookup and the UPDATE filter on (thread_id, user_id).
        """
        print(f"🏁 DB: end_conversation_session called for {thread_id}")

        if not self.supabase:
            print(f"❌ DB: No Supabase client for session end")
            return False

        try:
            # Get session start time to calculate duration — scoped to owner
            # so a non-owner can't even read the started_at timestamp.
            session_result = self.supabase.table('conversation_sessions')\
                .select('started_at')\
                .eq('thread_id', thread_id)\
                .eq('user_id', user_id)\
                .execute()

            update_data = {
                'ended_at': datetime.now(timezone.utc).isoformat(),
                'last_activity': datetime.now(timezone.utc).isoformat()
            }

            if summary:
                update_data['conversation_summary'] = summary

            # Calculate session duration if we have start time
            if session_result.data and len(session_result.data) > 0:
                started_at = session_result.data[0].get('started_at')
                if started_at:
                    start_time = datetime.fromisoformat(started_at.replace('Z', '+00:00'))
                    duration = (datetime.now(timezone.utc) - start_time.replace(tzinfo=None)).total_seconds()
                    update_data['session_duration_seconds'] = int(duration)

            result = self.supabase.table('conversation_sessions')\
                .update(update_data)\
                .eq('thread_id', thread_id)\
                .eq('user_id', user_id)\
                .execute()

            if result.data:
                print(f"✅ DB: Successfully ended session {thread_id}")
                return True
            else:
                print(f"❌ DB: End matched 0 rows for session {thread_id} (not found or not owned)")
                return False

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            print(f"❌ DB: Failed to end session {thread_id}: {e}")
            logger.error(f"Failed to end session {thread_id}: {e}")
            return False

    # ============================================
    # CROSS-SESSION FUNCTIONS (PRESERVED)
    # ============================================
    
    async def get_user_interaction_history(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get user's recent interaction history across all sessions (PRESERVED)"""
        print(f"🔍 DB: get_user_interaction_history called for user {user_id}")
        
        if not self.supabase:
            print(f"❌ DB: No Supabase client for interaction history")
            return []
        
        try:
            result = self.supabase.table('interaction_logs')\
                .select('*')\
                .eq('user_id', user_id)\
                .order('timestamp', desc=True)\
                .limit(limit)\
                .execute()
            
            print(f"🔍 DB: Retrieved {len(result.data)} interactions")
            return result.data if result.data else []
            
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            print(f"❌ DB: Failed to get interaction history: {e}")
            return []

    async def get_user_search_patterns(self, user_id: str, days: int = 30) -> Dict[str, Any]:
        """Analyze user's search patterns over time (PRESERVED)"""
        print(f"🔍 DB: get_user_search_patterns called for user {user_id}")
        
        if not self.supabase:
            return {"error": "No database connection"}
        
        try:
            cutoff_date = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
            
            # Get search-related interactions
            result = self.supabase.table('interaction_logs')\
                .select('intent, user_message, companies_returned, timestamp, confidence_score')\
                .eq('user_id', user_id)\
                .in_('intent', ['search_companies', 'refine_search', 'get_more_results'])\
                .gte('timestamp', cutoff_date)\
                .execute()
            
            interactions = result.data if result.data else []
            
            # Analyze patterns
            patterns = {
                "total_searches": len(interactions),
                "avg_companies_per_search": sum(i.get('companies_returned', 0) for i in interactions) / max(len(interactions), 1),
                "search_frequency": len(interactions) / max(days, 1),
                "avg_confidence": sum(i.get('confidence_score', 0) for i in interactions) / max(len(interactions), 1),
                "recent_searches": interactions[:10]
            }
            
            print(f"🔍 DB: Analyzed {len(interactions)} search interactions")
            return patterns
            
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            print(f"❌ DB: Failed to analyze search patterns: {e}")
            return {"error": str(e)}
    
    async def get_user_industry_patterns(self, user_id: str, days: int = 30) -> Dict[str, Any]:
        """Analyze user's industry interest patterns (PRESERVED)"""
        print(f"🔍 DB: get_user_industry_patterns called for user {user_id}")
        
        if not self.supabase:
            return {"error": "No database connection"}
        
        try:
            cutoff_date = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
            
            # Get interactions with messages
            result = self.supabase.table('interaction_logs')\
                .select('user_message, intent, timestamp')\
                .eq('user_id', user_id)\
                .gte('timestamp', cutoff_date)\
                .execute()
            
            interactions = result.data if result.data else []
            
            # Enhanced industry keyword analysis
            industry_mentions = {}
            industry_keywords = {
                'technology': ['tech', 'software', 'engineering', 'it', 'saas', 'platform', 'digital', 'startup', 'programming'],
                'finance': ['fintech', 'banking', 'finance', 'financial', 'payment', 'trading', 'investment', 'crypto', 'blockchain'],
                'healthcare': ['health', 'medical', 'biotech', 'pharma', 'clinical', 'therapeutics', 'hospital', 'patient'],
                'ai_ml': ['ai', 'artificial intelligence', 'machine learning', 'ml', 'deep learning', 'neural', 'data science'],
                'design': ['design', 'ux', 'ui', 'creative', 'graphic', 'visual', 'product design', 'user experience'],
                'marketing': ['marketing', 'digital marketing', 'advertising', 'growth', 'brand', 'content', 'social media'],
                'sales': ['sales', 'business development', 'account management', 'revenue', 'customer success'],
                'ecommerce': ['ecommerce', 'e-commerce', 'retail', 'marketplace', 'online shopping', 'shopify', 'amazon'],
                'gaming': ['gaming', 'game', 'esports', 'entertainment', 'mobile games', 'unity', 'unreal'],
                'renewable_energy': ['renewable', 'solar', 'wind', 'clean energy', 'sustainability', 'green tech', 'climate'],
                'biotech': ['biotech', 'biotechnology', 'life sciences', 'genomics', 'drug discovery', 'crispr'],
                'cybersecurity': ['cybersecurity', 'security', 'infosec', 'threat', 'privacy', 'penetration testing'],
                'blockchain': ['blockchain', 'crypto', 'cryptocurrency', 'web3', 'defi', 'nft', 'ethereum'],
                'education': ['education', 'edtech', 'learning', 'training', 'academic', 'university', 'school'],
                'transportation': ['transportation', 'logistics', 'mobility', 'automotive', 'shipping', 'uber', 'tesla'],
                'real_estate': ['real estate', 'property', 'construction', 'housing', 'commercial', 'proptech'],
                'food_beverage': ['food', 'beverage', 'restaurant', 'culinary', 'hospitality', 'delivery', 'agriculture'],
                'media': ['media', 'publishing', 'content', 'journalism', 'broadcast', 'streaming', 'netflix'],
                'aerospace': ['aerospace', 'aviation', 'space', 'defense', 'satellite', 'spacex', 'boeing'],
                'manufacturing': ['manufacturing', 'industrial', 'production', 'automation', 'factory', 'robotics'],
                'consulting': ['consulting', 'consultant', 'advisory', 'strategy', 'management consulting'],
                'music': ['music', 'audio', 'sound', 'recording', 'streaming', 'spotify', 'musician', 'band'],
                'fashion': ['fashion', 'clothing', 'apparel', 'luxury', 'textile', 'retail fashion'],
                'travel': ['travel', 'tourism', 'hospitality', 'airline', 'hotel', 'booking', 'airbnb'],
                'sports': ['sports', 'fitness', 'athletic', 'gym', 'wellness', 'health club', 'training'],
                'non_profit': ['non-profit', 'nonprofit', 'charity', 'foundation', 'social impact', 'ngo'],
                'government': ['government', 'public sector', 'municipal', 'federal', 'state', 'civil service'],
                'legal': ['legal', 'law', 'attorney', 'lawyer', 'paralegal', 'court', 'litigation'],
                'insurance': ['insurance', 'actuarial', 'risk management', 'claims', 'underwriting'],
                'telecommunications': ['telecom', 'telecommunications', 'wireless', 'network', 'internet provider']
            }
            
            for interaction in interactions:
                message = interaction.get('user_message', '')
                if message and isinstance(message, str):  # Fix: Handle null/None messages
                    message = message.lower()
                    for industry, keywords in industry_keywords.items():
                        if any(keyword in message for keyword in keywords):
                            industry_mentions[industry] = industry_mentions.get(industry, 0) + 1
            
            # Sort by frequency
            sorted_industries = sorted(industry_mentions.items(), key=lambda x: x[1], reverse=True)
            
            return {
                "industry_mentions": dict(sorted_industries),
                "primary_interest": sorted_industries[0][0] if sorted_industries else None,
                "interest_diversity": len(industry_mentions),
                "total_interactions": len(interactions)
            }
            
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            print(f"❌ DB: Failed to analyze industry patterns: {e}")
            return {"error": str(e)}
    
    async def get_user_engagement_metrics(self, user_id: str) -> Dict[str, Any]:
        """Get user engagement patterns and preferences (PRESERVED)"""
        print(f"🔍 DB: get_user_engagement_metrics called for user {user_id}")
        
        if not self.supabase:
            return {"error": "No database connection"}
        
        try:
            # Get conversation sessions
            sessions_result = self.supabase.table('conversation_sessions')\
                .select('*')\
                .eq('user_id', user_id)\
                .execute()
            
            sessions = sessions_result.data if sessions_result.data else []
            
            # Get interaction logs
            interactions_result = self.supabase.table('interaction_logs')\
                .select('*')\
                .eq('user_id', user_id)\
                .execute()
            
            interactions = interactions_result.data if interactions_result.data else []
            
            # Calculate metrics
            metrics = {
                "total_sessions": len(sessions),
                "total_interactions": len(interactions),
                "avg_session_length": sum(s.get('total_turns', 0) for s in sessions) / max(len(sessions), 1),
                "successful_searches": sum(1 for i in interactions if i.get('search_performed') and i.get('companies_returned', 0) > 0),
                "total_searches": sum(1 for i in interactions if i.get('search_performed')),
                "avg_response_time": sum(i.get('response_time_ms', 0) for i in interactions) / max(len(interactions), 1),
                "last_activity": max((s.get('last_activity') for s in sessions), default=None)
            }
            
            # Calculate success rates
            metrics["search_success_rate"] = metrics["successful_searches"] / max(metrics["total_searches"], 1)
            
            print(f"🔍 DB: Calculated engagement metrics for user {user_id}")
            return metrics
            
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            print(f"❌ DB: Failed to get engagement metrics: {e}")
            return {"error": str(e)}
    
    async def get_migration_status(self) -> Dict[str, Any]:
        """Get migration status from the database view (PRESERVED)"""
        print(f"🔍 DB: get_migration_status called")
        
        if not self.supabase:
            print(f"❌ DB: No database connection for migration status")
            return {"error": "No database connection"}
        
        try:
            result = self.supabase.table('migration_status').select('*').execute()
            
            print(f"🔍 DB: Migration status result: {result.data}")
            
            status = {}
            for row in result.data:
                status[row['table_name']] = {
                    'total_records': row['total_records'],
                    'records_with_user_id': row['records_with_user_id'],
                    'anonymous_records': row['anonymous_records']
                }
            
            print(f"✅ DB: Migration status: {status}")
            return status
            
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
            # TD1-2: Restrict exception handling to expected Supabase/network failures.
            print(f"❌ DB: Failed to get migration status: {e}")
            logger.error(f"Failed to get migration status: {e}")
            return {"error": str(e)}
    
    def is_available(self) -> bool:
        """Check if database operations are available (PRESERVED)"""
        available = self.supabase is not None
        print(f"🔍 DB: is_available() = {available}")
        return available

# Global instance (PRESERVED)
db_auth_manager = DatabaseAuthManager()

# ============================================
# CONVENIENCE FUNCTIONS (PRESERVED)
# ============================================

async def migrate_session_to_user(thread_id: str, user_id: str) -> bool:
    """Migrate anonymous session to authenticated user (PRESERVED)"""
    print(f"🔄 MAIN->DB: migrate_session_to_user({thread_id}, {user_id})")
    return await db_auth_manager.migrate_anonymous_session(thread_id, user_id)

async def create_user_session(thread_id: str, user_id: str) -> bool:
    """Create a new user session record (PRESERVED)"""
    print(f"📝 MAIN->DB: create_user_session({thread_id}, {user_id})")
    return await db_auth_manager.create_user_session(thread_id, user_id)

async def apply_resume_merge_and_save(
    user_id: str,
    email: str,
    candidate_profile_patch: Dict[str, Any],
    raw_cv_text: str = "",
    raw_cv_filename: str = "",
) -> bool:
    """
    Sprint 3 Story 15: load stored profile, merge resume CandidateProfile fields only, persist.
    SearchBrief / PrivateFactSheet are preserved from existing row.
    raw_cv_text / raw_cv_filename are stored directly for cover letter generation (M1/M2).
    """
    from models.profile import merge_resume_candidate_fields, split_profile, merge_profile

    existing = await get_user_profile(user_id) or {}
    merged_flat = merge_resume_candidate_fields(existing, candidate_profile_patch or {})
    cp, sb, pf, _ = split_profile(merged_flat)
    full = merge_profile(cp, sb, pf)
    cleaned = {k: v for k, v in full.items() if v is not None}
    if raw_cv_text:
        cleaned["raw_cv_text"] = raw_cv_text
    if raw_cv_filename:
        cleaned["raw_cv_filename"] = raw_cv_filename
    return await sync_profile_to_database(user_id, email, cleaned)


async def sync_profile_to_database(user_id: str, email: str, profile_data: Dict[str, Any]) -> bool:
    """
    ENHANCED: Sync profile data to user_profiles table with all 27+ fields
    FIXED: Proper field mapping to database schema
    """
    print(f"🔄 MAIN->DB: sync_profile_to_database({user_id}, {email}, {len(profile_data)} fields)")
    print(f"🔍 MAIN->DB: Fields: {list(profile_data.keys())}")
    return await db_auth_manager.upsert_user_profile(user_id, email, profile_data)

async def get_user_profile(user_id: str) -> Optional[Dict[str, Any]]:
    """Get user profile from database (PRESERVED)"""
    print(f"🔍 MAIN->DB: get_user_profile({user_id})")
    return await db_auth_manager.get_user_profile(user_id)

async def get_user_assessments(user_id: str) -> Optional[Dict[str, Any]]:
    """Fetch latest assessment scores for a user from user_assessments table."""
    return await db_auth_manager.get_user_assessments(user_id)

async def get_user_conversations(user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Get user's recent conversations (PRESERVED)"""
    print(f"🔍 MAIN->DB: get_user_conversations({user_id}, {limit})")
    return await db_auth_manager.get_user_conversations(user_id, limit)

async def log_user_interaction(thread_id: str, user_id: Optional[str], interaction_data: Dict[str, Any]) -> bool:
    """Log a user interaction (PRESERVED)"""
    print(f"📝 MAIN->DB: log_user_interaction({thread_id}, {user_id})")
    full_data = {
        'thread_id': thread_id,
        'user_id': user_id,
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'turn_number': 1,  # Default value for required field
        **interaction_data
    }
    return await db_auth_manager.create_interaction_log(full_data)


# Add this function to db_auth.py (around line 450, after the convenience functions)

def calculate_profile_completion(profile_data: Dict[str, Any]) -> float:
    """
    Calculate profile completion percentage (20 fields, aligned with DB and UserProfile).
    """
    ALL_PROFILE_FIELDS = [
        'current_role', 'target_role', 'target_industry', 'target_company_type', 'target_location',
        'min_salary_fulltime', 'target_salary', 'availability_to_start', 'remote_preference',
        'visa_sponsorship_required', 'working_language_pref', 'career_priority',
        'deal_breakers', 'resume_full_name', 'resume_email', 'resume_education',
        'resume_work_experience', 'resume_skills', 'quantified_achievements', 'professional_summary',
    ]
    
    filled_count = 0
    for field in ALL_PROFILE_FIELDS:
        value = profile_data.get(field)
        if value is not None and value != '':
            if isinstance(value, list):
                if len(value) > 0:
                    filled_count += 1
            else:
                filled_count += 1
    
    percentage = round((filled_count / len(ALL_PROFILE_FIELDS)) * 100, 1)
    
    print(f"📊 Profile completion: {filled_count}/{len(ALL_PROFILE_FIELDS)} = {percentage}%")
    
    return percentage

# ============================================
# CROSS-SESSION PERSONALIZATION FUNCTIONS (PRESERVED)
# ============================================

async def get_user_interaction_history(user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
    """Get user's interaction history (PRESERVED)"""
    return await db_auth_manager.get_user_interaction_history(user_id, limit)

async def get_user_search_patterns(user_id: str, days: int = 30) -> Dict[str, Any]:
    """Get user's search patterns (PRESERVED)"""
    return await db_auth_manager.get_user_search_patterns(user_id, days)

async def get_user_industry_patterns(user_id: str, days: int = 30) -> Dict[str, Any]:
    """Get user's industry interest patterns (PRESERVED)"""
    return await db_auth_manager.get_user_industry_patterns(user_id, days)

async def get_user_engagement_metrics(user_id: str) -> Dict[str, Any]:
    """Get user engagement patterns (PRESERVED)"""
    return await db_auth_manager.get_user_engagement_metrics(user_id)


async def get_user_preferences(
    user_id: Optional[str],
    *,
    active_only: bool = True,
    limit: int = 200,
) -> List[Dict[str, Any]]:
    """Fetch the user's active user_preferences rows for ranker boost/penalty.

    Audit G1: ranker.rank_and_filter has user_preferences plumbing
    (exclusions on industry/company_type, negative company_reactions). No
    caller fetched the rows, so the arg was always None — preferences
    were dead code. This helper is the missing read path.

    Returns:
        A list of preference dicts with keys: preference_type, category,
        value, company_id, sentiment, reason, confidence, is_active.
        Empty list on any failure (callers treat as "no preferences").
        Empty list also returned for anonymous users (user_id is None).
    """
    if not user_id:
        return []
    if not db_auth_manager.is_available():
        return []
    try:
        query = (
            db_auth_manager.supabase.table("user_preferences")
            .select(
                "id, preference_type, category, value, company_id, sentiment, "
                "reason, confidence, is_active"
            )
            .eq("user_id", user_id)
        )
        if active_only:
            query = query.eq("is_active", True)
        result = query.limit(limit).execute()
        return result.data or []
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # Ranker treats missing preferences as "no preferences" — never
        # block a search because the preference lookup blipped.
        logger.warning("USER_PREFERENCES_FETCH_ERROR user=%s: %s", user_id[:8], e)
        return []


async def record_company_save_preference(
    *,
    user_id: str,
    company_id: Optional[str],
    industry: Optional[str],
    company_type: Optional[str],
) -> None:
    """When a user saves a company, write a positive `company_reaction` row
    and a positive industry/type signal row so the next search ranks
    similar companies higher.

    Audit G1 phase 1. This is the WRITE side of the feedback loop — the
    READ side is `get_user_preferences` above. The ranker already knows
    how to weight 'company_reaction' rows with sentiment='positive' and
    industry/type matches.

    Best-effort: never raises. The user's save MUST NOT fail because the
    preference write failed.
    """
    if not user_id:
        return
    if not db_auth_manager.is_available():
        return
    try:
        rows: List[Dict[str, Any]] = []
        if company_id:
            rows.append({
                "user_id": user_id,
                "preference_type": "company_reaction",
                "category": None,
                "value": str(company_id),
                "company_id": str(company_id),
                "sentiment": "positive",
                "reason": "user saved this company",
                "confidence": 1.0,
                "is_active": True,
            })
        if industry:
            rows.append({
                "user_id": user_id,
                "preference_type": "industry_signal",
                "category": "industry",
                "value": industry,
                "sentiment": "positive",
                "reason": "user saved a company in this industry",
                "confidence": 0.7,
                "is_active": True,
            })
        if company_type:
            rows.append({
                "user_id": user_id,
                "preference_type": "company_type_signal",
                "category": "company_type",
                "value": company_type,
                "sentiment": "positive",
                "reason": "user saved a company of this type",
                "confidence": 0.7,
                "is_active": True,
            })
        if not rows:
            return
        db_auth_manager.supabase.table("user_preferences").insert(rows).execute()
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("RECORD_PREFERENCE_FAILED user=%s", user_id[:8])


def is_database_available() -> bool:
    """Check if database operations are available (PRESERVED)"""
    return db_auth_manager.is_available()

# ============================================
# SESSION MANAGEMENT CONVENIENCE FUNCTIONS
# ============================================

async def update_conversation_session(thread_id: str, user_id: str, updates: Dict[str, Any]) -> bool:
    """Update conversation session with context data.

    Audit fix #43: user_id is required so the underlying UPDATE is scoped
    to the owner. Pass current_user.id from get_current_user(request).
    """
    print(f"🔄 MAIN->DB: update_conversation_session({thread_id}, {list(updates.keys())})")
    return await db_auth_manager.update_conversation_session(thread_id, user_id, updates)

async def end_conversation_session(thread_id: str, user_id: str, summary: str = None) -> bool:
    """End conversation session with summary.

    Audit fix #43: user_id is required so the underlying UPDATE is scoped
    to the owner. Pass current_user.id from get_current_user(request).
    """
    print(f"🏁 MAIN->DB: end_conversation_session({thread_id})")
    return await db_auth_manager.end_conversation_session(thread_id, user_id, summary)