"""
API Key Generation, Hashing & Validation.

API keys are the credentials agents use to authenticate with the platform.
They are generated as a cryptographically secure random string, but we only
store a SHA-256 hash in the database. The raw key is shown to the developer
exactly once at creation time. This means even if the database is breached,
the actual keys are irrecoverable.

Key format: aa_live_{32 hex chars}  (aa = AgentAffiliate)
"""
import secrets
import hashlib
from datetime import datetime, timezone


# Prefix makes keys identifiable in logs without revealing them
KEY_PREFIX = "aa_live_"
KEY_LENGTH = 32  # 128 bits of entropy


def generate_api_key() -> tuple[str, str]:
    """
    Generate a new API key.
    Returns (raw_key, hashed_key).
    The raw_key is shown to the developer ONCE. The hashed_key is stored in DB.
    """
    random_part = secrets.token_hex(KEY_LENGTH)
    raw_key = f"{KEY_PREFIX}{random_part}"
    hashed_key = hash_api_key(raw_key)
    return raw_key, hashed_key


def hash_api_key(raw_key: str) -> str:
    """
    One-way SHA-256 hash of an API key.
    We use a constant-time comparison when verifying to prevent timing attacks.
    """
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def get_key_prefix_for_display(raw_key: str) -> str:
    """
    Returns a safe-to-display prefix of the key (first 12 chars + mask).
    Used in the dashboard so developers can identify their keys.
    Example: aa_live_3f8a...****
    """
    if len(raw_key) < 16:
        return "****"
    return raw_key[:16] + "..." + "****"


def validate_key_format(raw_key: str) -> bool:
    """Sanity check that a key looks like a valid AgentAffiliate API key."""
    return (
        raw_key.startswith(KEY_PREFIX)
        and len(raw_key) == len(KEY_PREFIX) + KEY_LENGTH * 2
        and all(c in "0123456789abcdef" for c in raw_key[len(KEY_PREFIX):])
    )
