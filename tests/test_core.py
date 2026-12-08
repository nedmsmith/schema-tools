"""Tests for core transformation framework."""

from schema_tools.core import FormatRegistry


def test_format_registry_list():
    """Test that CBOR is registered."""
    formats = FormatRegistry.list_formats()
    assert "cbor" in formats


def test_format_registry_get():
    """Test retrieving a registered format."""
    transformer = FormatRegistry.get("cbor")
    assert transformer is not None


def test_format_registry_unknown():
    """Test that unknown formats raise ValueError."""
    try:
        FormatRegistry.get("unknown_format")
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "unknown_format" in str(e)
