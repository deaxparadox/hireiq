from langchain_google_genai import ChatGoogleGenerativeAI
from config.settings import settings
import google.generativeai as genai

# Configure Google Generative AI
genai.configure(api_key=settings.google_api_key)

# LangChain Google Gemini client
llm = ChatGoogleGenerativeAI(
    model=settings.llm_model,
    temperature=settings.temperature,
    google_api_key=settings.google_api_key,
)

# Structured output LLM with lower temperature for extraction
structured_llm = ChatGoogleGenerativeAI(
    model=settings.llm_model,
    temperature=0.1,  # Lower temperature for extraction
    google_api_key=settings.google_api_key,
    max_output_tokens=1024,
    top_p=0.8,
    top_k=10,
)

# ✅ GROUNDED SEARCH: Use official Google Genai client for grounded search
# Reference: https://ai.google.dev/gemini-api/docs/google-search
try:
    # Method 1: Official Google documentation approach
    print("🔍 Attempting to configure grounded search using official Google genai client...")
    from google import genai
    from google.genai import types

    # Create client and grounding tool exactly as in Google docs
    client = genai.Client()
    grounding_tool = types.Tool(google_search=types.GoogleSearch())

    # Store the client and config for use in endpoints
    grounded_search_client = client
    grounded_search_config = types.GenerateContentConfig(tools=[grounding_tool])
    grounded_search_model = None  # Not used with new client, but needed for compatibility

    print("✅ Successfully configured grounded search using official Google genai client!")

except Exception as e1:
    print(f"❌ Official genai client method failed: {e1}")
    try:
        # Method 2: Fallback to GenerativeModel approach
        print("🔄 Falling back to GenerativeModel approach...")
        from google.generativeai import GenerativeModel

        # Try dictionary format
        grounding_tool = {"google_search": {}}
        grounded_search_model = GenerativeModel(settings.llm_model, tools=[grounding_tool])
        grounded_search_client = None  # Mark as using legacy approach
        grounded_search_config = None

        print("✅ Successfully configured grounded search using GenerativeModel fallback!")
    except Exception as e2:
        print(f"❌ GenerativeModel fallback failed: {e2}")
        # Method 3: No tools (final fallback)
        print("⚠️ Warning: All grounded search methods failed, using model without tools")
        print(f"   - Official genai error: {e1}")
        print(f"   - GenerativeModel error: {e2}")

        from google.generativeai import GenerativeModel
        grounded_search_model = GenerativeModel(settings.llm_model)
        grounded_search_client = None
        grounded_search_config = None