"""Tests for CESR conversion, validation, and inspection."""

import base64
import hashlib
import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from schema_tools.cesr import json_to_cesr, said_json_to_cesr
from schema_tools.cesr.pretty import cesr_to_keri_annotation, cesr_to_pretty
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


@pytest.mark.parametrize(
    ("name", "digest"),
    [
        ("said-sha-256", hashlib.sha256(b"abc\n").digest()),
        ("said-blake2b-512", hashlib.blake2b(b"abc\n").digest()),
    ],
)
def test_said_json_encodes_known_digest_examples(name, digest):
    coring = pytest.importorskip("keri.core.coring")
    data = json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))
    expected = (EXAMPLES / f"{name}.cesr").read_bytes().rstrip(b"\n")

    encoded = said_json_to_cesr(data)

    assert encoded == expected
    assert coring.Matter(qb64b=encoded).raw == digest
    assert json_to_cesr(data).startswith(b"-I")


@pytest.mark.parametrize(
    ("algorithm", "code", "length"),
    [
        ("blake3-256", "E", 32),
        ("blake2b-256", "F", 32),
        ("blake2s-256", "G", 32),
        ("sha3-256", "H", 32),
        ("sha-256", "I", 32),
        ("blake3-512", "0D", 64),
        ("blake2b-512", "0E", 64),
        ("sha3-512", "0F", 64),
        ("sha-512", "0G", 64),
    ],
)
def test_said_json_selects_matching_cesr_digest_code(algorithm, code, length):
    coring = pytest.importorskip("keri.core.coring")
    digest = bytes(range(length))
    data = {
        "hash-alg-id": algorithm,
        "hash-value": base64.urlsafe_b64encode(digest).decode("ascii").rstrip("="),
    }

    encoded = said_json_to_cesr(data)
    material = coring.Matter(qb64b=encoded)

    assert material.code == code
    assert material.raw == digest


@pytest.mark.skipif(shutil.which("cddl") is None, reason="cddl executable not installed")
def test_cli_said_json_checks_encoded_primitive(tmp_path):
    pytest.importorskip("keri.core.coring")
    schema = tmp_path / "schema.cddl"
    output = tmp_path / "output.cesr"
    schema.write_text('root = "I" .cat (tstr .size 43)\n', encoding="utf-8")
    source = EXAMPLES / "said-sha-256.json"

    result = runner.invoke(
        app, ["json2cesr", str(source), "--said-json", "--schema", str(schema),
              "-o", str(output)]
    )

    assert result.exit_code == 0, result.output
    assert output.read_bytes() == (EXAMPLES / "said-sha-256.cesr").read_bytes().rstrip(b"\n")
    schema.write_text('root = "not-a-said"\n', encoding="utf-8")
    result = runner.invoke(
        app, ["json2cesr", str(source), "--said-json", "--schema", str(schema),
              "-o", str(output)]
    )
    assert result.exit_code != 0
    assert "CDDL validation failed" in result.stderr
    assert output.read_bytes() == (EXAMPLES / "said-sha-256.cesr").read_bytes().rstrip(b"\n")


@pytest.mark.parametrize(
    "data",
    [
        "7eqv8_F3StKIhnN3DG1kCX45G8Ni19b7NJgt3w79GMs",
        {"hash-alg-id": "unknown", "hash-value": "AA"},
        {"hash-alg-id": "sha-256"},
        {"hash-alg-id": "sha-256", "hash-value": None},
        {"hash-alg-id": "sha-256", "hash-value": "AA="},
        {"hash-alg-id": "sha-256", "hash-value": "A"},
        {"hash-alg-id": "sha-256",
         "hash-value": "7eqv8_F3StKIhnN3DG1kCX45G8Ni19b7NJgt3w79GMt"},
        {"hash-alg-id": "sha-256", "hash-value": "AA"},
        {"hash-alg-id": "sha-256",
         "hash-value": base64.urlsafe_b64encode(bytes(33)).decode("ascii").rstrip("=")},
        {"hash-alg-id": "sha-256", "hash-value": "AA", "extra": 1},
    ],
)
def test_cli_said_json_rejects_bad_input_without_writing(tmp_path, data):
    pytest.importorskip("keri.core.coring")
    source = tmp_path / "input.json"
    output = tmp_path / "output.cesr"
    source.write_text(json.dumps(data), encoding="utf-8")

    result = runner.invoke(
        app, ["json2cesr", str(source), "--said-json", "--no-validate", "-o", str(output)]
    )

    assert result.exit_code != 0
    assert "Error:" in result.stderr
    assert not output.exists()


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


