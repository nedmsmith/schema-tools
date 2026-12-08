"""Tests for CESR conversion, validation, and inspection."""

import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from schema_tools.cesr import json_to_cesr
from schema_tools.cesr.pretty import cesr_to_pretty
from schema_tools.cli import app


runner = CliRunner()
EXAMPLES = Path(__file__).resolve().parent.parent / "examples" / "cesr"


def test_cli_requires_explicit_unvalidated_mode(tmp_path):
    source = tmp_path / "input.json"
    output = tmp_path / "output.cesr"
    source.write_text('{"a": 1}', encoding="utf-8")

    result = runner.invoke(app, ["json2cesr", str(source), "-o", str(output)])

    assert result.exit_code != 0
    assert "--no-validate" in result.output
    assert not output.exists()


@pytest.mark.parametrize(
    "text", ['{"x": 1, "x": 2}', '{"x": NaN}', '{"x": 1e999}', '{"x": 1e-999}']
)
def test_cli_rejects_invalid_or_unrepresentable_json(tmp_path, text):
    source = tmp_path / "input.json"
    output = tmp_path / "output.cesr"
    source.write_text(text, encoding="utf-8")

    result = runner.invoke(
        app, ["json2cesr", str(source), "--no-validate", "-o", str(output)]
    )

    assert result.exit_code != 0
    assert "Error:" in result.output
    assert not output.exists()


def test_nested_json_encodes_as_native_cesr():
    mapping = pytest.importorskip("keri.core.mapping")
    data = {"name": "example", "items": [1, True, None, {"value": "hello"}]}

    encoded = json_to_cesr(data)

    assert encoded.startswith(b"-I")
    assert mapping.Mapper(qb64b=encoded, strict=False).mad == data
    assert json_to_cesr({}) == b"-IAA"


def test_top_level_array_encodes_as_native_cesr():
    mapping = pytest.importorskip("keri.core.mapping")
    data = [False, {"nested": ["text", 7]}]

    encoded = json_to_cesr(data)
    remaining = bytearray(encoded)

    assert encoded.startswith(b"-J")
    assert mapping.Mapper(strict=False)._deserialize(remaining) == data
    assert not remaining


def test_rejects_keripy_numeric_round_trip_error():
    pytest.importorskip("keri.core.mapping")

    with pytest.raises(ValueError, match="cannot faithfully encode"):
        json_to_cesr({"number": 1e20})


def test_cli_rejects_lossy_conversion_without_writing_output(tmp_path):
    pytest.importorskip("keri.core.mapping")
    source = tmp_path / "input.json"
    output = tmp_path / "output.cesr"
    source.write_text('{"number": 1e20}', encoding="utf-8")

    result = runner.invoke(
        app, ["json2cesr", str(source), "--no-validate", "-o", str(output)]
    )

    assert result.exit_code != 0
    assert "cannot faithfully encode" in result.output
    assert not output.exists()


def test_cli_outputs_unvalidated_cesr(tmp_path):
    mapping = pytest.importorskip("keri.core.mapping")
    source = tmp_path / "input.json"
    output = tmp_path / "output.cesr"
    data = {"items": [{"value": "example"}, False]}
    source.write_text(json.dumps(data), encoding="utf-8")

    result = runner.invoke(
        app, ["json2cesr", str(source), "--no-validate", "-o", str(output)]
    )

    assert result.exit_code == 0, result.output
    assert "has not been schema-validated" in result.output
    assert mapping.Mapper(qb64b=output.read_bytes(), strict=False).mad == data


def test_cli_stdout_contains_only_cesr(tmp_path):
    pytest.importorskip("keri.core.mapping")
    source = tmp_path / "input.json"
    source.write_text("{}", encoding="utf-8")

    result = runner.invoke(app, ["json2cesr", str(source), "--no-validate"])

    assert result.exit_code == 0
    assert result.stdout == "-IAA"
    assert "has not been schema-validated" in result.stderr


