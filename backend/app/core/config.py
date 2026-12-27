from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    # for the auth
    access_token_expire_minutes: int = 30
    jwt_algorithm: str = "HS256"

    app_name: str = "GetLeads"
    app_env: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    database_url: str = "sqlite:///./getleads.db"

    apify_api_token: str = ""
    deepseek_api_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    openai_api_key: str = ""
    ai_base_url: str = "https://api.deepseek.com"
    ai_model: str = "deepseek-chat"

    secret_key: str = "change-me-in-production"

    def configured_keys(self) -> dict[str, bool]:
        """Return whether each external API key is configured (never the secret itself)."""
        return {
            "apify": bool(self.apify_api_token.strip()),
            "deepseek": bool(self.deepseek_api_key.strip()),
            "openai": bool(self.openai_api_key.strip()),
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
