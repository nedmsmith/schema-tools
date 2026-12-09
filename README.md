# schema-tools

Schema transformation tooling for CBOR, CDDL, CESR, and other serialization formats.

## Overview

`schema-tools` provides utilities for working with schema formats commonly used in IETF standards and security applications:

- **CBOR** (Concise Binary Object Representation) - RFC 8949
- **CDDL** (Concise Data Definition Language) - RFC 8610
- **CESR** (Compact Event Streaming Representation) - from KERI
- **x2y transformations** - Convert between authoring formats and wire formats

## Installation

```bash
pip install uv
uv sync
```

To install the `0.1.0a2` release from GitHub:

```bash
uv pip install 'schema-tools @ git+https://github.com/nedmsmith/schema-tools.git@v0.1.0a2'
```

For the CESR tools, install the `cesr` extra in an active Python 3.14 environment:

```bash
uv pip install 'schema-tools[cesr] @ git+https://github.com/nedmsmith/schema-tools.git@v0.1.0a2'
```

### CESR tools setup

Install `uv` and `libsodium` first. On macOS, Homebrew installs `libsodium`
system-wide:

```bash
brew install libsodium
```

On other platforms, install `libsodium` using the platform's package manager
and ensure the library is discoverable. From the project root (the directory
containing `pyproject.toml`), run:

```bash
make tools
source .venv-cesr/bin/activate
# On macOS with Homebrew:
export DYLD_LIBRARY_PATH="$(brew --prefix libsodium)/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
cesr2pretty examples/cesr/simple.cesr
```

`make tools` uses the lockfile to install the checkout and CESR dependencies
into a separate Python 3.14 environment. In a new shell, activate that
environment and, on macOS, set `DYLD_LIBRARY_PATH` again.

To exercise the examples from the project root, install the Ruby `cddl` and
`cbor-diag` tools and run:

```bash
gem install cddl -v 0.12.14
gem install cbor-diag -v 0.9.7
make examples
```

This sets up the tools, checks CBOR and CESR conversion and inspection against
the existing examples, and converts SHA-256 and Blake2b-512 SAID JSON examples to
CESR using a pinned `ietf-said` CDDL export. It requires `curl` and internet
access to download the export, verifies its checksum, and does not overwrite
the example files.

## Usage

### CESR implementation

The CESR tools depend on keripy (`keri`), currently pinned to `2.1.0.dev0`.
`json2cesr` uses keripy's mapper to encode JSON values; `cesr2pretty` uses
keripy's parsers and code tables to inspect them. The tables are used at
runtime, not copied into this project, although the inspector limits which
group types it supports.

These tools are therefore not an independent CESR implementation. Their
round-trip checks also use keripy and are not an independent interoperability
test.

### As a CLI Tool

```bash
schema-tools cbor encode --input data.json --output data.cbor
schema-tools cbor decode --input data.cbor
```

### CBOR diagnostic notation to CBOR

Install Ruby's `cbor-diag` (tested with version 0.9.7) and `cddl` (tested with
version 0.12.14) and ensure `diag2cbor.rb` and `cddl` are on `PATH`:

```bash
gem install cbor-diag -v 0.9.7
gem install cddl -v 0.12.14
diag2cbor examples/cbor/sensor.diag --schema examples/cbor/sensor.cddl -o sensor.cbor
# Equivalently: schema-tools diag2cbor examples/cbor/sensor.diag --schema examples/cbor/sensor.cddl
```

The wrapper uses `diag2cbor.rb` to convert diagnostic notation, then checks
the resulting binary CBOR with `cddl` before writing any output. The schema's
first rule is used unless `--rule` selects another. Omit the input file to read
stdin; omit `--output` to write binary CBOR to stdout. Errors and warnings go
to stderr.

Validated output must contain exactly one CBOR item; CBOR sequences are not
supported by this validation. The single-item check uses `cbor2` decoding,
which can reject registered tags with semantically invalid contents even if
the CDDL validator would accept them. For debugging, `--no-validate` explicitly
skips the schema check and permits sequences, with a warning. This validates
only what the supplied CDDL expresses; it does not verify digests against preimages.

### JSON to CESR prototype

