# backend/config/settings.py
import logging
import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

logger = logging.getLogger(__name__)


class ConfigValidationError(Exception):
    """Raised at startup when required environment variables are missing."""

    def __init__(self, message: str, missing: list[str]):
        super().__init__(message)
        self.missing = missing


def _mask_value(value: str) -> str:
    """Return a safe, masked representation for logging (no secrets)."""
    if not value or not value.strip():
        return "(empty)"
    s = value.strip()
    if len(s) <= 4:
        return "****"
    return s[:2] + "..." + s[-2:] + f" (len={len(s)})"


# Get the backend directory
BACKEND_DIR = Path(__file__).parent.parent
ROOT_DIR = BACKEND_DIR.parent

# Load .env from root directory when running from backend/
env_path = ROOT_DIR / ".env"
if env_path.exists():
    load_dotenv(env_path)
    logger.info("Loaded environment from: %s", env_path)
else:
    # Try to load from backend directory as fallback
    env_path = BACKEND_DIR / ".env"
    if env_path.exists():
        load_dotenv(env_path)
        logger.info("Loaded environment from: %s", env_path)
    else:
        logger.warning("No .env file found")


class Settings(BaseSettings):
    # Security
    # SEC-1: No hardcoded default - require explicit SECRET_KEY in env
    secret_key: str = os.getenv("SECRET_KEY", "")
    # Admin API key — required to call /api/admin/* endpoints
    admin_secret_key: str = os.getenv("ADMIN_SECRET_KEY", "")

    # API Keys
    google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
    
    # Supabase Configuration
    supabase_url: str = os.getenv("SUPABASE_URL", "")
    supabase_key: str = os.getenv("SUPABASE_ANON_KEY", "")  # Anon key for user operations
    supabase_service_key: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")  # Service key for backend operations
    supabase_jwt_secret: str = os.getenv("SUPABASE_JWT_SECRET", "")  # JWT secret for HS256 token verification (Supabase Dashboard → Settings → API)
    
    # LiveKit Configuration (for video/audio rooms)
    LIVEKIT_URL: Optional[str] = os.getenv("LIVEKIT_URL", "")
    LIVEKIT_API_KEY: Optional[str] = os.getenv("LIVEKIT_API_KEY", "")
    LIVEKIT_API_SECRET: Optional[str] = os.getenv("LIVEKIT_API_SECRET", "")
    
    # OpenAI (required when voice/LiveKit is enabled, for voice agent)
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")

    # Cartesia TTS (replaces OpenAI TTS in voice pipeline)
    cartesia_api_key: str = os.getenv("CARTESIA_API_KEY", "")

    # Deepgram STT (streaming, replaces OpenAI Whisper for lower latency)
    deepgram_api_key: str = os.getenv("DEEPGRAM_API_KEY", "")

    # Voice agent model + VAD tuning (env-configurable for A/B and cost control)
    # Dev: AKIRA_REALTIME_MODEL=gpt-4o-mini-realtime-preview
    # Prod: AKIRA_REALTIME_MODEL=gpt-4o-realtime-preview (VA-6 default once M0d is live)
    AKIRA_REALTIME_MODEL: str = os.getenv("AKIRA_REALTIME_MODEL", "gpt-4o-mini-realtime-preview")
    AKIRA_VAD_THRESHOLD: float = float(os.getenv("AKIRA_VAD_THRESHOLD", "0.5"))
    AKIRA_VAD_PREFIX_MS: int = int(os.getenv("AKIRA_VAD_PREFIX_MS", "300"))
    AKIRA_VAD_SILENCE_MS: int = int(os.getenv("AKIRA_VAD_SILENCE_MS", "400"))
    
    # App Settings
    app_name: str = "Career Advisor Platform"
    debug: bool = os.getenv("DEBUG", "False").lower() == "true"
    
    # Frontend URL for CORS
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:3000")
    backend_url: str = os.getenv("BACKEND_URL", "http://localhost:8000")

    # SEC-3: Additional CORS origins (e.g., Vercel preview URLs)
    @property
    def additional_cors_origins(self) -> list[str]:
        """Extra allowed CORS origins (comma-separated). For Vercel preview URLs etc."""
        raw = os.getenv("ADDITIONAL_CORS_ORIGINS", "")
        if not raw.strip():
            return []
        return [o.strip() for o in raw.split(",") if o.strip()]

    # Sentry (error tracking) - optional; disabled when DSN is empty
    sentry_dsn: Optional[str] = os.getenv("SENTRY_DSN_BACKEND", "")
    sentry_environment: str = os.getenv("SENTRY_ENVIRONMENT", "development")
    
    # Model Settings
    llm_model: str = os.getenv("LLM_MODEL", "gemini-2.5-flash")  # Using full version for grounded search support
    llm_lite_model: str = os.getenv("LLM_LITE_MODEL", "gemini-2.5-flash-lite")
    temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.0"))  # Read from env or default to 0.0 for deterministic extraction
    llm_enable_pro_fallback: bool = os.getenv("LLM_ENABLE_PRO_FALLBACK", "true").lower() != "false"

    # Story 9: LLM concurrency and timeout (tune per Gemini tier: free 5–10, pay 30–50, provisioned 100+)
    @property
    def llm_max_concurrent(self) -> int:
        return int(os.getenv("LLM_MAX_CONCURRENT", "50"))

    @property
    def llm_timeout_seconds(self) -> float:
        return float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))

    # Audit #46: per-user daily cap on credit-burning contact lookups
    # (Apollo/Prospeo). Cache hits and linkedin_fallback URL generation
    # do NOT count toward this. Default is conservative; raise via env
    # var if a paying tier or beta cohort needs more headroom.
    @property
    def contact_daily_cap(self) -> int:
        return int(os.getenv("CONTACT_DAILY_CAP", "20"))

    # Job freshness gate (days) for the search retriever + ranker. Read
    # via property so an env change picks up at the next request without
    # needing a redeploy. PredictLeads cron syncs every 2 days, so 7
    # gives ~3 sync cycles of coverage.
    @property
    def max_job_age_days(self) -> int:
        return int(os.getenv("MAX_JOB_AGE_DAYS", "7"))

    # Session Settings
    session_timeout_minutes: int = 30
    
    # Redis (optional — enables distributed cache and token blacklist)
    redis_url: str = os.getenv("REDIS_URL", "")

    # Database settings for checkpointing (relative to backend directory)
    database_url: Optional[str] = os.getenv("DATABASE_URL", "sqlite:///career_advisor.db")

    # Story 9: PostgreSQL checkpointer URL for production scale (same Supabase DB; use direct connection)
    # Set POSTGRES_CHECKPOINT_URL to your Supabase Postgres URI (Settings → Database → Connection string, port 5432).
    @property
    def postgres_checkpoint_url(self) -> Optional[str]:
        """Direct PostgreSQL URL for LangGraph checkpointer. Prefer POSTGRES_CHECKPOINT_URL; else DATABASE_URL if postgres."""
        url = os.getenv("POSTGRES_CHECKPOINT_URL") or self.database_url
        if url and (url.startswith("postgresql://") or url.startswith("postgres://")):
            return url
        return None

    # Company Validation Settings
    company_validation_enabled: bool = os.getenv("COMPANY_VALIDATION_ENABLED", "True").lower() == "true"
    validation_timeout_seconds: int = int(os.getenv("VALIDATION_TIMEOUT_SECONDS", "10"))
    validation_max_retries: int = int(os.getenv("VALIDATION_MAX_RETRIES", "2"))
    validation_cache_hours: int = int(os.getenv("VALIDATION_CACHE_HOURS", "24"))

    # Feature Flags for UI Elements
    enable_graph_enrich: bool = os.getenv("ENABLE_GRAPH_ENRICH", "True").lower() == "true"

    @property
    def subscription_gating_enabled(self) -> bool:
        """Enable paid-access gating for authenticated app features."""
        return os.getenv("SUBSCRIPTION_GATING_ENABLED", "False").lower() == "true"

    @property
    def stripe_secret_key(self) -> str:
        return os.getenv("STRIPE_SECRET_KEY", "")

    @property
    def stripe_webhook_secret(self) -> str:
        return os.getenv("STRIPE_WEBHOOK_SECRET", "")

    @property
    def stripe_price_monthly_id(self) -> str:
        return os.getenv("STRIPE_PRICE_MONTHLY_ID", "")

    @property
    def stripe_price_annual_id(self) -> str:
        return os.getenv("STRIPE_PRICE_ANNUAL_ID", "")

    # ==========================================================================
    # GRAPH RANKING FEATURE FLAGS (Week 1: Ontology-Powered Ranking)
    # ==========================================================================
    # When enabled, companies are re-ranked using P→I edge weights from ontology.
    # This provides graph-aware ranking based on how well a company's industry
    # matches the user's profession (e.g., 35% of Software Developers work in IT).
    #
    # Disabled: sort is now driven by composite_score DESC (Phase 2).
    # graph_score still computed for UI display (graph_why text) but not used for ordering.
    @property
    def graph_ranking_enabled(self) -> bool:
        """Enable ontology-powered company ranking (P→I edge weights)"""
        return os.getenv("GRAPH_RANKING_ENABLED", "False").lower() == "true"

    # ==========================================================================
    # WEEK 2 FEATURES: Industry Hierarchy & Skill→Profession Suggestions
    # ==========================================================================
    @property
    def industry_hierarchy_expansion_enabled(self) -> bool:
        """
        Enable industry hierarchy expansion in search.
        When True, searching "Healthcare" also returns Biotech, Medical Devices, Pharma, etc.
        Uses OntologyCache.get_db_label_terms() for parent→child traversal.
        """
        return os.getenv("INDUSTRY_HIERARCHY_EXPANSION", "True").lower() == "true"

    @property
    def skill_profession_suggestions_enabled(self) -> bool:
        """
        Enable S→P reverse index for profession suggestions.
        When True, users with skills can discover matching professions.
        Example: "I know Python, SQL" → suggests Data Engineer, Backend Dev roles.
        """
        return os.getenv("SKILL_PROFESSION_SUGGESTIONS", "True").lower() == "true"

    # ==========================================================================
    # WEEK 3 FEATURES: Education→Profession & Education→Industry Mappings
    # ==========================================================================
    @property
    def education_profession_mappings_enabled(self) -> bool:
        """
        Enable E→P mappings for education-based profession suggestions.
        When True, users with education fields can discover matching professions.
        Example: "Computer Science degree" → suggests Software Engineer, Data Scientist roles.
        Uses education_to_professions.json for E→P and P→E lookups.
        """
        return os.getenv("EDUCATION_PROFESSION_MAPPINGS", "True").lower() == "true"

    @property
    def education_industry_mappings_enabled(self) -> bool:
        """
        Enable E→I mappings for education-based industry suggestions.
        When True, users with education fields can discover relevant industries.
        Example: "Computer Science degree" → suggests Technology, Financial Services industries.
        Uses education_to_industries.json for E→I and I→E lookups.
        """
        return os.getenv("EDUCATION_INDUSTRY_MAPPINGS", "True").lower() == "true"

    @property
    def graph_edge_explanations_enabled(self) -> bool:
        """
        Enable "Why this works" explanations showing graph edges.
        When True, enrichment includes explanations like:
        "Your CS degree → Software Engineering → Tech Industry"
        Requires education_profession_mappings_enabled or education_industry_mappings_enabled.
        """
        return os.getenv("GRAPH_EDGE_EXPLANATIONS", "True").lower() == "true"

    # ==========================================================================
    # TIERING CONSOLIDATION (Completed 2026-01-14)
    # ==========================================================================
    # Step 5 Complete: CompanyTieringService is now the canonical tiering engine.
    # Shadow mode removed - parity validated via test_tiering_parity.py.
    # job_matching_service.compute_tier_with_job_matching() is deprecated.

    # NOTE (2024-12-24): Job verification settings removed.
    # Web-based job verification (Serper/Gemini grounded search) has been deprecated.
    # Jobs are now sourced from the database 'jobs' table.
    # Removed settings: enable_job_verification, serper_api_key, job_verification_timeout,
    # min_companies_with_jobs, enable_grounded_job_verification, enable_llm_job_verification,
    # job_fetch_timeout, job_max_urls_per_company, job_min_text_length, job_embedding_threshold,
    # job_cache_hours, job_max_concurrent_fetches

    # Performance Mode Settings for Tests
    # NOTE: These use @property to read env vars at access time, allowing tests to override them
    # after module import. This is intentional - do not change back to class attributes.

    @property
    def skip_llm_search_fallback(self) -> bool:
        """Skip LLM company generation when DB has < 10 results (saves ~13s)"""
        return os.getenv("SKIP_LLM_SEARCH_FALLBACK", "False").lower() == "true"

    @property
    def skip_llm_enrichment(self) -> bool:
        """Skip LLM-based match reason generation in enrichment (saves ~14s)"""
        return os.getenv("SKIP_LLM_ENRICHMENT", "False").lower() == "true"

    # REMOVED: skip_semantic_search — no semantic/vector search exists in retrieval.
    # All 3 strategies (text_search, exact_match, fuzzy_match) are SQL queries.
    # Embeddings (core/embeddings.py) are used only for ontology fallback,
    # chat reference resolution, and extraction dimensions — not retrieval.

    @property
    def min_companies_for_context_tests(self) -> int:
        """Accept fewer companies for context/turn classification tests"""
        return int(os.getenv("MIN_COMPANIES_FOR_CONTEXT_TESTS", "3"))

    @property
    def backend_database_key(self) -> str:
        """
        Return the non-privileged key for normal backend database operations.
        Service-role access must use explicit admin code paths.
        """
        return self.supabase_key

    class Config:
        env_file = str(env_path)
        extra = "ignore"

