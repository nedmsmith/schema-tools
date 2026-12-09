"""CDDL validation using the external cddl tool."""

import re
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Literal, Optional


def validate_cddl(
    instance: bytes,
    schema: Path,
    rule: Optional[str] = None,
    *,
    instance_format: Literal["cbor", "json"],
) -> str:
    """Validate an encoded CBOR or JSON instance and return validator warnings."""
    if rule is not None and not re.fullmatch(r"[A-Za-z_@$][A-Za-z0-9_@$.-]*", rule):
        raise ValueError(f"Invalid CDDL rule name: {rule!r}")
    schema_text = schema.read_text(encoding="utf-8")
    if not any(line.strip() and not line.lstrip().startswith(";") for line in schema_text.splitlines()):
        raise ValueError("CDDL schema has no rules")

    with tempfile.TemporaryDirectory() as directory:
        directory_path = Path(directory)
        instance_path = directory_path / f"instance.{instance_format}"
        instance_path.write_bytes(instance)
        if rule is not None:
            root = f"schema-tools-validation-root-{uuid.uuid4().hex}"
            while root in schema_text:
                root = f"schema-tools-validation-root-{uuid.uuid4().hex}"
            selected_schema = directory_path / "schema.cddl"
            selected_schema.write_text(f"{root} = {rule}\n{schema_text}", encoding="utf-8")
        else:
            selected_schema = schema
        try:
            result = subprocess.run(
                ["cddl", str(selected_schema), "validate", str(instance_path)],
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