def test_keri_annotation_cli_preserves_event_and_annotates_fields():
    annotating = pytest.importorskip("keri.core.annotating")
    event = (EXAMPLES / "keri-inception.cesr").read_bytes()

    result = runner.invoke(app, ["cesr2pretty", "--keri-annot"], input=event)

    assert result.exit_code == 0, result.output
    assert "Key Event Counter FixBodyGroup" in result.stdout
    assert "'t' message type Ilker Tag3 Ilk=icp" in result.stdout
    assert "'k' Signing Key List Counter" in result.stdout
    assert annotating.denot(result.stdout) == event.rstrip(b"\n")
    assert not result.stdout.endswith("\n\n")


def test_keri_annotation_supports_interaction_with_seal():
    eventing = pytest.importorskip("keri.core.eventing")
    annotating = pytest.importorskip("keri.core.annotating")
    signing = pytest.importorskip("keri.core.signing")
    kering = pytest.importorskip("keri.kering")
    signer = signing.Signer(raw=bytes(range(32)))
    inception = eventing.incept(keys=[signer.verfer.qb64], kind=kering.Kinds.cesr)
    event = eventing.interact(
        pre=inception.pre, dig=inception.said, kind=kering.Kinds.cesr,
        data=[{"d": inception.said}],
    )

    annotation = cesr_to_keri_annotation(event.raw)

    assert "Ilk=ixn" in annotation
    assert "seal Sealer" in annotation
    assert annotating.denot(annotation) == event.raw


def test_keri_annotation_cli_writes_output_for_crlf_input(tmp_path):
    annotating = pytest.importorskip("keri.core.annotating")
    event = (EXAMPLES / "keri-inception.cesr").read_bytes().rstrip(b"\n")
    source = tmp_path / "input.cesr"
    output = tmp_path / "annotation.txt"
    source.write_bytes(event + b"\r\n")

    result = runner.invoke(app, ["cesr2pretty", str(source), "--keri-annot", "-o", str(output)])

    assert result.exit_code == 0, result.output
    annotation = output.read_text(encoding="utf-8")
    assert annotating.denot(annotation) == event
    assert annotation.endswith("\n") and not annotation.endswith("\n\n")


def test_keri_annotation_rejects_lossy_annotator_output(monkeypatch):
    annotating = pytest.importorskip("keri.core.annotating")
    event = (EXAMPLES / "keri-inception.cesr").read_bytes()
    monkeypatch.setattr(annotating, "annot", lambda data: "-FAu # incomplete\n")

    with pytest.raises(ValueError, match="did not preserve the complete CESR event"):
        cesr_to_keri_annotation(event)


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "Empty CESR"),
        (b"\xff", "text-domain"),
        (b"-IAA", "fixed-field event body"),
        (b"-FAA", "Cannot annotate KERI event"),
    ],
)
def test_keri_annotation_rejects_unsupported_input(data, message):
    pytest.importorskip("keri.core.annotating")

    with pytest.raises(ValueError, match=message):
        cesr_to_keri_annotation(data)


def test_keri_annotation_rejects_bad_frames_and_preserves_output(tmp_path):
    pytest.importorskip("keri.core.annotating")
    event = (EXAMPLES / "keri-inception.cesr").read_bytes().rstrip(b"\n")
    source = tmp_path / "input.cesr"
    output = tmp_path / "annotation.txt"
    output.write_text("existing", encoding="utf-8")

    for data in (event[:-4], event + b"-KAA", b"-FAv" + event[4:]):
        source.write_bytes(data)
        result = runner.invoke(
            app, ["cesr2pretty", str(source), "--keri-annot", "-o", str(output)]
        )
        assert result.exit_code != 0
        assert "exactly one complete KERI event" in result.stderr
        assert output.read_text(encoding="utf-8") == "existing"


def test_keri_annotation_rejects_non_keri_and_unsupported_event_type():
    pytest.importorskip("keri.core.annotating")
    event = (EXAMPLES / "keri-inception.cesr").read_bytes().rstrip(b"\n")

    with pytest.raises(ValueError, match="requires a KERI 2.x event"):
        cesr_to_keri_annotation(event.replace(b"KERI", b"ACDC", 1))
    with pytest.raises(ValueError, match="Unexpected message type"):
        cesr_to_keri_annotation(event.replace(b"Xicp", b"Xrct", 1))
