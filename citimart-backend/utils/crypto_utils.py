"""Encrypt/decrypt small secrets (e.g. admin-configured SMTP password) before
storing them in Mongo. Key is derived from JWT_SECRET_KEY by default so no
new required env var is needed on existing deployments; set
SETTINGS_ENCRYPTION_KEY explicitly to use a separate key instead."""
import base64
import hashlib
import os

from cryptography.fernet import Fernet, InvalidToken

from config import JWT_SECRET_KEY


def _get_fernet():
    raw_key = os.getenv("SETTINGS_ENCRYPTION_KEY") or JWT_SECRET_KEY
    digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plain_text):
    if not plain_text:
        return ""
    return _get_fernet().encrypt(plain_text.encode("utf-8")).decode("utf-8")


def decrypt_secret(token):
    if not token:
        return ""
    try:
        return _get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError):
        return ""
