"""CBOR encoding/decoding utilities."""

from typing import Any

import cbor2

from schema_tools.core import Transformer, FormatRegistry


class CborEncoder(Transformer):
    """Encode Python objects to CBOR format."""

    def encode(self, data: Any) -> bytes:
        """
        Encode Python data to CBOR bytes.

        Args:
            data: Python object (dict, list, str, int, etc.)

        Returns:
            CBOR-encoded bytes
        """
        return cbor2.dumps(data)

    def decode(self, data: bytes) -> Any:
        """Not used by encoder; see CborDecoder."""
        raise NotImplementedError("Use CborDecoder for decoding")


class CborDecoder(Transformer):
    """Decode CBOR format to Python objects."""

    def decode(self, data: bytes) -> Any:
        """
        Decode CBOR bytes to Python data.

        Args:
            data: CBOR-encoded bytes

        Returns:
            Decoded Python object
        """
        return cbor2.loads(data)

    def encode(self, data: Any) -> bytes:
        """Not used by decoder; see CborEncoder."""
        raise NotImplementedError("Use CborEncoder for encoding")


# Register with the format registry
FormatRegistry.register("cbor", CborEncoder())
