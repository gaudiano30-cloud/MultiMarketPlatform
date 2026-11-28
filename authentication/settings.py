"""Authentication settings, secret key and OTP cipher."""

import base64
import hashlib
import os
import secrets

from config import APP_ENV, AUTH_DB_PATH, AUTH_SECRET_PATH

from cryptography.fernet import Fernet


# Shared paths: no independent instance/ directory is needed.
DB_PATH = AUTH_DB_PATH
SECRET_PATH = AUTH_SECRET_PATH

SESSION_IDLE_SECONDS = (
    30 * 60
)  # idle timeout
SESSION_MAX_SECONDS = (
    8 * 60 * 60
)  # hard limit, even if the user is active
SIGNIN_CHALLENGE_SECONDS = (
    5 * 60
)  # time to enter the OTP after the password
SIGNUP_CHALLENGE_SECONDS = (
    15 * 60
)  # time to finish the authenticator setup


def load_secret_key() -> str:
    """App secret from the environment, or a private 0600 file."""
    configured = os.environ.get("MFE_SECRET_KEY")
    if configured:
        if len(configured) < 32:
            raise RuntimeError("MFE_SECRET_KEY must contain at least 32 random characters.")
        return configured
    if APP_ENV == "cloud":
        raise RuntimeError("Set MFE_SECRET_KEY in the cloud server environment variables.")

    # Never generate a replacement key for an existing identity
    # database. Its encrypted OTP secrets would become unreadable.
    if not SECRET_PATH.exists() and DB_PATH.exists() and DB_PATH.stat().st_size:
        raise RuntimeError(
            "Existing user database but missing private key. "
            "Restore the original key at " + str(SECRET_PATH) +
            " or set MFE_SECRET_KEY to the same value."
        )
    SECRET_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(SECRET_PATH), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(fd, "w", encoding="ascii") as stream:
            stream.write(secrets.token_urlsafe(48))
    if os.name == "posix":
        SECRET_PATH.chmod(0o600)
    key = SECRET_PATH.read_text(encoding="ascii").strip()
    if len(key) < 32:
        raise RuntimeError("Invalid private key: restore the original key.")
    return key


def secret_cipher(key: str) -> Fernet:
    # Kept separate from the key that signs cookies.
    raw = hashlib.sha256(("mfe-totp-secret-v1:" + key).encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(raw))
