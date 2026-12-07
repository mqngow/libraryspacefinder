# Source / AI Citation
# Description: AES-256-GCM authenticated encryption field (EncryptedTextField) with HKDF-SHA256 key derivation
# Source: Adapted from Python cryptography AEAD (AESGCM) and HKDF documentation (https://cryptography.io/en/latest/hazmat/primitives/aead/)
# AI Use: Generated with Google Antigravity (Gemini) on 2026-12-07.
#   Prompt: "Add modern AES-256-GCM encryption at rest for private direct messages with backward compatibility for existing plaintext rows."
# Notes: Derives a 256-bit key from MESSAGE_ENCRYPTION_KEY or SECRET_KEY with a fresh 96-bit nonce per message.

import base64
import binascii
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings
from django.db import models

ENCRYPTED_PREFIX = "enc:v1:"
_HKDF_INFO = b"libraryspacefinder-direct-message-v1"
_NONCE_BYTES = 12


def _derive_aes256_key(secret):
    """Derive a 32-byte AES-256 key from the configured application secret via HKDF-SHA256."""
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=_HKDF_INFO,
    )
    return hkdf.derive(secret.encode("utf-8"))


def _candidate_secrets():
    custom_key = getattr(settings, "MESSAGE_ENCRYPTION_KEY", "") or ""
    if custom_key:
        if custom_key != settings.SECRET_KEY:
            return [custom_key, settings.SECRET_KEY]
        return [custom_key]
    return [settings.SECRET_KEY]


def encrypt_text(plaintext):
    """Encrypt plaintext using AES-256-GCM with a unique 96-bit random nonce per value."""
    key = _derive_aes256_key(_candidate_secrets()[0])
    nonce = os.urandom(_NONCE_BYTES)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), None)
    token = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")
    return f"{ENCRYPTED_PREFIX}{token}"


def decrypt_text(value):
    """Decrypt an AES-256-GCM token; leave legacy unencrypted strings untouched."""
    if not isinstance(value, str) or not value.startswith(ENCRYPTED_PREFIX):
        return value

    encoded = value[len(ENCRYPTED_PREFIX) :]
    try:
        raw = base64.urlsafe_b64decode(encoded.encode("ascii"))
    except (ValueError, binascii.Error) as exc:
        raise ValueError("Encrypted message payload is malformed.") from exc

    if len(raw) <= _NONCE_BYTES:
        raise ValueError("Encrypted message payload is truncated.")

    nonce = raw[:_NONCE_BYTES]
    ciphertext = raw[_NONCE_BYTES:]
    for secret in _candidate_secrets():
        key = _derive_aes256_key(secret)
        try:
            plaintext = AESGCM(key).decrypt(nonce, ciphertext, None)
            return plaintext.decode("utf-8")
        except InvalidTag:
            continue
    raise ValueError("Encrypted message failed authentication.")


class EncryptedTextField(models.TextField):
    """TextField that transparently encrypts values at rest with AES-256-GCM."""

    def from_db_value(self, value, expression, connection):
        return decrypt_text(value)

    def to_python(self, value):
        return decrypt_text(value)

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value is None or value == "":
            return value
        if isinstance(value, str) and value.startswith(ENCRYPTED_PREFIX):
            return value
        return encrypt_text(value)
