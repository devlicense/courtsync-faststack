"""HMAC-SHA256 signature helpers for the mock payment gateway."""

import hashlib
import hmac as std_hmac

from src.config import settings


def generate_signature(order_id: str, payment_id: str) -> str:
    body = f"{order_id}|{payment_id}".encode()
    key = settings.payment_secret.encode()
    return std_hmac.new(key, body, hashlib.sha256).hexdigest()


def verify_signature(order_id: str, payment_id: str, signature: str) -> bool:
    expected = generate_signature(order_id, payment_id)
    return std_hmac.compare_digest(expected, signature)
