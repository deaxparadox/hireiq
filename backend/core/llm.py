# Replace the entire backend/core/llm.py file:

from langchain_google_genai import ChatGoogleGenerativeAI
from config.settings import settings
import google.generativeai as genai
import httpx

# Configure Google Generative AI
genai.configure(api_key=settings.google_api_key)

# ✅ FIX: Create HTTP client with explicit timeouts
http_client = httpx.AsyncClient(
    timeout=httpx.Timeout(
        connect=10.0,    # 10 seconds to establish connection
        read=30.0,       # 30 seconds to read response
        write=10.0,      # 10 seconds to write request
        pool=60.0        # 60 seconds total timeout
    ),
    limits=httpx.Limits(
        max_connections=20,
        max_keepalive_connections=5
    )
)

# ✅ FIX: LangChain Google Gemini client with timeouts
llm = ChatGoogleGenerativeAI(
    model=settings.llm_model,
    temperature=settings.temperature,
    google_api_key=settings.google_api_key,
    # ✅ NEW: Add timeout and performance settings
    request_timeout=30,  # 30 second timeout for API calls
    max_retries=2,       # Retry failed calls twice
    # ✅ NEW: Use our custom HTTP client
    client=http_client
)

# ✅ FIX: Structured output LLM with timeouts
structured_llm = ChatGoogleGenerativeAI(
    model=settings.llm_model,
    temperature=0.1,  # Lower temperature for extraction
    google_api_key=settings.google_api_key,
    max_output_tokens=1024,
    top_p=0.8,
    top_k=10,
    # ✅ NEW: Add timeout and performance settings
    request_timeout=20,  # 20 second timeout for extraction
    max_retries=2,       # Retry failed calls twice
    # ✅ NEW: Use our custom HTTP client
    client=http_client
)

# ✅ OPTIONAL: Add LLM timing wrapper for debugging
import time
import logging
from typing import Any

logger = logging.getLogger(__name__)

class TimedLLMWrapper:
    """Wrapper to add timing logs to LLM calls"""
    
    def __init__(self, llm_instance, name="LLM"):
        self.llm = llm_instance
        self.name = name
    
    async def ainvoke(self, *args, **kwargs):
        start_time = time.time()
        try:
            print(f"🤖 {self.name} call starting...")  # ✅ Use print to ensure visibility
            result = await self.llm.ainvoke(*args, **kwargs)
            duration = time.time() - start_time
            print(f"✅ {self.name} completed in {duration:.2f}s")  # ✅ Use print to ensure visibility
            return result
        except Exception as e:
            duration = time.time() - start_time
            print(f"❌ {self.name} failed after {duration:.2f}s: {e}")  # ✅ Use print to ensure visibility
            raise

# ✅ OPTIONAL: Wrap LLMs with timing (uncomment to enable timing logs)
llm = TimedLLMWrapper(llm, "Main-LLM")
structured_llm = TimedLLMWrapper(structured_llm, "Extraction-LLM")