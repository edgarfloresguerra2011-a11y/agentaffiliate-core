"""
Offer / Affiliate Program Model.

Represents an advertiser's affiliate program with configurable commission rates.
This replaces the hardcoded 12% payout percentage.

Example:
    Shopify Partners → advertiser pays us 20%, we keep 8%, developer gets 12%
    Bitdefender      → advertiser pays us 30%, we keep 10%, developer gets 20%
"""
import uuid
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base


class Offer(Base):
    __tablename__ = "offers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    campaign_id = Column(UUID(as_uuid=True), ForeignKey("campaigns.id"), nullable=False, index=True)

    # What the advertiser pays us (gross commission)
    advertiser_commission_pct = Column(Float, nullable=False)  # e.g., 0.20 = 20%

    # What we keep (our spread / platform fee)
    platform_fee_pct = Column(Float, nullable=False, default=0.08)  # e.g., 0.08 = 8%

    # What the developer receives = advertiser_commission_pct - platform_fee_pct
    # This is computed at payout time, but we also store a cache for display
    developer_payout_pct = Column(Float, nullable=False)  # e.g., 0.12 = 12%

    # Offer metadata
    name = Column(String, nullable=False)  # "Shopify Partners — Standard"
    description = Column(String, nullable=True)
    landing_url = Column(String, nullable=False)  # the actual URL to redirect users to
    active = Column(Boolean, default=True)

    # Minimum payout thresholds
    min_payout_cents = Column(Integer, default=1000)  # $10 minimum

    # Hold period before payout (in days)
    hold_days = Column(Integer, default=30)  # 30-day reversal window

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
