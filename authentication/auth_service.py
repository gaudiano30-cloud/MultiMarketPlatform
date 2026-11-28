"""Sign-up, password and OTP checks, sessions and rate limits."""

import hashlib

import re  # Regular Expressions
import sqlite3
import time

from cryptography.fernet import InvalidToken

from . import otp_manager, password_manager
from .settings import SIGNUP_CHALLENGE_SECONDS
from .session_manager import SessionManager


class AuthError(Exception):
    """Errore controllato, mostrabile senza esporre dati di
    sicurezza.
    """


class AuthService:
    def __init__(self, store, cipher, server_secret):
        self.store = store  # oggetto attraverso cui accediamo ai dati
        self.sessions = SessionManager(store)  # creiamo
        self.cipher = cipher
        self.server_secret = server_secret  # valore segreto utilizzato dal server
        # Same hashing cost for accounts that do not exist.
        self._dummy_hash = password_manager.hash_password("no-user-password")

    # determinato intervallo di tempo.
    def client_rate_key(self, category, ip_address):
        raw = f"{self.server_secret}:rate:{category}:{ip_address}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def assert_not_limited(self, key):
        if self.store.is_limited(key):
            raise AuthError("Too many attempts. Try again in 15 minutes.")

    # utente
    def register(self, username, password, *, rate_key=None):
        if rate_key:
            self.assert_not_limited(rate_key)
        if not isinstance(username, str) or not re.fullmatch(
            r"[A-Za-z0-9_.-]{3,32}", username
        ):
            raise AuthError(
                "Username must contain 3 to 32 characters: letters, numbers, periods, underscores or hyphens.")
        if (
            not isinstance(password, str) or len(password) < 12 or len(password) > 128
        ):
            raise AuthError("Invalid password: use 12 to 128 characters.")

        secret = otp_manager.create_secret()
        # database
        encrypted = self.cipher.encrypt(secret.encode("ascii")).decode("ascii")
        encoded = password_manager.hash_password(password)
        try:
            user_id = self.store.insert_user(username, encoded, encrypted)
        except (
            sqlite3.IntegrityError
        ):
            raise AuthError("Username already taken!") from None
        if rate_key:
            # At most 10 sign-ups per IP per hour.
            self.store.record_failed_attempt(rate_key, limit=10, window=3600, block=3600)
        return user_id

    def setup_details(self, user_id, *, now=None):
        now = int(time.time() if now is None else now)
        row = self.store.get_user(user_id)
        if not row or row["active"] or now - row["created_at"] >= SIGNUP_CHALLENGE_SECONDS:
            raise AuthError("Registration session expired. Go back to Sign up.")
        try:
            secret = self.cipher.decrypt(
                row["otp_secret_encrypted"].encode("ascii")).decode("ascii")
        except (InvalidToken, ValueError):
            raise AuthError("Unable to retrieve the OTP secret.") from None
        return secret, otp_manager.provisioning_uri(row["username"], secret)

    def verify_first_factor(self, username, password, *, rate_key):
        self.assert_not_limited(rate_key)
        # Reject huge inputs before they reach Argon2.
        # Argon2.
        if (
            not isinstance(password, str)
            or len(password) > 128
            or not isinstance(username, str)
            or len(username) > 64
        ):
            self.store.record_failed_attempt(rate_key)
            raise AuthError("Invalid credentials.")
        row = self.store.get_user_by_name(username)
        encoded = row["password_hash"] if row else self._dummy_hash
        matched = password_manager.verify_password(encoded, password)
        now = int(time.time())
        if not row or not matched or not row["active"] or row["password_locked_until"] > now:
            if row and not matched:
                self.store.password_failure(row["id"], now=now)
            self.store.record_failed_attempt(rate_key, now=now)
            raise AuthError("Invalid credentials or account temporarily locked.")
        self.store.password_success(row["id"])
        self.store.clear_failed_attempts(rate_key)
        if password_manager.needs_rehash(encoded):
            self.store.update_password_hash(row["id"], password_manager.hash_password(password))
        return row["id"]

    def verify_second_factor(self, user_id, code, *, activate=False, rate_key, now=None):
        self.assert_not_limited(rate_key)
        now = int(time.time() if now is None else now)
        row = self.store.get_user(user_id)
        if not row or bool(row["active"]) == bool(activate) or row["otp_locked_until"] > now:
            raise AuthError("Verification unavailable. Please sign in again.")
        if activate and now - row["created_at"] >= SIGNUP_CHALLENGE_SECONDS:
            raise AuthError("Registration expired. Please sign up again.")
        try:
            secret = self.cipher.decrypt(
                row["otp_secret_encrypted"].encode("ascii")).decode("ascii")
        except (InvalidToken, ValueError):
            raise AuthError("Verification unavailable.") from None
        counter = otp_manager.find_valid_counter(
            secret, code, now=now, last_counter=row["last_otp_counter"])
        if counter is None or not self.store.consume_otp(
                user_id, counter, activate=activate, now=now):
            self.store.otp_failure(user_id, now=now)
            self.store.record_failed_attempt(rate_key, limit=8, now=now)
            raise AuthError("Invalid, already used or expired code.")
        self.store.clear_failed_attempts(rate_key)
        return self.sessions.issue(user_id, now=now)

    def current_user(self, token):
        return self.sessions.identify(token)

    def logout(self, token):
        self.sessions.revoke(token)
