"""CESR 2.0 conversion using keripy's generic mapper."""

import base64
import binascii
import math
import re
from typing import Any, NoReturn


def _keripy_import_error(exc: ModuleNotFoundError) -> NoReturn:
    if exc.name not in ("keri", "keri.core", "keri.core.mapping", "keri.core.coring",
                        "keri.core.counting", "keri.core.annotating", "keri.kering"):
        raise exc
    raise RuntimeError(
        "CESR support requires Python 3.14 and the cesr extra; "
        "from the project checkout, install with: pip install '.[cesr]'"
    ) from exc


def json_to_cesr(data: Any) -> bytes:
    """Encode a JSON value as unvalidated CESR text-domain material."""
    try:
        from keri.core.mapping import Mapper
    except ModuleNotFoundError as exc:
        _keripy_import_error(exc)

    mapper = Mapper(strict=False)
    if isinstance(data, dict):
        encoded = Mapper(mad=data, strict=False).qb64b
    else:
        # Mapper exposes generic map serialization publicly, but not root values.
        encoded = bytes(mapper._serialize(data))

    remaining = bytearray(encoded)
    decoded = mapper._deserialize(remaining)
    if remaining or not _same_json_value(data, decoded):
        raise ValueError("keripy cannot faithfully encode this JSON value as CESR")
    return encoded


def said_json_to_cesr(data: Any) -> bytes:
    """Encode an algorithm/digest SAID JSON object as a CESR primitive."""
    try:
        from keri.core.coring import DigDex, Matter
        from keri.kering import KeriError
    except ModuleNotFoundError as exc:
        _keripy_import_error(exc)

    if not isinstance(data, dict) or set(data) != {"hash-alg-id", "hash-value"}:
        raise ValueError("Expected a SAID JSON object with hash-alg-id and hash-value")
    algorithm = data["hash-alg-id"]
    value = data["hash-value"]
    codes = {
        "blake3-256": DigDex.Blake3_256,
        "blake2b-256": DigDex.Blake2b_256,
        "blake2s-256": DigDex.Blake2s_256,
        "sha3-256": DigDex.SHA3_256,
        "sha-256": DigDex.SHA2_256,
        "blake3-512": DigDex.Blake3_512,
        "blake2b-512": DigDex.Blake2b_512,
        "sha3-512": DigDex.SHA3_512,
        "sha-512": DigDex.SHA2_512,
    }
    if not isinstance(algorithm, str) or algorithm not in codes:
        raise ValueError(f"Unsupported SAID hash algorithm: {algorithm!r}")
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("SAID hash-value must be unpadded base64url")
    try:
        raw = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
    except binascii.Error as exc:
        raise ValueError("Invalid base64url SAID hash-value") from exc
    if base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=") != value:
        raise ValueError("SAID hash-value must use canonical unpadded base64url")
    try:
        material = Matter(raw=raw, code=codes[algorithm])
    except KeriError as exc:
        raise ValueError(f"Invalid digest size for {algorithm}: {exc}") from exc
    if material.raw != raw:
        raise ValueError(f"Invalid digest size for {algorithm}")
    return material.qb64b


def _same_json_value(original: Any, decoded: Any) -> bool:
    if type(original) is not type(decoded):
        return False
    if isinstance(original, float):
        return (
            math.isfinite(original)
            and original == decoded
            and (original != 0.0 or math.copysign(1.0, original) == math.copysign(1.0, decoded))
        )
    if isinstance(original, dict):
        return (
            all(isinstance(key, str) for key in original)
            and list(original) == list(decoded)
            and all(_same_json_value(value, decoded[key]) for key, value in original.items())
        )
    if isinstance(original, list):
        return len(original) == len(decoded) and all(
            _same_json_value(value, other) for value, other in zip(original, decoded)
        )
    return (original is None or isinstance(original, (str, bool, int))) and original == decoded
