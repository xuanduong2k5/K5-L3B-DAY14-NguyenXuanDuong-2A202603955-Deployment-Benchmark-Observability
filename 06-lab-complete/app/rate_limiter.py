"""
Rate limiting (tiêu chí 7).

Yêu cầu:
  • Mỗi API key tối đa RATE_LIMIT_PER_MINUTE request trong 60 giây (sliding window)
  • Vượt giới hạn → HTTP 429, nên kèm header Retry-After
  • State lưu trong Redis để mọi worker / instance dùng chung và vẫn còn sau khi
    restart agent (script chấm sẽ restart agent để kiểm tra)
"""

import hashlib
import math
import secrets
import time

from fastapi import HTTPException
from redis.exceptions import RedisError

from app.config import settings
from app.redis_client import r

_WINDOW_MS = 60_000
_SLIDING_WINDOW = """
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', ARGV[1] - ARGV[2])
local count = redis.call('ZCARD', KEYS[1])
if count >= tonumber(ARGV[3]) then
    local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
    local retry_ms = tonumber(oldest[2]) + tonumber(ARGV[2]) - tonumber(ARGV[1])
    return {0, math.max(1, retry_ms)}
end
redis.call('ZADD', KEYS[1], ARGV[1], ARGV[4])
redis.call('PEXPIRE', KEYS[1], ARGV[2])
return {1, 0}
"""


def check_rate_limit(key: str) -> None:
    now_ms = time.time_ns() // 1_000_000
    key_digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    redis_key = f"agent:rate-limit:{key_digest}"
    try:
        allowed, retry_ms = r.eval(
            _SLIDING_WINDOW,
            1,
            redis_key,
            now_ms,
            _WINDOW_MS,
            settings.rate_limit_per_minute,
            secrets.token_urlsafe(18),
        )
    except RedisError as exc:
        raise HTTPException(
            status_code=503,
            detail="Rate limiting service unavailable",
        ) from exc

    if not allowed:
        retry_after = max(1, math.ceil(int(retry_ms) / 1000))
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(retry_after)},
        )
