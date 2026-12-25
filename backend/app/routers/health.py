from fastapi import APIRouter

from app.config import get_settings
from app.models.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        deepseek_configured=bool(settings.deepseek_api_key)
        and not settings.deepseek_api_key.startswith("sk-your"),
        apify_configured=bool(settings.apify_api_token)
        and not settings.apify_api_token.startswith("apify_api_your"),
    )


@router.get("/health/apify")
def health_apify() -> dict:
    """Show configured Apify actors (no secrets)."""
    settings = get_settings()
    return {
        "configured": bool(settings.apify_api_token)
        and not settings.apify_api_token.startswith("apify_api_your"),
        "search_actor": settings.apify_linkedin_search_actor,
        "profile_actor": settings.apify_linkedin_profile_actor,
        "profile_scraper_mode": settings.apify_profile_scraper_mode,
        "default_max_items": settings.apify_default_max_items,
    }
