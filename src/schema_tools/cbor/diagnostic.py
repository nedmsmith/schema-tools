"""CBOR diagnostic notation conversion and CDDL validation."""

import io
import subprocess
from pathlib import Path
from typing import Optional, Tuple

import cbor2

from schema_tools.cddl import validate_cddl


def diagnostic_to_cbor(data: bytes) -> Tuple[bytes, str]:
    """Convert diagnostic notation to CBOR, returning bytes and any warnings."""
    try:
        result = subprocess.run(
            ["diag2cbor.rb"], input=data, capture_output=True, check=False
        )
    except FileNotFoundError as exc:
        raise RuntimeError("CBOR diagnostic conversion requires 'diag2cbor.rb' on PATH") from exc
    warnings = result.stderr.decode("utf-8", errors="replace").strip()
    if result.returncode:
        raise ValueError(f"CBOR diagnostic conversion failed (exit {result.returncode}): {warnings}")
    return result.stdout, warnings


def validate_cbor(data: bytes, schema: Path, rule: Optional[str] = None) -> str:
    """Validate one complete CBOR item against CDDL."""
    stream = io.BytesIO(data)
    try:
        cbor2.CBORDecoder(stream).decode()
    except cbor2.CBORDecodeError as exc:
        raise ValueError(f"Invalid CBOR output: {exc}") from exc
    if stream.read(1):
        raise ValueError("CDDL validation supports exactly one CBOR item, not a sequence")
    return validate_cddl(data, schema, rule, instance_format="cbor")
