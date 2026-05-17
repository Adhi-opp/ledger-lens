from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LEDGERLENS_", env_file=".env")

    env: str = "local"
    database_url: str = "postgresql+psycopg://ledgerlens:ledgerlens@localhost:5432/ledgerlens"
    recon_time_window_seconds: int = Field(default=5, gt=0)
    recon_price_tolerance_pct: float = Field(default=0.0002, gt=0)
    concentration_limit_pct: float = Field(default=0.15, gt=0, lt=1)
    stale_valuation_hours: int = Field(default=24, gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()
