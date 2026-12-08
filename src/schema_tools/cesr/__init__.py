"""CESR 2.0 conversion using keripy's generic mapper."""

import math
from typing import Any, NoReturn


def _keripy_import_error(exc: ModuleNotFoundError) -> NoReturn:
    if exc.name not in ("keri", "keri.core", "keri.core.mapping", "keri.core.coring",
                        "keri.core.counting", "keri.kering"):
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
