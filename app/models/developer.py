import uuid
from sqlalchemy import Column, String, Boolean, Numeric, DateTime, Integer, func
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base


class Developer(Base):
    __tablename__ = "developers"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    legal_name = Column(String)
    is_company = Column(Boolean, default=False)
    ein = Column(String, nullable=True)
    wallet_balance_cents = Column(Numeric(12, 2), default=0)
    stripe_customer_id = Column(String, nullable=True)

    # MFA fields
    mfa_enabled = Column(Boolean, default=False)
    mfa_secret_encrypted = Column(String, nullable=True)  # Fernet-encrypted TOTP secret
    mfa_backup_codes = Column(String, nullable=True)  # encrypted backup codes

    # Security tracking
    failed_login_attempts = Column(Integer, default=0)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    last_login_ip = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
