"""
Multi-Factor Authentication (TOTP) for sensitive operations.

Developers MUST enable MFA before they can:
  - Request payouts (withdraw funds)
  - Change their email or password
  - Delete agents
  - Generate new API keys

We use TOTP (Time-based One-Time Password) compatible with:
  - Google Authenticator
  - Authy
  - 1Password
  - Any TOTP-compatible app

The TOTP secret is encrypted at rest using Fernet (AES-128-CBC).
"""
import pyotp
import io
import base64
import qrcode
from cryptography.fernet import Fernet
from app.core.config import settings


def _get_fernet() -> Fernet:
    """
    Derive a Fernet key from the application SECRET_KEY.
    In production, use a dedicated MFA_ENCRYPTION_KEY separate from JWT secret.
    """
    # Fernet requires a 32-byte base64-encoded key; derive from SECRET_KEY
    import hashlib
    key_bytes = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    fernet_key = base64.urlsafe_b64encode(key_bytes)
    return Fernet(fernet_key)


def generate_totp_secret() -> str:
    """Generate a new TOTP secret (base32 encoded, 160 bits)."""
    return pyotp.random_base32()


def encrypt_totp_secret(secret: str) -> str:
    """Encrypt the TOTP secret for database storage."""
    fernet = _get_fernet()
    return fernet.encrypt(secret.encode()).decode()


def decrypt_totp_secret(encrypted: str) -> str:
    """Decrypt the TOTP secret from database storage."""
    fernet = _get_fernet()
    return fernet.decrypt(encrypted.encode()).decode()


def verify_totp_code(encrypted_secret: str, code: str) -> bool:
    """
    Verify a TOTP code against the developer's encrypted secret.
    We allow a window of 1 (30 seconds before/after) to account for clock drift.
    """
    secret = decrypt_totp_secret(encrypted_secret)
    totp = pyotp.TOTP(secret)
    return totp.verify(code, valid_window=1)


def generate_provisioning_uri(secret: str, email: str) -> str:
    """
    Generate the otpauth:// URI for QR code scanning.
    This is what Google Authenticator reads from the QR code.
    """
    totp = pyotp.TOTP(secret)
    return totp.provisioning_uri(name=email, issuer_name="AgentAffiliate")


def generate_qr_code_base64(provisioning_uri: str) -> str:
    """
    Generate a QR code image as a base64-encoded PNG string.
    The developer scans this with their authenticator app.
    """
    img = qrcode.make(provisioning_uri)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return base64.b64encode(buffer.read()).decode("utf-8")
