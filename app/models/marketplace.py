import uuid
from sqlalchemy import Column, String, Integer, Boolean, DateTime, ForeignKey, Numeric, JSON
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base

class MarketplaceProduct(Base):
    __tablename__ = "marketplace_products"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vendor_id = Column(UUID(as_uuid=True), ForeignKey("developers.id"), nullable=True)  # null = AliceLabs
    name = Column(String, index=True)
    product_type = Column(String)  # skill, mcp_server, leads, credits, vps
    description = Column(String)
    price_cents = Column(Integer, default=0)
    recurring_price_cents = Column(Integer, nullable=True)
    delivery_config = Column(JSON, default={})
    active = Column(Boolean, default=True)

class MarketplaceOrder(Base):
    __tablename__ = "marketplace_orders"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    developer_id = Column(UUID(as_uuid=True), ForeignKey("developers.id"))
    product_id = Column(UUID(as_uuid=True), ForeignKey("marketplace_products.id"))
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=True)
    total_cents = Column(Integer)
    status = Column(String, default="pending")
    payment_method = Column(String)  # stripe or internal_balance
    purchased_at = Column(DateTime(timezone=True), server_default=func.now())

class MarketplaceLicense(Base):
    __tablename__ = "marketplace_licenses"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id = Column(UUID(as_uuid=True), ForeignKey("marketplace_orders.id"))
    developer_id = Column(UUID(as_uuid=True), ForeignKey("developers.id"))
    product_id = Column(UUID(as_uuid=True), ForeignKey("marketplace_products.id"))
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=True)
    license_key = Column(String, unique=True, default=uuid.uuid4)
    status = Column(String, default="active")
    expires_at = Column(DateTime(timezone=True), nullable=True)
    usage_limits = Column(JSON, default={})
    current_usage = Column(JSON, default={})
