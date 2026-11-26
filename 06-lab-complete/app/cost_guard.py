"""
Cost guard (tiêu chí 8).

Yêu cầu:
  • Cộng dồn chi phí LLM (tính theo token) vào Redis
  • Tổng chi phí vượt DAILY_BUDGET_USD (hoặc MONTHLY_BUDGET_USD) → HTTP 402
"""

# Giá USD / 1K tokens (tham khảo gpt-4o-mini)
PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006

from datetime import datetime, timezone

from fastapi import HTTPException
from redis.exceptions import RedisError

from app.config import settings
from app.redis_client import r

_RECORD_COST = """
local total = redis.call('INCRBYFLOAT', KEYS[1], ARGV[1])
redis.call('EXPIRE', KEYS[1], ARGV[2])
return total
"""


def _budget_key() -> tuple[str, int]:
    now = datetime.now(timezone.utc)
    if settings.budget_window == "monthly":
        return f"agent:cost:monthly:{now:%Y-%m}", 32 * 24 * 60 * 60
    return f"agent:cost:daily:{now:%Y-%m-%d}", 2 * 24 * 60 * 60


def check_budget() -> None:
    """Gọi TRƯỚC khi gọi LLM. Hết budget → raise HTTPException(status_code=402)."""
    key, _ = _budget_key()
    try:
        spent = float(r.get(key) or 0)
    except RedisError as exc:
        raise HTTPException(
            status_code=503,
            detail="Cost tracking service unavailable",
        ) from exc
    if spent >= settings.daily_budget_usd:
        raise HTTPException(status_code=402, detail="Configured budget exhausted")


def record_cost(input_tokens: int, output_tokens: int) -> float:
    """Gọi SAU khi gọi LLM. Cộng chi phí của request vào tổng, trả về chi phí request."""
    cost = (
        max(0, input_tokens) * PRICE_INPUT_PER_1K
        + max(0, output_tokens) * PRICE_OUTPUT_PER_1K
    ) / 1000
    key, ttl_seconds = _budget_key()
    try:
        r.eval(_RECORD_COST, 1, key, format(cost, ".12f"), ttl_seconds)
    except RedisError as exc:
        raise HTTPException(
            status_code=503,
            detail="Cost tracking service unavailable",
        ) from exc
    return cost
