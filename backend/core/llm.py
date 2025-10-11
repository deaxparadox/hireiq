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

# ✅ GROUNDED SEARCH: Exact implementation from official Google documentation
# Reference: https://ai.google.dev/gemini-api/docs/google-search
print("🔍 Implementing grounded search exactly as per Google documentation...")

try:
    # Exact implementation from Google docs
    from google import genai
    from google.genai import types

    # Initialize client (API key is handled by environment variable GOOGLE_API_KEY)
    client = genai.Client()

    # Create grounding tool exactly as in documentation
    grounding_tool = types.Tool(
        google_search=types.GoogleSearch()
    )

    # Create config exactly as in documentation
    config = types.GenerateContentConfig(
        tools=[grounding_tool]
    )

    # Store for use in endpoints
    grounded_search_client = client
    grounded_search_config = config
    grounded_search_model = None  # Not used with new client
    use_new_client = True

    print("✅ Successfully configured grounded search using official Google documentation pattern!")
    print(f"   - Client initialized: {type(client)}")
    print(f"   - Grounding tool configured: Google Search")
    print(f"   - Model to use: {settings.llm_model}")

    # Test basic client functionality
    print(f"🧪 Testing client availability...")
    if hasattr(client, 'models'):
        print(f"   - Client.models available: ✅")
    else:
        print(f"   - Client.models missing: ❌")

except ImportError as import_error:
    print(f"❌ Import error: {import_error}")
    print(f"   Make sure 'google-genai' package is installed")
    raise Exception(f"Required package not available: {import_error}")
except Exception as config_error:
    print(f"❌ Configuration error: {config_error}")
    raise Exception(f"Failed to configure grounded search: {config_error}")

except Exception as fallback_error:
    print(f"❌ Grounded search configuration failed: {fallback_error}")
    print(f"   This may be due to API permissions, billing, or package version issues")

    # Fallback: Use regular model without grounded search
    print("🔄 Falling back to regular Gemini model without grounded search...")

    try:
        from google.generativeai import GenerativeModel
        grounded_search_model = GenerativeModel(settings.llm_model)
        grounded_search_client = None
        grounded_search_config = None
        use_new_client = False

        print("✅ Fallback model configured successfully (no grounded search)")
        print("⚠️  Note: Job search will use AI generation instead of real web search")

    except Exception as final_error:
        print(f"❌ Even fallback model failed: {final_error}")
        raise Exception(f"Cannot initialize any Gemini model: {final_error}")

# Print final configuration
print(f"🔧 Final grounded search configuration:")
print(f"   - Using new client: {use_new_client}")
print(f"   - Grounded search available: {grounded_search_client is not None}")
print(f"   - Model: {settings.llm_model}")

# Export variables for use in endpoints
__all__ = [
    'llm', 'structured_llm',
    'grounded_search_client', 'grounded_search_config', 'grounded_search_model',
    'use_new_client'
]