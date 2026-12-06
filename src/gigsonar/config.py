"""GigSonar configuration via environment variables / .env file."""
from __future__ import annotations

from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GIGSONAR_", env_file=".env", extra="ignore")

    # Core
    host: str = "127.0.0.1"
    port: int = 8000
    db_path: str = "gigsonar.db"
    base_url: str = "http://127.0.0.1:8000"

    # Scoring / alerts
    hot_threshold: int = 70          # >= this sends an instant alert
    medium_threshold: int = 50       # shown on the board but not alerted
    sweep_interval_minutes: int = 2  # how often sources are checked
    quiet_hours_start: int | None = None  # e.g. 23 -> no alerts 23:00-07:00
    quiet_hours_end: int | None = None
    max_alerts_per_hour: int = 10
    digest_window_minutes: int = 0   # 0 = send instantly

    @field_validator("quiet_hours_start", "quiet_hours_end", mode="before")
    @classmethod
    def _blank_is_none(cls, v):
        return None if isinstance(v, str) and not v.strip() else v

    # Sources (on/off)
    source_freelancer_enabled: bool = True
    source_hackernews_enabled: bool = True
    source_rss_enabled: bool = True
    source_reddit_enabled: bool = False  # optional adapter, OFF by default
    rss_feeds: str = ""  # comma-separated extra feed URLs
    freelancer_queries: str = "telegram bot,discord bot,scraper,automation,fastapi,python script"

    # Reddit (optional; needs your own OAuth app + commercial terms review)
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "gigsonar/1.0"
    reddit_subreddits: str = "forhire,DoItForMe,slavelabour"

    # Alert channels (secrets come from your own .env, never committed)
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    discord_webhook_url: str = ""

    @property
    def telegram_configured(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)

    @property
    def discord_configured(self) -> bool:
        return bool(self.discord_webhook_url)


def load_settings(base: Path | None = None) -> Settings:
    if base and (base / ".env").exists():
        return Settings(_env_file=base / ".env")
    return Settings()
