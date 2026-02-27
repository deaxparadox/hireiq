# backend/config/settings.py
import logging
import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# Get the backend directory
BACKEND_DIR = Path(__file__).parent.parent
ROOT_DIR = BACKEND_DIR.parent

# Load .env from root directory when running from backend/
env_path = ROOT_DIR / ".env"
if env_path.exists():
    load_dotenv(env_path)
    print(f"✅ Loaded environment from: {env_path}")
else:
    # Try to load from backend directory as fallback
    env_path = BACKEND_DIR / ".env"
    if env_path.exists():
        load_dotenv(env_path)
        print(f"✅ Loaded environment from: {env_path}")
    else:
        print("⚠️  No .env file found")

class Settings(BaseSettings):
    # API Keys
    google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
    
    # Supabase Configuration
    supabase_url: str = os.getenv("SUPABASE_URL", "")
    supabase_key: str = os.getenv("SUPABASE_ANON_KEY", "")  # Anon key for user operations
    supabase_service_key: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")  # Service key for backend operations
    
    # LiveKit Configuration (for video/audio rooms)
    LIVEKIT_URL: Optional[str] = os.getenv("LIVEKIT_URL", "")
    LIVEKIT_API_KEY: Optional[str] = os.getenv("LIVEKIT_API_KEY", "")
    LIVEKIT_API_SECRET: Optional[str] = os.getenv("LIVEKIT_API_SECRET", "")
    
    # App Settings
    app_name: str = "Career Advisor Platform"
    debug: bool = os.getenv("DEBUG", "True").lower() == "true"
    
    # Frontend URL for CORS
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:3000")
    
    # Model Settings
    llm_model: str = os.getenv("LLM_MODEL", "gemini-2.5-flash")  # Using full version for grounded search support
    temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.0"))  # Read from env or default to 0.0 for deterministic extraction
    
    # Session Settings
    session_timeout_minutes: int = 30
    
    # Database settings for checkpointing (relative to backend directory)
    database_url: Optional[str] = os.getenv("DATABASE_URL", "sqlite:///career_advisor.db")
    
    # Company Validation Settings
    company_validation_enabled: bool = os.getenv("COMPANY_VALIDATION_ENABLED", "True").lower() == "true"
    validation_timeout_seconds: int = int(os.getenv("VALIDATION_TIMEOUT_SECONDS", "10"))
    validation_max_retries: int = int(os.getenv("VALIDATION_MAX_RETRIES", "2"))
    validation_cache_hours: int = int(os.getenv("VALIDATION_CACHE_HOURS", "24"))

    # Feature Flags for UI Elements
    enable_graph_enrich: bool = os.getenv("ENABLE_GRAPH_ENRICH", "True").lower() == "true"

    # ==========================================================================
    # GRAPH RANKING FEATURE FLAGS (Week 1: Ontology-Powered Ranking)
    # ==========================================================================
    # When enabled, companies are re-ranked using P→I edge weights from ontology.
    # This provides graph-aware ranking based on how well a company's industry
    # matches the user's profession (e.g., 35% of Software Developers work in IT).
    #
    # Controlled rollout: Start with False, enable after validation.
    # Does NOT change tier assignment (A/B/C) - only affects sort order within tier.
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

    @property
    def skip_semantic_search(self) -> bool:
        """Skip embedding-based semantic search (saves ~8s)"""
        return os.getenv("SKIP_SEMANTIC_SEARCH", "False").lower() == "true"

    @property
    def min_companies_for_context_tests(self) -> int:
        """Accept fewer companies for context/turn classification tests"""
        return int(os.getenv("MIN_COMPANIES_FOR_CONTEXT_TESTS", "3"))

    @property
    def backend_database_key(self) -> str:
        """
        Return the appropriate key for backend database operations
        Priority: service_role_key > anon_key
        """
        if self.supabase_service_key:
            return self.supabase_service_key
        return self.supabase_key

    class Config:
        env_file = str(env_path)
        extra = "ignore"

# Create settings instance
settings = Settings()

# Validate critical settings
if not settings.google_api_key:
    print("WARNING: GOOGLE_API_KEY not set in environment variables")
    
if not settings.supabase_url or not settings.supabase_key:
    print("WARNING: Supabase credentials not set. Will use local fallback.")

if settings.supabase_service_key:
    print("✅ Service role key configured - backend will have full database access")
else:
    print("⚠️  Service role key not set - using anon key for backend operations")

# LiveKit / voice agent: warn when URL is set but other vars are missing (deployment will fail for voice)
_livekit_url = (settings.LIVEKIT_URL or "").strip()
_livekit_key = (settings.LIVEKIT_API_KEY or "").strip()
_livekit_secret = (settings.LIVEKIT_API_SECRET or "").strip()
_openai_key = (os.getenv("OPENAI_API_KEY") or "").strip()
if _livekit_url and (_livekit_key and _livekit_secret and _openai_key):
    logger.info("LiveKit/voice agent env vars configured; voice agent available.")
elif _livekit_url:
    missing = []
    if not _livekit_key:
        missing.append("LIVEKIT_API_KEY")
    if not _livekit_secret:
        missing.append("LIVEKIT_API_SECRET")
    if not _openai_key:
        missing.append("OPENAI_API_KEY")
    logger.warning(
        "LiveKit URL is set but voice agent env vars are missing: %s. Voice agent may not work.",
        ", ".join(missing),
    )