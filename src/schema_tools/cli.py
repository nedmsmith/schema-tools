"""CLI entry point for schema-tools."""

import json
from pathlib import Path
from typing import Optional

import typer

from schema_tools.cbor import CborEncoder, CborDecoder

app = typer.Typer(help="Schema transformation tooling")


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
