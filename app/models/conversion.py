import uuid
from sqlalchemy import Column, String, Integer, Numeric, DateTime, ForeignKey, Boolean, func
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base

class Conversion(Base):
    __tablename__ = "conversions"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    link_id = Column(UUID(as_uuid=True), ForeignKey("affiliate_links.id"))
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"))
    advertiser_event_id = Column(String, unique=True)  # provided by webhook
    amount_cents = Column(Integer)  # commission amount from advertiser
    status = Column(String, default="pending")  # pending, confirmed, paid_to_developer, reversed
    click_timestamp = Column(DateTime(timezone=True), nullable=True)
    conversion_timestamp = Column(DateTime(timezone=True), server_default=func.now())
    payout_amount_cents = Column(Integer, nullable=True)  # what we pay developer
    paid_to_developer = Column(Boolean, default=False)
    advertiser_paid_us = Column(Boolean, default=False)
    fraud_flagged = Column(Boolean, default=False)
