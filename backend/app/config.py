from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"

    apify_api_token: str = ""
    # ICP people discovery (no cookies)
    apify_linkedin_search_actor: str = "harvestapi/linkedin-profile-search"
    # Optional URL enrichment
    apify_linkedin_profile_actor: str = "harvestapi/linkedin-profile-scraper"
    # Short = cheaper search page results; Full = detailed profiles
    apify_profile_scraper_mode: str = "Short"
    apify_default_max_items: int = 20

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
