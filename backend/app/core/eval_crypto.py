
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


def _get_fernet() -> Fernet:
    key = settings.EVAL_ENCRYPTION_KEY

    if not key:
        raise RuntimeError(
            "EVAL_ENCRYPTION_KEY is not configured."
        )

    try:
        return Fernet(key.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise RuntimeError(
            "EVAL_ENCRYPTION_KEY is invalid."
        ) from exc


def encrypt_tms_api_key(api_key: str) -> str:
    if not api_key or not api_key.strip():
        raise ValueError("TMS API key cannot be empty.")

    encrypted = _get_fernet().encrypt(
        api_key.encode("utf-8")
    )

    return encrypted.decode("utf-8")


def decrypt_tms_api_key(encrypted_key: str) -> str:
    try:
        decrypted = _get_fernet().decrypt(
            encrypted_key.encode("utf-8")
        )
        return decrypted.decode("utf-8")
    except (InvalidToken, ValueError, TypeError) as exc:
        raise ValueError(
            "Unable to decrypt evaluation TMS credentials."
        ) from exc