After completing [CESR tools setup](#cesr-tools-setup):

`schema-tools json2cesr` provides the same command. It uses keripy's CESR 2.0
generic mapper for JSON objects, arrays, and values, including nested structures.
JSON objects are maps of string keys to values. The output is CESR text
(`qb64`), not JSON containing CESR strings. Conversion checks that
keripy can decode the output back to the original JSON value and rejects data
that does not round-trip faithfully. Keripy treats strings that parse as CESR
primitives as encoded primitives; other strings are encoded as text.

For an `ietf-said` algorithm/digest JSON object, use the explicit `--said-json`
mode to decode the unpadded base64url digest and encode it with the matching
CESR digest code:

```bash
json2cesr examples/cesr/said-sha-256.json --said-json \
  --schema said.cddl --rule said-cesr --output output.cesr
```

This mode supports `sha-256`, `sha-512`, `sha3-256`, `sha3-512`,
`blake2b-256`, `blake2b-512`, `blake2s-256`, `blake3-256`, and `blake3-512`.
It rejects unknown algorithms, noncanonical base64url, and incorrect digest
lengths. It converts the supplied digest; it does not calculate the digest or
check it against a preimage. Without `--said-json`, objects remain generic CESR
maps as before.

See [examples/cesr](examples/cesr/) for JSON inputs, generated CESR text, and
pretty-printed output. In the SAID and URN example, the standalone SAID is
encoded as a CESR primitive, while the URN is encoded as text; its embedded
SAID is not encoded as a separate primitive.

For CDDL validation, install Carsten Bormann's Ruby `cddl` tool (tested with
version 0.12.14) and make sure it is on `PATH`:

```bash
gem install cddl -v 0.12.14
json2cesr input.json --schema said.cddl --rule said-cesr --output output.cesr
```

Supply a local schema, for example the
[`ietf-said` CDDL export](https://github.com/WebOfTrust/ietf-said/blob/2d707658a0c7da78417eb1e5b1c80bc20c8142d3/exports/said.cddl).
Without `--rule`, the schema's first rule is used. Validation currently accepts
only output consisting of **one CESR primitive**: it passes that primitive's
exact encoded text to the CDDL validator as a JSON string. Maps, lists, and
other multi-part CESR output are not supported in validated mode. Validation
occurs before output is written; a mismatch, invalid schema, or unavailable
validator fails the command.

CDDL checks only what the supplied schema expresses. For example, the current
`said-cesr` rule checks code, length, and alphabet, but does not establish that
a digest was computed or encoded correctly. Neither conversion nor validation
performs KERI event-specific serialization or SAID derivation.

For debugging without schema validation, explicitly opt in:

```bash
json2cesr --no-validate input.json --output output.cesr
```

This warns on stderr. Root values other than objects use keripy's internal
generic-value serializer, which is tied to the pinned keripy prerelease.

### CESR inspection

With the same Python 3.14 and `cesr` extra, inspect a CESR text-domain file:

```bash
cesr2pretty examples/cesr/nested.cesr
# or: schema-tools cesr2pretty examples/cesr/nested.cesr
```

The output shows start-inclusive, end-exclusive byte offsets, original CESR
codes, group framing, labels, and decoded values. Input may also be supplied on
stdin; `--output` writes a file.
One final text-file line ending is accepted and displayed separately.
This initial inspector supports CESR 2.0 generic maps, lists, and unindexed
primitives, not binary-domain input or other CESR group types. It does not
perform CDDL schema validation.

For a KERI event, opt in to keripy's event-specific annotations:

```bash
cesr2pretty --keri-annot examples/cesr/keri-inception.cesr
```

This mode supports one CESR 2.x text-domain, fixed-field KERI event body,
without attachments. A final file newline is ignored. Binary CESR, generic
maps, and event streams are not supported in this mode. The example uses a
synthetic test key. Keripy generates the comments during inspection; they are
not recovered from the wire. This output does not include byte offsets and is
not CDDL or KERI event validation.

### As a Library

```python
from schema_tools.cbor import CborEncoder, CborDecoder

encoder = CborEncoder()
encoded = encoder.encode({"key": "value"})

decoder = CborDecoder()
decoded = decoder.decode(encoded)
```

## Project Structure

```
src/schema_tools/
├── core/           # Shared transformation framework
├── cbor/           # CBOR utilities and transformations
├── cddl/           # External CDDL validation
├── cesr/           # CESR conversion prototype
├── cli.py          # CLI entry point
└── __init__.py
```

## Development

```bash
# Install with dev dependencies
uv sync

# Run tests
pytest

# Run tests with coverage
pytest --cov=schema_tools
```

## License

[Apache License 2.0](LICENSE)