@pytest.mark.skipif(shutil.which("cddl") is None, reason="cddl executable not installed")
def test_cli_validates_encoded_primitive_with_selected_rule(tmp_path):
    pytest.importorskip("keri.core.mapping")
    source = tmp_path / "input.json"
    schema = tmp_path / "schema.cddl"
    encoded = "IO3qr_Pxd0rSiIZzdwxtZAl-ORvDYtfW-zSYLd8O_RjL"
    source.write_text(json.dumps(encoded), encoding="utf-8")
    schema.write_text(
        'root = int\nsaid-cesr = tstr .regexp "I[A-Za-z0-9_-]{43}"\n',
        encoding="utf-8",
    )

    result = runner.invoke(app, ["json2cesr", str(source), "--schema", str(schema),
                                 "--rule", "said-cesr"])

    assert result.exit_code == 0, result.output
    assert result.stdout == encoded
    assert "has not been schema-validated" not in result.stderr

    result = runner.invoke(app, ["json2cesr", str(source), "--schema", str(schema)])
    assert result.exit_code != 0
    assert "CDDL validation failed" in result.stderr
    assert result.stdout == ""


@pytest.mark.skipif(shutil.which("cddl") is None, reason="cddl executable not installed")
def test_cli_checks_emitted_cesr_not_input_json(tmp_path):
    pytest.importorskip("keri.core.mapping")
    source = tmp_path / "input.json"
    schema = tmp_path / "schema.cddl"
    source.write_text(json.dumps("hello"))
    schema.write_text('root = "0L_hello"\n')

    result = runner.invoke(app, ["json2cesr", str(source), "--schema", str(schema)])
    assert result.exit_code == 0, result.output
    assert result.stdout == "0L_hello"

    schema.write_text('root = "hello"\n')
    result = runner.invoke(app, ["json2cesr", str(source), "--schema", str(schema)])
    assert result.exit_code != 0
    assert result.stdout == ""


@pytest.mark.skipif(shutil.which("cddl") is None, reason="cddl executable not installed")
def test_cli_rejects_schema_mismatch_and_preserves_output(tmp_path):
    pytest.importorskip("keri.core.mapping")
    source = tmp_path / "input.json"
    schema = tmp_path / "schema.cddl"
    output = tmp_path / "output.cesr"
    source.write_text(json.dumps("HO3qr_Pxd0rSiIZzdwxtZAl-ORvDYtfW-zSYLd8O_RjL"))
    schema.write_text('said = tstr .regexp "I[A-Za-z0-9_-]{43}"\n')
    output.write_bytes(b"existing")

    result = runner.invoke(app, ["json2cesr", str(source), "--schema", str(schema),
                                 "-o", str(output)])

    assert result.exit_code != 0
    assert "CDDL validation failed" in result.stderr
    assert output.read_bytes() == b"existing"


@pytest.mark.skipif(shutil.which("cddl") is None, reason="cddl executable not installed")
def test_cli_rejects_missing_rule_and_invalid_schema(tmp_path):
    pytest.importorskip("keri.core.mapping")
    source = tmp_path / "input.json"
    schema = tmp_path / "schema.cddl"
    source.write_text(json.dumps("hello"))
    schema.write_text("root = tstr\n")
    result = runner.invoke(app, ["json2cesr", str(source), "--schema", str(schema),
                                 "--rule", "missing"])
    assert result.exit_code != 0
    assert "CDDL validation failed" in result.stderr
    assert result.stdout == ""

    schema.write_text("root = [\n")
    result = runner.invoke(app, ["json2cesr", str(source), "--schema", str(schema)])
    assert result.exit_code != 0
    assert "CDDL validation failed" in result.stderr
    assert result.stdout == ""


def test_cli_rejects_group_validation_and_missing_validator(tmp_path, monkeypatch):
    pytest.importorskip("keri.core.mapping")
    source = tmp_path / "input.json"
    schema = tmp_path / "schema.cddl"
    source.write_text("{}")
    schema.write_text("root = tstr\n")
    result = runner.invoke(app, ["json2cesr", str(source), "--schema", str(schema)])
    assert result.exit_code != 0
    assert "only a single CESR primitive" in result.stderr

    source.write_text(json.dumps("IO3qr_Pxd0rSiIZzdwxtZAl-ORvDYtfW-zSYLd8O_RjL"))
    monkeypatch.setenv("PATH", "")
    result = runner.invoke(app, ["json2cesr", str(source), "--schema", str(schema)])
    assert result.exit_code != 0
    assert "requires the 'cddl' executable" in result.stderr
    assert result.stdout == ""


