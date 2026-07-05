import hashlib
import logging
import httpx
import anthropic
from backend.config import settings
from backend.cache import get_cache, set_cache

logger = logging.getLogger(__name__)

# Initialize Anthropic client (if configured)
try:
    if settings.ANTHROPIC_API_KEY and settings.ANTHROPIC_API_KEY != "mock-key-or-replace-with-real-anthropic-key":
        anthropic_client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
    else:
        anthropic_client = None
except Exception as e:
    logger.error(f"Failed to initialize Anthropic client: {e}")
    anthropic_client = None

# Helper to verify if a Gemini API key is valid (not a default mock placeholder)
def has_valid_gemini_key() -> bool:
    return (
        settings.GEMINI_API_KEY is not None and 
        settings.GEMINI_API_KEY != "" and 
        "mock-key" not in settings.GEMINI_API_KEY
    )

async def call_gemini_api(title: str, description: str) -> str:
    """Make an asynchronous REST API call to Google Gemini 2.5 Flash."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={settings.GEMINI_API_KEY}"
    prompt = (
        f"Summarise the following software issue (title and description) into a single concise paragraph (2-3 sentences max). "
        f"Focus on what is broken and what needs to be fixed. Avoid conversational filler.\n\n"
        f"Title: {title}\n"
        f"Description: {description}"
    )
    payload = {
        "contents": [{
            "parts": [{
                "text": prompt
            }]
        }]
    }
    async with httpx.AsyncClient() as client:
        response = await client.post(url, json=payload, timeout=10.0)
        response.raise_for_status()
        data = response.json()
        
        # Parse Gemini JSON response structure
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()

async def get_fallback_summary(description: str) -> str:
    """Helper to extract first 2 sentences from description."""
    sentences = [s.strip() for s in description.split(".") if s.strip()]
    summary = ". ".join(sentences[:2])
    if summary and not summary.endswith("."):
        summary += "."
    return summary if summary else "No description available for summarisation."

async def summarise(title: str, description: str) -> str:
    """
    Summarise issue details.
    Checks Redis cache first.
    If cached value is missing:
    - Calls Google Gemini 1.5 Flash (if GEMINI_API_KEY is set)
    - Fails back to Anthropic Claude (if ANTHROPIC_API_KEY is set)
    - Fails back to sentence extraction if both API attempts fail or are unconfigured.
    """
    if not description:
        return "No description provided."

    # Cache key based on content hash
    hasher = hashlib.sha256()
    hasher.update((title + description).encode("utf-8"))
    cache_key = f"summary:{hasher.hexdigest()}"

    # Check Cache
    cached = await get_cache(cache_key)
    if cached:
        logger.info("Summary retrieved from cache.")
        return cached

    # 1. Try Gemini API
    if has_valid_gemini_key():
        try:
            logger.info("Calling Gemini API for summary...")
            summary = await call_gemini_api(title, description)
            await set_cache(cache_key, summary, 86400) # cache for 24h
            return summary
        except Exception as e:
            logger.warning(f"Gemini API call failed (falling back): {e}")

    # 2. Try Anthropic API
    if anthropic_client is not None:
        try:
            logger.info("Calling Anthropic API for summary...")
            prompt = (
                f"Summarise the following software issue (title and description) into a single concise paragraph (2-3 sentences max). "
                f"Focus on what is broken and what needs to be fixed. Avoid conversational filler.\n\n"
                f"Title: {title}\n"
                f"Description: {description}"
            )
            
            message = await anthropic_client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=150,
                temperature=0.2,
                system="You are a technical coordinator. Summarise the issue title and description in 2-3 sentences.",
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            summary = message.content[0].text.strip()
            await set_cache(cache_key, summary, 86400)
            return summary
            
        except Exception as e:
            logger.warning(f"Anthropic API call failed: {e}")

    # 3. Fallback to extracting sentences
    summary = await get_fallback_summary(description)
    await set_cache(cache_key, summary, 86400)
    return summary
