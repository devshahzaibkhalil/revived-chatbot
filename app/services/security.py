"""
Password hashing (Argon2id) and MFA (TOTP) helpers.
Blueprint reference: Doc 1 sections 20 (password security) and 21 (mandatory 2FA).
"""
import json
import secrets
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError

_ph = PasswordHasher(
    time_cost=3,        # iterations
    memory_cost=65536,  # 64 MB
    parallelism=4,
    hash_len=32,
    salt_len=16,
)

# Minimal blocklist stub — in production, check against a real breached-password
# corpus (e.g. Have I Been Pwned k-anonymity API) and reject company-name variants.
COMMON_PASSWORD_SNIPPETS = {
    "password", "letmein", "qwerty", "123456", "iloveyou",
    "revivedwindowsanddoors", "revivedwindowsanddoor",
}


def validate_password_policy(password: str) -> tuple[bool, str | None]:
    """NIST-aligned: length-focused, no forced composition rules."""
    if len(password) < 15:
        return False, "Password must be at least 15 characters long."
    if len(password) > 128:
        return False, "Password must be 128 characters or fewer."

    lowered = password.lower().replace(" ", "")
    for snippet in COMMON_PASSWORD_SNIPPETS:
        if snippet in lowered:
            return False, "This password is too common or too easy to guess. Please choose another."

    return True, None


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _ph.check_needs_rehash(password_hash)


# --- MFA (TOTP) -------------------------------------------------------------

def generate_totp_secret() -> str:
    return pyotp.random_base32()


def totp_provisioning_uri(secret: str, email: str, issuer: str = "Revived Windows and Doors") -> str:
    return pyotp.totp.TOTP(secret).provisioning_uri(name=email, issuer_name=issuer)


def verify_totp(secret: str, code: str) -> bool:
    totp = pyotp.TOTP(secret)
    return totp.verify(code, valid_window=1)


def generate_recovery_codes(count: int = 10) -> list[str]:
    return [secrets.token_hex(5) for _ in range(count)]


def hash_recovery_codes(codes: list[str]) -> str:
    return json.dumps([hash_password(c) for c in codes])


def verify_recovery_code(code: str, hashed_codes_json: str) -> bool:
    hashed_list = json.loads(hashed_codes_json or "[]")
    return any(verify_password(code, h) for h in hashed_list)


def consume_recovery_code(code: str, hashed_codes_json: str) -> tuple[bool, str]:
    """Verify and permanently remove a one-time MFA recovery code."""
    try:
        hashed_list = json.loads(hashed_codes_json or "[]")
    except (TypeError, ValueError, json.JSONDecodeError):
        return False, hashed_codes_json or "[]"
    for index, password_hash in enumerate(hashed_list):
        if verify_password((code or "").strip().lower(), password_hash):
            remaining = hashed_list[:index] + hashed_list[index + 1:]
            return True, json.dumps(remaining)
    return False, json.dumps(hashed_list)
