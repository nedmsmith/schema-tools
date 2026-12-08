"""CDDL validation of a single encoded CESR text-domain primitive."""

import json
import re
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Optional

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
    if rule is not None and not re.fullmatch(r"[A-Za-z_@$][A-Za-z0-9_@$.-]*", rule):
        raise ValueError(f"Invalid CDDL rule name: {rule!r}")

    with tempfile.TemporaryDirectory() as directory:
        directory_path = Path(directory)
        instance = directory_path / "instance.json"
        instance.write_text(json.dumps(encoded.decode("ascii")), encoding="utf-8")
        if rule is not None:
            schema_text = schema.read_text(encoding="utf-8")
            root = f"schema-tools-validation-root-{uuid.uuid4().hex}"
            while root in schema_text:
                root = f"schema-tools-validation-root-{uuid.uuid4().hex}"
            selected_schema = directory_path / "schema.cddl"
            selected_schema.write_text(f"{root} = {rule}\n{schema_text}", encoding="utf-8")
        else:
            selected_schema = schema
        try:
            result = subprocess.run(
                ["cddl", str(selected_schema), "validate", str(instance)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
        except FileNotFoundError as exc:
            raise RuntimeError("CDDL validation requires the 'cddl' executable on PATH") from exc
        if result.returncode:
            details = "\n".join(part.strip() for part in (result.stderr, result.stdout) if part.strip())
            raise ValueError(f"CDDL validation failed (exit {result.returncode}): {details}")
        return result.stderr.strip()
