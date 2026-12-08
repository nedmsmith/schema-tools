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

## Usage

### As a CLI Tool

```bash
schema-tools cbor encode --input data.json --output data.cbor
schema-tools cbor decode --input data.cbor
schema-tools cddl validate --schema schema.cddl --input data.cbor
```

### JSON to CESR prototype

After completing [CESR tools setup](#cesr-tools-setup):

```bash
json2cesr --no-validate input.json --output output.cesr
```

`schema-tools json2cesr` provides the same command. It uses keripy's CESR 2.0
generic mapper for JSON objects, arrays, and values, including nested structures.
JSON objects are maps of string keys to values. The output is CESR text
(`qb64`), not JSON containing CESR strings. Conversion checks that
keripy can decode the output back to the original JSON value and rejects data
that does not round-trip faithfully. Keripy treats strings that parse as CESR
primitives as encoded primitives; other strings are encoded as text.

See [examples/cesr](examples/cesr/) for JSON inputs, generated CESR text, and
pretty-printed output. In the SAID and URN example, the standalone SAID is
encoded as a CESR primitive, while the URN is encoded as text; its embedded
SAID is not encoded as a separate primitive.

This prototype does **not** validate against CDDL or perform KERI event-specific
serialization or SAID derivation. `--no-validate` is required and the command
warns on stderr; use the output only for debugging. Root values other than
objects use keripy's internal generic-value serializer, which is tied to the
pinned keripy prerelease.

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
├── cddl/           # CDDL support (future)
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
