"""
Click Tracking Model.

Stores individual click events from our redirect endpoint,
providing our own timestamp for antifraud delta calculations.
The click_timestamp in Conversion should come from HERE, not from the advertiser.
"""
import uuid
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base


class Click(Base):
    __tablename__ = "clicks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    link_id = Column(UUID(as_uuid=True), ForeignKey("affiliate_links.id"), nullable=False, index=True)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=True)

    # OUR timestamp — this is what matters for antifraud
    clicked_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Client metadata for fraud analysis
    ip_address = Column(String, nullable=True)
    user_agent = Column(String, nullable=True)
    referer = Column(String, nullable=True)

    # Fingerprint for dedup (hash of ip + user_agent + link_id)
    fingerprint = Column(String, nullable=True, index=True)
