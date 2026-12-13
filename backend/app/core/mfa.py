"""TOTP codes, encrypted secrets and recovery codes.

TOTP follows RFC 6238: SHA-1, 6 digits, 30 second steps. The shared
secret is stored encrypted with Fernet. Recovery codes are stored as
SHA-256 hashes, because they are random and never need to be read back.
"""

import base64
import hashlib
import hmac
import secrets
import struct
from datetime import UTC, datetime
from functools import lru_cache
from urllib.parse import quote, urlencode

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

TOTP_DIGITS = 6
TOTP_STEP_SECONDS = 30
TOTP_WINDOW = 1

# No 0, 1, i, l, o: the codes are read and typed by people.
RECOVERY_ALPHABET = "23456789abcdefghjkmnpqrstuvwxyz"
RECOVERY_CODE_LENGTH = 10


# --- Encrypted secrets -------------------------------------------------


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    return Fernet(settings.MFA_SECRET_ENCRYPTION_KEY)


def encrypt_secret(plain_secret: str) -> str:
    """Encrypt a TOTP secret for storage."""
    return _fernet().encrypt(plain_secret.encode("utf-8")).decode("utf-8")


def decrypt_secret(encrypted_secret: str) -> str:
    """Decrypt a stored TOTP secret."""
    try:
        return _fernet().decrypt(encrypted_secret.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("The MFA secret cannot be decrypted.") from exc


# --- TOTP --------------------------------------------------------------


def generate_totp_secret() -> str:
    """Create a new random base32 TOTP secret."""
    raw = secrets.token_bytes(20)
    return base64.b32encode(raw).decode("ascii").rstrip("=")


def _decode_secret(secret: str) -> bytes:
    padded = secret.strip().upper()
    padded += "=" * (-len(padded) % 8)
    return base64.b32decode(padded, casefold=True)


def totp_code(secret: str, counter: int) -> str:
    """Return the TOTP code for one time step."""
    digest = hmac.new(
        _decode_secret(secret),
        struct.pack(">Q", counter),
        hashlib.sha1,
    ).digest()

    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF

    return f"{value % 10**TOTP_DIGITS:0{TOTP_DIGITS}d}"


def current_totp(secret: str, at: datetime | None = None) -> str:
    """Return the TOTP code for a moment in time. Used by tests."""
    moment = at or datetime.now(UTC)
    return totp_code(secret, int(moment.timestamp()) // TOTP_STEP_SECONDS)


def verify_totp(
    secret: str,
    code: str,
    at: datetime | None = None,
    window: int = TOTP_WINDOW,
) -> bool:
    """Check a TOTP code, allowing a small clock drift."""
    candidate = code.strip().replace(" ", "")

    if len(candidate) != TOTP_DIGITS or not candidate.isdigit():
        return False

    moment = at or datetime.now(UTC)
    counter = int(moment.timestamp()) // TOTP_STEP_SECONDS

    for offset in range(-window, window + 1):
        if secrets.compare_digest(totp_code(secret, counter + offset), candidate):
            return True

    return False


def build_totp_uri(secret: str, account_name: str, issuer: str) -> str:
    """Build the otpauth URI that authenticator apps read."""
    label = quote(f"{issuer}:{account_name}", safe="")
    params = urlencode(
        {
            "secret": secret,
            "issuer": issuer,
            "algorithm": "SHA1",
            "digits": TOTP_DIGITS,
            "period": TOTP_STEP_SECONDS,
        }
    )
    return f"otpauth://totp/{label}?{params}"


# --- Recovery codes ----------------------------------------------------


def generate_recovery_code() -> str:
    """Create one recovery code, shown as xxxxx-xxxxx."""
    raw = "".join(
        secrets.choice(RECOVERY_ALPHABET) for _ in range(RECOVERY_CODE_LENGTH)
    )
    return f"{raw[:5]}-{raw[5:]}"


def normalize_recovery_code(code: str) -> str:
    """Ignore case, spaces and dashes when a code is checked."""
    return code.strip().lower().replace("-", "").replace(" ", "")


def hash_recovery_code(code: str) -> str:
    """Hash a recovery code for storage."""
    return hashlib.sha256(normalize_recovery_code(code).encode("utf-8")).hexdigest()
