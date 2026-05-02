"""
Immutable Audit Log model.

This table is append-only. Rows should NEVER be updated or deleted.
In production, consider partitioning by month for performance.
"""
import uuid
from sqlalchemy import Column, String, DateTime, JSON, func
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # What happened
    action = Column(String, nullable=False, index=True)
    severity = Column(String, default="info")  # info, warning, critical

    # Who did it
    actor_id = Column(String, nullable=True, index=True)  # developer_id, agent_id, or "system"
    actor_type = Column(String, default="developer")  # developer, agent, system, webhook

    # What was affected
    resource_type = Column(String, nullable=True)  # agent, payout, conversion, api_key, etc.
    resource_id = Column(String, nullable=True)

    # Context
    ip_address = Column(String, nullable=True)
    user_agent = Column(String, nullable=True)
    details = Column(JSON, default={})  # arbitrary metadata

    # When
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), index=True)
