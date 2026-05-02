"""
Rate Limiting via Redis.

Protects against:
  1. Brute-force attacks on login/signup
  2. API abuse (agent making too many requests)
  3. DDoS on conversion webhooks
  4. Credential stuffing

Each endpoint can have its own rate limit configuration.
We use a sliding window algorithm stored in Redis.
"""
import redis.asyncio as aioredis
from fastapi import HTTPException, Request
from app.core.config import settings

# Rate limit configurations (requests per window)
RATE_LIMITS = {
    "login": {"max_requests": 5, "window_seconds": 300},      # 5 per 5 min
    "signup": {"max_requests": 3, "window_seconds": 3600},     # 3 per hour
    "api_key": {"max_requests": 10, "window_seconds": 3600},   # 10 per hour
    "webhook": {"max_requests": 100, "window_seconds": 60},    # 100 per minute
    "payout": {"max_requests": 3, "window_seconds": 3600},     # 3 per hour
    "purchase": {"max_requests": 20, "window_seconds": 3600},  # 20 per hour
    "default": {"max_requests": 60, "window_seconds": 60},     # 60 per minute
}

_redis_client = None


async def get_redis():
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis_client


async def check_rate_limit(
    identifier: str,
    action: str = "default",
    request: Request | None = None
) -> bool:
    """
    Check if the identifier (IP, user_id, or api_key) has exceeded
    the rate limit for the given action.
    
    Returns True if allowed, raises HTTPException(429) if exceeded.
    """
    config = RATE_LIMITS.get(action, RATE_LIMITS["default"])
    max_requests = config["max_requests"]
    window = config["window_seconds"]

    redis_client = await get_redis()
    key = f"rate_limit:{action}:{identifier}"

    try:
        current = await redis_client.get(key)
        if current is not None and int(current) >= max_requests:
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded for {action}. "
                       f"Max {max_requests} requests per {window}s. "
                       f"Try again later.",
                headers={"Retry-After": str(window)}
            )

        pipe = redis_client.pipeline()
        pipe.incr(key)
        pipe.expire(key, window)
        await pipe.execute()

    except HTTPException:
        raise
    except Exception:
        # If Redis is down, allow the request (fail open for availability)
        pass

    return True


async def block_ip(ip_address: str, duration_seconds: int = 3600):
    """
    Temporarily block an IP address (e.g., after repeated failed logins).
    """
    redis_client = await get_redis()
    key = f"blocked_ip:{ip_address}"
    await redis_client.set(key, "1", ex=duration_seconds)


async def is_ip_blocked(ip_address: str) -> bool:
    """Check if an IP is currently blocked."""
    redis_client = await get_redis()
    key = f"blocked_ip:{ip_address}"
    return await redis_client.exists(key) > 0
