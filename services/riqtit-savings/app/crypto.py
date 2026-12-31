"""AES-256-GCM secret encryption + HKDF-derived JWT key (spec §2.1)."""
import base64
import hashlib
import hmac

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .config import get_settings


def _master_key() -> bytes:
    raw = get_settings().master_encryption_key
    if not raw:
        raise RuntimeError("MASTER_ENCRYPTION_KEY is not configured")
    try:
        key = base64.b64decode(raw)
    except Exception as e:  # noqa: BLE001
        raise RuntimeError("MASTER_ENCRYPTION_KEY must be base64") from e
    if len(key) != 32:
        raise RuntimeError("MASTER_ENCRYPTION_KEY must decode to 32 bytes")
    return key


def hkdf(info: bytes, length: int = 32) -> bytes:
    """RFC 5869 HKDF over the master key (single-block expand)."""
    key = _master_key()
    prk = hmac.new(b"\x00" * 32, key, hashlib.sha256).digest()
    return hmac.new(prk, info + b"\x01", hashlib.sha256).digest()[:length]


def jwt_signing_key() -> bytes:
    return hkdf(b"riqtit-savings-jwt-v1")


def encrypt_secret(plaintext: str) -> str:
    """AES-256-GCM; output 'v1:<nonce_b64>:<ciphertext_b64>'."""
    import os

    nonce = os.urandom(12)
    ct = AESGCM(_master_key()).encrypt(nonce, plaintext.encode(), None)
    return f"v1:{base64.b64encode(nonce).decode()}:{base64.b64encode(ct).decode()}"


def decrypt_secret(payload: str) -> str:
    version, nonce_b64, ct_b64 = payload.split(":", 2)
    if version != "v1":
        raise ValueError("unsupported secret payload version")
    nonce = base64.b64decode(nonce_b64)
    ct = base64.b64decode(ct_b64)
    return AESGCM(_master_key()).decrypt(nonce, ct, None).decode()


def hash_signature(value: str, salt: str = "riqtit-savings-v1") -> str:
    """Salted SHA-256 — used for Ghana Card hashes (never store plaintext)."""
    return hashlib.sha256(f"{salt}:{value}".encode()).hexdigest()
