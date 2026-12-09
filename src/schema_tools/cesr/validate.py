"""CDDL validation of a single encoded CESR text-domain primitive."""

import json
from pathlib import Path
from typing import Optional

from schema_tools.cddl import validate_cddl

from . import _keripy_import_error


def validate_cesr_primitive(encoded: bytes, schema: Path, rule: Optional[str] = None) -> str:
    """Validate the exact encoded primitive as a CDDL text string.

    Return any validator warnings; raise on invalid input or validation failure.
    """
    try:
        from keri.core.coring import Matter
        from keri.kering import KeriError
    except ModuleNotFoundError as exc:
        _keripy_import_error(exc)

    try:
        material = Matter(qb64b=encoded)
    except (KeriError, ValueError) as exc:
        raise ValueError("CDDL validation supports only a single CESR primitive") from exc
    if material.qb64b != encoded:
        raise ValueError("CDDL validation supports only a single CESR primitive")
    instance = json.dumps(encoded.decode("ascii")).encode("utf-8")
    return validate_cddl(instance, schema, rule, instance_format="json")