# Create settings instance
settings = Settings()

# LangSmith: keep tracing off in local dev (DEBUG) and production — prompts may contain profile context
_debug_env = os.getenv("DEBUG", "").strip().lower() in ("true", "1", "yes")
_prod_env = str(os.getenv("SENTRY_ENVIRONMENT", os.getenv("ENVIRONMENT", ""))).strip().lower() == "production"
if _debug_env or _prod_env:
    os.environ["LANGCHAIN_TRACING_V2"] = "false"

# ---------------------------------------------------------------------------
# Startup config validation: fail fast if required env vars are missing
# ---------------------------------------------------------------------------

REQUIRED_ALWAYS = [
    ("GOOGLE_API_KEY", lambda: settings.google_api_key),
    ("SUPABASE_URL", lambda: settings.supabase_url),
    ("SUPABASE_ANON_KEY", lambda: settings.supabase_key),
    ("SECRET_KEY", lambda: settings.secret_key),  # SEC-1: No hardcoded default
]


def _is_voice_enabled() -> bool:
    """Voice is expected when LIVEKIT_URL is set (opt-in)."""
    return bool((settings.LIVEKIT_URL or "").strip())


def _required_for_voice() -> list[tuple[str, callable]]:
    return [
        ("LIVEKIT_URL", lambda: settings.LIVEKIT_URL or ""),
        ("LIVEKIT_API_KEY", lambda: settings.LIVEKIT_API_KEY or ""),
        ("LIVEKIT_API_SECRET", lambda: settings.LIVEKIT_API_SECRET or ""),
        ("OPENAI_API_KEY", lambda: settings.openai_api_key),
    ]


