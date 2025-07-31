# Fix your backend/config/settings.py to properly load .env file:

# backend/config/settings.py
import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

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
    supabase_url: str = os.getenv("SUPABASE_URL", "")
    supabase_key: str = os.getenv("SUPABASE_ANON_KEY", "")
    
    # App Settings
    app_name: str = "Career Advisor Platform"
    debug: bool = os.getenv("DEBUG", "True").lower() == "true"
    
    # Frontend URL for CORS
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:3000")
    
    # Model Settings
    llm_model: str = "gemini-1.5-flash"
    temperature: float = 0.7
    
    # Session Settings
    session_timeout_minutes: int = 30
    
    # Database settings for checkpointing (relative to backend directory)
    database_url: Optional[str] = os.getenv("DATABASE_URL", "sqlite:///career_advisor.db")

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