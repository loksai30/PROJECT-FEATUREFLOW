"""Stable rollout bucket calculation shared by SDK consumers."""

import hashlib


def calculate_bucket(salt: str, flag_key: str, stickiness_value: object) -> int | None:
    """Return a stable integer in [0, 10000), or None without a stable identity."""
    if stickiness_value is None or isinstance(stickiness_value, dict | list | bool):
        return None
    identity = str(stickiness_value)
    if not identity:
        return None
    payload = f"{salt}:{flag_key}:{identity}".encode()
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big") % 10_000
