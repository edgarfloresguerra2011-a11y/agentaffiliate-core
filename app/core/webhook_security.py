"""
HMAC Webhook Signature Verification.

Every advertiser that sends conversion data to our webhook must sign
the request body with a shared secret (configured per-campaign).
We verify the signature using HMAC-SHA256 in constant-time to prevent:
  1. Spoofed conversions (someone faking a sale to steal commissions)
  2. Replay attacks (re-sending a captured legitimate request)
  3. Tampered payloads (modifying the conversion amount mid-flight)

The signature must be sent in the `X-Webhook-Signature` header.
We also require a `X-Webhook-Timestamp` header to prevent replay attacks
older than 5 minutes.
"""
import hmac
import hashlib
import time
from fastapi import HTTPException, Request

# Maximum age of a webhook request (5 minutes)
MAX_WEBHOOK_AGE_SECONDS = 300


def compute_signature(payload: bytes, secret: str, timestamp: str) -> str:
    """
    Compute HMAC-SHA256 signature over timestamp + payload.
    Including the timestamp in the signed content prevents replay attacks.
    """
    signed_content = f"{timestamp}.".encode("utf-8") + payload
    return hmac.new(
        secret.encode("utf-8"),
        signed_content,
        hashlib.sha256
    ).hexdigest()


def verify_webhook_signature(
    payload: bytes,
    signature: str,
    timestamp: str,
    secret: str
) -> bool:
    """
    Verify an incoming webhook signature.
    Returns True if valid, raises HTTPException if not.
    """
    # 1. Check timestamp freshness (anti-replay)
    try:
        webhook_time = int(timestamp)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=401,
            detail="Invalid webhook timestamp format"
        )

    current_time = int(time.time())
    if abs(current_time - webhook_time) > MAX_WEBHOOK_AGE_SECONDS:
        raise HTTPException(
            status_code=401,
            detail="Webhook timestamp expired - possible replay attack"
        )

    # 2. Compute expected signature
    expected = compute_signature(payload, secret, timestamp)

    # 3. Constant-time comparison (prevents timing attacks)
    if not hmac.compare_digest(expected, signature):
        raise HTTPException(
            status_code=401,
            detail="Invalid webhook signature - unauthorized source"
        )

    return True


async def extract_and_verify_webhook(request: Request, secret: str) -> bytes:
    """
    Convenience function to extract body, headers and verify in one call.
    Returns the raw body bytes if verification passes.
    """
    body = await request.body()
    signature = request.headers.get("X-Webhook-Signature", "")
    timestamp = request.headers.get("X-Webhook-Timestamp", "")

    if not signature or not timestamp:
        raise HTTPException(
            status_code=401,
            detail="Missing webhook signature or timestamp headers"
        )

    verify_webhook_signature(body, signature, timestamp, secret)
    return body
