"""Tests for CBOR encoding/decoding."""

import shutil

import pytest
from typer.testing import CliRunner

from schema_tools.cbor import CborEncoder, CborDecoder
from schema_tools.cli import app


runner = CliRunner()
has_diagnostic_tool = shutil.which("diag2cbor.rb") is not None
has_cddl_tool = shutil.which("cddl") is not None


def test_cbor_encode_decode(sample_data):
    """Test round-trip CBOR encoding and decoding."""
    encoder = CborEncoder()
    decoder = CborDecoder()

    # Encode
    encoded = encoder.encode(sample_data)
    assert isinstance(encoded, bytes)
    assert len(encoded) > 0

    # Decode
    decoded = decoder.decode(encoded)
    assert decoded == sample_data


def test_cbor_encode_simple_types():
    """Test CBOR encoding of simple types."""
    encoder = CborEncoder()

    test_cases = [
        42,
        "hello",
        3.14,
        True,
        False,
        None,
        [1, 2, 3],
        {"key": "value"},
    ]

    for obj in test_cases:
        encoded = encoder.encode(obj)
        assert isinstance(encoded, bytes)


def test_cbor_decode_bytes():
    """Test CBOR decoding of bytes."""
    encoder = CborEncoder()
    decoder = CborDecoder()

    data = {"name": "test", "data": b"binary"}
    encoded = encoder.encode(data)
    decoded = decoder.decode(encoded)

    assert decoded["name"] == "test"
    assert decoded["data"] == b"binary"


@pytest.mark.skipif(not (has_diagnostic_tool and has_cddl_tool), reason="Ruby tools not installed")
def test_diag2cbor_validates_actual_binary_and_selected_rule(tmp_path):
    source = tmp_path / "input.diag"
    schema = tmp_path / "schema.cddl"
    source.write_text('{"sensor": 21}', encoding="utf-8")
    schema.write_text('root = int\nreading = {"sensor": int}\n', encoding="utf-8")

    result = runner.invoke(app, ["diag2cbor", str(source), "--schema", str(schema),
                                 "--rule", "reading"])

    assert result.exit_code == 0, result.output
    assert result.stdout_bytes == bytes.fromhex("a16673656e736f7215")
    result = runner.invoke(app, ["diag2cbor", str(source), "--schema", str(schema)])
    assert result.exit_code != 0
    assert "CDDL validation failed" in result.stderr
    assert result.stdout_bytes == b""


@pytest.mark.skipif(not (has_diagnostic_tool and has_cddl_tool), reason="Ruby tools not installed")
def test_diag2cbor_rejects_mismatch_and_invalid_notation_before_writing(tmp_path):
    source = tmp_path / "input.diag"
    schema = tmp_path / "schema.cddl"
    output = tmp_path / "output.cbor"
    source.write_text('{"sensor": 21}', encoding="utf-8")
    schema.write_text("root = int\n", encoding="utf-8")
    output.write_bytes(b"existing")

    result = runner.invoke(app, ["diag2cbor", str(source), "--schema", str(schema),
                                 "-o", str(output)])
    assert result.exit_code != 0
    assert "CDDL validation failed" in result.stderr
    assert output.read_bytes() == b"existing"

    source.write_text("{", encoding="utf-8")
    result = runner.invoke(app, ["diag2cbor", str(source), "--schema", str(schema),
                                 "-o", str(output)])
    assert result.exit_code != 0
    assert "CBOR diagnostic conversion failed" in result.stderr
    assert output.read_bytes() == b"existing"


@pytest.mark.skipif(not (has_diagnostic_tool and has_cddl_tool), reason="Ruby tools not installed")
def test_diag2cbor_rejects_schema_with_no_rules(tmp_path):
    schema = tmp_path / "schema.cddl"
    schema.write_text("; comment only\n", encoding="utf-8")
    result = runner.invoke(app, ["diag2cbor", "--schema", str(schema)], input=b"1")

    assert result.exit_code != 0
    assert "CDDL schema has no rules" in result.stderr
    assert result.stdout_bytes == b""


@pytest.mark.skipif(not (has_diagnostic_tool and has_cddl_tool), reason="Ruby tools not installed")
def test_diag2cbor_rejects_sequences_that_look_like_valid_json(tmp_path):
    schema = tmp_path / "schema.cddl"
    schema.write_text("root = 10\n", encoding="utf-8")
    result = runner.invoke(app, ["diag2cbor", "--schema", str(schema)], input=b"-18, -17")

    assert result.exit_code != 0
    assert "exactly one CBOR item" in result.stderr
    assert result.stdout_bytes == b""

    result = runner.invoke(app, ["diag2cbor", "--no-validate"], input=b"-18, -17")
    assert result.exit_code == 0
    assert result.stdout_bytes == b"10"
    assert "has not been schema-validated" in result.stderr


@pytest.mark.skipif(not (has_diagnostic_tool and has_cddl_tool), reason="Ruby tools not installed")
def test_diag2cbor_writes_cbor_and_accepts_embedded_cbor(tmp_path):
    schema = tmp_path / "schema.cddl"
    output = tmp_path / "output.cbor"
    schema.write_text("root = bstr\n", encoding="utf-8")

    result = runner.invoke(
        app, ["diag2cbor", "--schema", str(schema), "-o", str(output)], input=b"<< {1: 2} >>"
    )

    assert result.exit_code == 0, result.output
    assert output.read_bytes() == bytes.fromhex("43a10102")


@pytest.mark.skipif(not (has_diagnostic_tool and has_cddl_tool), reason="Ruby tools not installed")
def test_diag2cbor_validates_tagged_item(tmp_path):
    schema = tmp_path / "schema.cddl"
    schema.write_text("root = #6.0(tstr)\n", encoding="utf-8")
    result = runner.invoke(
        app,
        ["diag2cbor", "--schema", str(schema)],
        input=b'0("2013-03-21T20:04:00Z")',
    )
    assert result.exit_code == 0, result.output
    assert result.stdout_bytes == b'\xc0\x742013-03-21T20:04:00Z'


def test_diag2cbor_requires_consistent_validation_options():
    result = runner.invoke(app, ["diag2cbor"], input=b"1")
    assert result.exit_code != 0
    assert "--no-validate" in result.stderr
    result = runner.invoke(app, ["diag2cbor", "--schema", "schema.cddl", "--no-validate"])
    assert result.exit_code != 0
    assert "but not both" in result.stderr
    result = runner.invoke(app, ["diag2cbor", "--no-validate", "--rule", "root"])
    assert result.exit_code != 0
    assert "--rule requires --schema" in result.stderr


def test_diag2cbor_reports_missing_external_tools(tmp_path, monkeypatch):
    schema = tmp_path / "schema.cddl"
    schema.write_text("root = int\n", encoding="utf-8")
    monkeypatch.setenv("PATH", "")

    result = runner.invoke(app, ["diag2cbor", "--no-validate"], input=b"1")
    assert result.exit_code != 0
    assert "requires 'diag2cbor.rb'" in result.stderr
    assert result.stdout_bytes == b""

    monkeypatch.setattr("schema_tools.cli.diagnostic_to_cbor", lambda data: (b"\x01", ""))
    result = runner.invoke(app, ["diag2cbor", "--schema", str(schema)], input=b"1")
    assert result.exit_code != 0
    assert "requires the 'cddl' executable" in result.stderr
    assert result.stdout_bytes == b""