def validate_startup_config() -> None:
    """
    Validate required environment variables at startup.
    Raises ConfigValidationError if any required var is missing.
    Logs a config summary (masked) at INFO.
    Skipped when PYTEST_CURRENT_TEST or SKIP_CONFIG_VALIDATION=1 (e.g. tests).
    """
    if os.environ.get("SKIP_CONFIG_VALIDATION") == "1" or "PYTEST_CURRENT_TEST" in os.environ:
        logger.info("Skipping config validation (test or SKIP_CONFIG_VALIDATION=1)")
        return
    missing: list[str] = []
    for name, getter in REQUIRED_ALWAYS:
        val = getter()
        if not val or not str(val).strip():
            missing.append(name)

    voice_enabled = _is_voice_enabled()
    if voice_enabled:
        for name, getter in _required_for_voice():
            val = getter()
            if not val or not str(val).strip():
                missing.append(name)

    if missing:
        raise ConfigValidationError(
            f"Missing required environment variable(s): {', '.join(missing)}. "
            "Set them in .env or the environment and restart.",
            missing=missing,
        )

    # SEC-1: weak SECRET_KEY produces forgeable signed tokens. itsdangerous
    # uses HMAC-SHA256 underneath. Threshold matches utils/tokens.py:
    # 24 bytes (192 bits) — enough headroom over NIST's 128-bit minimum to
    # catch hand-typed/trivially-weak secrets, while leaving room for keys
    # generated as `secrets.token_urlsafe(20)` (yields 30 bytes encoded).
    # An attacker who brute-forces the HMAC key can mint unsubscribe /
    # digest tokens for any user; enforced here so misconfig surfaces at
    # boot, not at first token decode.
    _SECRET_KEY_MIN_BYTES = 24
    if len(settings.secret_key.encode("utf-8")) < _SECRET_KEY_MIN_BYTES:
        raise ConfigValidationError(
            f"SECRET_KEY is shorter than {_SECRET_KEY_MIN_BYTES} bytes "
            f"(currently {len(settings.secret_key.encode('utf-8'))}). "
            "Generate a strong key with `openssl rand -base64 32` and set "
            "SECRET_KEY in the environment.",
            missing=["SECRET_KEY"],
        )

    # SEC-04: Block DEBUG=true in production — prevents JWT bypass and admin escalation
    _env = os.getenv("SENTRY_ENVIRONMENT", os.getenv("ENVIRONMENT", "")).strip().lower()
    if settings.debug and _env == "production":
        raise ConfigValidationError(
            "FATAL: DEBUG=True is not allowed when SENTRY_ENVIRONMENT=production. "
            "This would disable JWT verification and admin checks. "
            "Set DEBUG=False or remove it from the environment.",
            missing=["DEBUG=False"],
        )

    # Log config summary with masked values (INFO)
    summary = [
        "Config summary (values masked):",
        f"  GOOGLE_API_KEY={_mask_value(settings.google_api_key)}",
        f"  SUPABASE_URL={_mask_value(settings.supabase_url)}",
        f"  SUPABASE_ANON_KEY={_mask_value(settings.supabase_key)}",
        f"  SECRET_KEY={_mask_value(settings.secret_key)}",
        f"  DEBUG={settings.debug}",
        f"  FRONTEND_URL={settings.frontend_url}",
        f"  DATABASE_URL={'set' if settings.database_url else '(empty)'}",
    ]
    
    # SEC-1: Prominent warning when DEBUG is enabled
    if settings.debug:
        summary.append("  *** WARNING: DEBUG=True — JWT signature verification DISABLED, admin bypass ON ***")
    if settings.supabase_service_key:
        summary.append("  SUPABASE_SERVICE_ROLE_KEY=set (masked)")
    else:
        summary.append("  SUPABASE_SERVICE_ROLE_KEY=(not set, using anon key)")
    if voice_enabled:
        summary.append("  Voice enabled: LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET, OPENAI_API_KEY=set (masked)")
    else:
        summary.append("  Voice/LiveKit=not configured (LIVEKIT_URL not set)")
    logger.info("\n".join(summary))


# Run validation at import time so the app refuses to start if config is invalid
validate_startup_config()