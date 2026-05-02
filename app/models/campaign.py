"""
Campaign model — now with landing_url for redirect support.
"""
import uuid
from sqlalchemy import Column, String, Integer, ForeignKey, DateTime, func, Boolean
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base

class Campaign(Base):
    __tablename__ = "campaigns"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    advertiser_name = Column(String, index=True)
    product_name = Column(String)
    commission_percent = Column(Integer)  # e.g., 20 — display-only, actual rate is in Offer
    description = Column(String)
    landing_url = Column(String, nullable=True)  # fallback landing URL
    active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
