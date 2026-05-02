"""
API Key database model.

Each developer can have multiple API keys. Each key is:
  - Scoped to specific permissions (read-only, purchase, full)
  - Bound to a specific agent (optional, for agent-level isolation)
  - Stored as a SHA-256 hash (the raw key is never stored)
  - Revocable at any time
  - Expirable (optional TTL)
  - Rate-limited independently
"""
import uuid
from sqlalchemy import Column, String, Boolean, Integer, DateTime, ForeignKey, JSON, func
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base


class APIKey(Base):
    __tablename__ = "api_keys"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    developer_id = Column(UUID(as_uuid=True), ForeignKey("developers.id"), nullable=False)

    # The SHA-256 hash of the actual key - raw key is NEVER stored
    key_hash = Column(String, unique=True, index=True, nullable=False)

    # Human-readable prefix for identification (e.g., "aa_live_3f8a...")
    key_prefix = Column(String, nullable=False)

    # Descriptive name set by the developer
    name = Column(String, nullable=False, default="Default Key")

    # Optional: bind this key to a specific agent
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=True)

    # Permissions scope
    scopes = Column(JSON, default=["read"])
    # Possible scopes: read, create_agent, create_link, purchase, webhook, admin

    # Security controls
    is_active = Column(Boolean, default=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)  # null = never expires

    # IP whitelist (optional, JSON array of allowed IPs)
    allowed_ips = Column(JSON, default=[])

    # Usage tracking
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    last_used_ip = Column(String, nullable=True)
    total_requests = Column(Integer, default=0)

    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    revoked_at = Column(DateTime(timezone=True), nullable=True)
