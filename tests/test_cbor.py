"""Tests for CBOR encoding/decoding."""

from schema_tools.cbor import CborEncoder, CborDecoder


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
