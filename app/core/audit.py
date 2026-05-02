"""
Audit Logging System.

Every sensitive action on the platform is recorded in an immutable audit log.
This includes:
  - Login / signup events
  - API key creation / revocation
  - Payout requests
  - Agent creation / deletion / status changes
  - MFA enable/disable
  - Marketplace purchases
  - Webhook conversion events
  - Failed authentication attempts

The audit log is critical for:
  1. Fraud investigation (tracing who did what and when)
  2. Regulatory compliance (financial transactions)
  3. Incident response (detecting breach patterns)
  4. Dispute resolution (developer claims they didn't authorize a payout)
"""
from enum import Enum
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.audit_log import AuditLog


class AuditAction(str, Enum):
    # Authentication
    LOGIN_SUCCESS = "login_success"
    LOGIN_FAILED = "login_failed"
    SIGNUP = "signup"
    TOKEN_REFRESH = "token_refresh"

    # MFA
    MFA_ENABLED = "mfa_enabled"
    MFA_DISABLED = "mfa_disabled"
    MFA_VERIFIED = "mfa_verified"
    MFA_FAILED = "mfa_failed"

    # API Keys
    API_KEY_CREATED = "api_key_created"
    API_KEY_REVOKED = "api_key_revoked"

    # Agents
    AGENT_CREATED = "agent_created"
    AGENT_DELETED = "agent_deleted"
    AGENT_PAUSED = "agent_paused"
    AGENT_ACTIVATED = "agent_activated"
    AGENT_BUDGET_SET = "agent_budget_set"

    # Financial
    PAYOUT_REQUESTED = "payout_requested"
    PAYOUT_PROCESSED = "payout_processed"
    PAYOUT_FAILED = "payout_failed"
    WALLET_CREDITED = "wallet_credited"

    # Marketplace
    PURCHASE_COMPLETED = "purchase_completed"
    PURCHASE_FAILED = "purchase_failed"
    PURCHASE_BY_AGENT = "purchase_by_agent"

    # Conversions
    CONVERSION_RECEIVED = "conversion_received"
    CONVERSION_FRAUD_FLAGGED = "conversion_fraud_flagged"
    CONVERSION_CONFIRMED = "conversion_confirmed"

    # Security
    UNAUTHORIZED_ACCESS = "unauthorized_access"
    RATE_LIMIT_HIT = "rate_limit_hit"
    WEBHOOK_SIGNATURE_INVALID = "webhook_signature_invalid"
    IP_BLOCKED = "ip_blocked"
    SUSPICIOUS_ACTIVITY = "suspicious_activity"


async def log_audit(
    db: AsyncSession,
    action: AuditAction,
    actor_id: str | None = None,
    actor_type: str = "developer",  # developer, agent, system, webhook
    resource_type: str | None = None,
    resource_id: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    details: dict | None = None,
    severity: str = "info"  # info, warning, critical
):
    """
    Record an audit event. This function never raises - audit logging
    should never break the main business logic.
    """
    try:
        log_entry = AuditLog(
            action=action.value,
            actor_id=actor_id,
            actor_type=actor_type,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            user_agent=user_agent,
            details=details or {},
            severity=severity,
            timestamp=datetime.now(timezone.utc)
        )
        db.add(log_entry)
        # We don't commit here - the caller's commit will include this
    except Exception:
        # Never let audit logging crash the application
        pass
