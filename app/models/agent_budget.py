"""
Agent Budget model.

Developers set spending limits for each agent to prevent:
  1. A runaway agent from draining the wallet
  2. A compromised API key from making unlimited purchases
  3. Accidental overspending during testing

Budgets are enforced at the API level before any purchase is executed.
"""
import uuid
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base


class AgentBudget(Base):
    __tablename__ = "agent_budgets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), unique=True, nullable=False)
    developer_id = Column(UUID(as_uuid=True), ForeignKey("developers.id"), nullable=False)

    # Spending limits (in cents)
    max_per_transaction_cents = Column(Integer, default=5000)     # $50 default
    max_daily_cents = Column(Integer, default=10000)              # $100/day default
    max_monthly_cents = Column(Integer, default=50000)            # $500/month default

    # Current period spending (reset by Celery tasks)
    spent_today_cents = Column(Integer, default=0)
    spent_this_month_cents = Column(Integer, default=0)

    # Approval settings
    require_approval_above_cents = Column(Integer, default=10000)  # manual approval > $100

    # Timestamps
    daily_reset_at = Column(DateTime(timezone=True), nullable=True)
    monthly_reset_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
