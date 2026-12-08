"""Pytest configuration and fixtures."""

import pytest


@pytest.fixture
def sample_data():
    """Sample data for testing."""
    return {
        "name": "test",
        "value": 42,
        "items": [1, 2, 3],
        "nested": {"key": "value"},
    }
