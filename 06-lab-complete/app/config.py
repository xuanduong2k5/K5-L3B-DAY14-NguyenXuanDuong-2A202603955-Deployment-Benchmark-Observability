"""Environment-backed application settings."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Settings:
    port: int
    environment: str
    agent_api_key: str
    redis_url: str
    rate_limit_per_minute: int
    daily_budget_usd: float
    budget_window: str


_daily_budget = os.getenv("DAILY_BUDGET_USD")
_monthly_budget = os.getenv("MONTHLY_BUDGET_USD")

settings = Settings(
    port=int(os.getenv("PORT", "8000")),
    environment=os.getenv("ENVIRONMENT", "development"),
    agent_api_key=os.getenv("AGENT_API_KEY", ""),
    redis_url=os.getenv("REDIS_URL") or "redis://localhost:6379/0",
    rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MINUTE", "10")),
    daily_budget_usd=float(_daily_budget or _monthly_budget or "1.0"),
    budget_window="daily" if _daily_budget else "monthly" if _monthly_budget else "daily",
)

if settings.port < 1 or settings.port > 65535:
    raise ValueError("PORT must be between 1 and 65535")
if settings.rate_limit_per_minute < 1:
    raise ValueError("RATE_LIMIT_PER_MINUTE must be at least 1")
if settings.daily_budget_usd < 0:
    raise ValueError("The configured budget cannot be negative")