def test_cli_rejects_ambiguous_validation_options(tmp_path):
    source = tmp_path / "input.json"
    schema = tmp_path / "schema.cddl"
    result = runner.invoke(app, ["json2cesr", str(source), "--schema", str(schema),
                                 "--no-validate"])
    assert result.exit_code != 0
    assert "but not both" in result.stderr
    result = runner.invoke(app, ["json2cesr", str(source), "--no-validate",
                                 "--rule", "said-cesr"])
    assert result.exit_code != 0
    assert "--rule requires --schema" in result.stderr


@pytest.mark.parametrize("name", ["simple", "nested", "said-and-urn"])
def test_generated_examples_match_json(name):
    pytest.importorskip("keri.core.mapping")
    data = json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))

    assert json_to_cesr(data) == (EXAMPLES / f"{name}.cesr").read_bytes()


def test_pretty_nested_example_shows_exact_wire_and_structure():
    pytest.importorskip("keri.core.mapping")
    data = (EXAMPLES / "nested.cesr").read_bytes()

    pretty = cesr_to_pretty(data)

    assert '0000..0004 -IAT  # GenericMapGroup, code=-I, 19 quadlets' in pretty
    assert '0012..0016   -IAH  # GenericMapGroup' in pretty
    assert '0056..0060   -JAF  # GenericListGroup' in pretty
    assert 'label "readings"' in pretty
    assert "decimal 21" in pretty
    assert "null, Null, code=1AAK" in pretty
    chunks = []
    for line in pretty.splitlines():
        bounds, encoded = line.split("#", 1)[0].split()
        start, end = (int(value) for value in bounds.split(".."))
        chunks.append(data[start:end])
        assert encoded.encode("ascii") == data[start:end]
    assert b"".join(chunks) == data


def test_pretty_distinguishes_digest_from_urn_text():
    pytest.importorskip("keri.core.mapping")
    data = (EXAMPLES / "said-and-urn.cesr").read_bytes()

    pretty = cesr_to_pretty(data)

    assert "SHA2_256, code=I" in pretty
    assert "raw=edeaaff3f1774ad2888673770c6d64097e391bc362d7d6fb34982ddf0efd18cb" in pretty
    assert 'text "urn:cesr:said:IO3' in pretty


def test_pretty_handles_stream_and_escaped_primitive():
    pytest.importorskip("keri.core.mapping")
    data = json_to_cesr([False, "1AAM"]) + json_to_cesr({})

    pretty = cesr_to_pretty(data)

    assert "GenericListGroup" in pretty
    assert "false, No, code=1AAL" in pretty
    assert 'escaped text "1AAM"' in pretty
    assert "GenericMapGroup" in pretty


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "Empty CESR"),
        (b"\xff", "text-domain"),
        (b"-IAB", "Truncated CESR group"),
        (b"-IAB0J_a", "Missing CESR value"),
        (b"-GAA", "Unsupported CESR group"),
        (b"1AAO", "Missing escaped primitive"),
    ],
)
def test_pretty_rejects_bad_or_unsupported_input(data, message):
    pytest.importorskip("keri.core.mapping")

    with pytest.raises(ValueError, match=message):
        cesr_to_pretty(data)


def test_pretty_reports_text_file_terminator():
    pytest.importorskip("keri.core.mapping")

    assert r"0004..0006 b'\r\n'  # file line ending, not CESR" in cesr_to_pretty(
        b"-IAA\r\n"
    )


def test_pretty_cli_writes_output_and_rejects_truncation(tmp_path):
    pytest.importorskip("keri.core.mapping")
    source = tmp_path / "input.cesr"
    output = tmp_path / "pretty.txt"
    source.write_bytes(b"-IAA")

    result = runner.invoke(app, ["cesr2pretty", str(source), "-o", str(output)])

    assert result.exit_code == 0, result.output
    assert "GenericMapGroup" in output.read_text(encoding="utf-8")
    source.write_bytes(b"-IAB")
    output.unlink()
    result = runner.invoke(app, ["cesr2pretty", str(source), "-o", str(output)])
    assert result.exit_code != 0
    assert "Truncated CESR group" in result.output
    assert not output.exists()


def test_pretty_cli_reads_stdin():
    pytest.importorskip("keri.core.mapping")

    result = runner.invoke(app, ["cesr2pretty"], input=b"-IAA\n")

    assert result.exit_code == 0, result.output
    assert "GenericMapGroup" in result.stdout
    assert "file line ending, not CESR" in result.stdout
