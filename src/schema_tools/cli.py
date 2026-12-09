"""CLI entry point for schema-tools."""

import json
import math
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import typer

from schema_tools.cbor import CborEncoder, CborDecoder
from schema_tools.cbor.diagnostic import diagnostic_to_cbor, validate_cbor
from schema_tools.cesr import json_to_cesr, said_json_to_cesr
from schema_tools.cesr.pretty import cesr_to_keri_annotation, cesr_to_pretty
from schema_tools.cesr.validate import validate_cesr_primitive

app = typer.Typer(help="Schema transformation tooling")


def _require_validation_options(
    schema: Optional[Path], rule: Optional[str], no_validate: bool
) -> None:
    if (schema is None and not no_validate) or (schema is not None and no_validate):
        typer.echo(
            "Error: provide --schema for CDDL validation or --no-validate for debugging, "
            "but not both.",
            err=True,
        )
        raise typer.Exit(1)
    if rule is not None and schema is None:
        typer.echo("Error: --rule requires --schema.", err=True)
        raise typer.Exit(1)


@app.command()
def json2cesr(
    input: Path = typer.Argument(..., help="Input JSON file"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output CESR file"),
    schema: Optional[Path] = typer.Option(None, "--schema", help="CDDL schema file"),
    rule: Optional[str] = typer.Option(None, "--rule", help="CDDL root rule to validate"),
    said_json: bool = typer.Option(
        False, "--said-json", help="Encode a SAID algorithm/digest JSON object"
    ),
    no_validate: bool = typer.Option(
        False, "--no-validate", help="Explicitly allow unvalidated CESR output"
    ),
) -> None:
    """Convert JSON to CESR 2.0 text, optionally checking a primitive against CDDL."""
    _require_validation_options(schema, rule, no_validate)

    try:
        with input.open(encoding="utf-8") as f:
            data = json.load(
                f,
                parse_constant=_reject_nonfinite,
                parse_float=_parse_finite_float,
                object_pairs_hook=_unique_object,
            )
        encoded = said_json_to_cesr(data) if said_json else json_to_cesr(data)
        if schema is not None:
            warnings = validate_cesr_primitive(encoded, schema, rule)
            if warnings:
                typer.echo(warnings, err=True)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError, RuntimeError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1) from exc

    if no_validate:
        typer.echo("Warning: CESR output has not been schema-validated.", err=True)
    if output is not None:
        try:
            output.write_bytes(encoded)
        except OSError as exc:
            typer.echo(f"Error: {exc}", err=True)
            raise typer.Exit(1) from exc
    else:
        typer.echo(encoded.decode("ascii"), nl=False)


def _reject_nonfinite(value: str) -> None:
    raise ValueError(f"Invalid JSON number: {value}")


def _parse_finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or (number == 0 and Decimal(value) != 0):
        raise ValueError(f"JSON number is outside the supported range: {value}")
    return number


def _unique_object(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON object key: {key!r}")
        result[key] = value
    return result


def json2cesr_main() -> None:
    typer.run(json2cesr)


@app.command()
def diag2cbor(
    input: Optional[Path] = typer.Argument(None, help="Diagnostic file; omit for stdin"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output CBOR file"),
    schema: Optional[Path] = typer.Option(None, "--schema", help="CDDL schema file"),
    rule: Optional[str] = typer.Option(None, "--rule", help="CDDL root rule to validate"),
    no_validate: bool = typer.Option(
        False, "--no-validate", help="Explicitly allow unvalidated CBOR output"
    ),
) -> None:
    """Convert CBOR diagnostic notation to binary CBOR and check CDDL."""
    _require_validation_options(schema, rule, no_validate)
    try:
        data = input.read_bytes() if input is not None else sys.stdin.buffer.read()
        encoded, warnings = diagnostic_to_cbor(data)
        if warnings:
            typer.echo(warnings, err=True)
        if schema is not None:
            warnings = validate_cbor(encoded, schema, rule)
            if warnings:
                typer.echo(warnings, err=True)
        else:
            typer.echo("Warning: CBOR output has not been schema-validated.", err=True)
        if output is not None:
            output.write_bytes(encoded)
        else:
            sys.stdout.buffer.write(encoded)
    except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1) from exc


def diag2cbor_main() -> None:
    typer.run(diag2cbor)


@app.command()
def cesr2pretty(
    input: Optional[Path] = typer.Argument(None, help="CESR text file; omit for stdin"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output text file"),
    keri_annot: bool = typer.Option(
        False, "--keri-annot", help="Use keripy's KERI event annotations"
    ),
) -> None:
    """Inspect CESR 2.0 text or annotate a KERI event."""
    try:
        data = input.read_bytes() if input is not None else sys.stdin.buffer.read()
        pretty = cesr_to_keri_annotation(data) if keri_annot else cesr_to_pretty(data)
        if output is not None:
            output.write_text(pretty + "\n", encoding="utf-8")
        else:
            typer.echo(pretty)
    except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1) from exc


def cesr2pretty_main() -> None:
    typer.run(cesr2pretty)


@app.command()
def cbor_encode(
    input: Optional[str] = typer.Option(None, "--input", "-i", help="Input JSON file"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Output CBOR file"),
    data: Optional[str] = typer.Option(None, "--data", "-d", help="JSON data as string"),
) -> None:
    """Encode JSON to CBOR format."""
    if input:
        with open(input) as f:
            obj = json.load(f)
    elif data:
        obj = json.loads(data)
    else:
        typer.echo("Error: Provide --input or --data", err=True)
        raise typer.Exit(1)

    encoder = CborEncoder()
    encoded = encoder.encode(obj)

    if output:
        Path(output).write_bytes(encoded)
        typer.echo(f"Encoded to {output}")
    else:
        typer.echo(encoded.hex())


@app.command()
def cbor_decode(
    input: Optional[str] = typer.Option(None, "--input", "-i", help="Input CBOR file"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Output JSON file"),
    hex_input: Optional[str] = typer.Option(None, "--hex", help="Hex-encoded CBOR data"),
) -> None:
    """Decode CBOR to JSON format."""
    if hex_input:
        data = bytes.fromhex(hex_input)
    elif input:
        data = Path(input).read_bytes()
    else:
        typer.echo("Error: Provide --input or --hex", err=True)
        raise typer.Exit(1)

    decoder = CborDecoder()
    obj = decoder.decode(data)

    output_json = json.dumps(obj, indent=2)

    if output:
        Path(output).write_text(output_json)
        typer.echo(f"Decoded to {output}")
    else:
        typer.echo(output_json)


if __name__ == "__main__":
    app()
