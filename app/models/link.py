import uuid
from sqlalchemy import Column, String, ForeignKey, DateTime, func, Integer
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base

class AffiliateLink(Base):
    __tablename__ = "affiliate_links"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"))
    campaign_id = Column(UUID(as_uuid=True), ForeignKey("campaigns.id"))
    unique_code = Column(String, unique=True, index=True)  # short code for link
    clicks = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
