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

## Usage

### As a CLI Tool

```bash
schema-tools cbor encode --input data.json --output data.cbor
schema-tools cbor decode --input data.cbor
schema-tools cddl validate --schema schema.cddl --input data.cbor
```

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
├── cesr/           # CESR support (future)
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

MIT
