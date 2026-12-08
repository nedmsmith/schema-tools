"""Core transformation framework for schema-tools."""

from abc import ABC, abstractmethod
from typing import Any, Dict


class Transformer(ABC):
    """Base class for format transformers."""

    @abstractmethod
    def encode(self, data: Any) -> bytes:
        """Encode data to wire format."""
        pass

    @abstractmethod
    def decode(self, data: bytes) -> Any:
        """Decode data from wire format."""
        pass


class FormatRegistry:
    """Registry for format transformers."""

    _transformers: Dict[str, Transformer] = {}

    @classmethod
    def register(cls, name: str, transformer: Transformer) -> None:
        """Register a transformer for a format."""
        cls._transformers[name] = transformer

    @classmethod
    def get(cls, name: str) -> Transformer:
        """Get a transformer by name."""
        if name not in cls._transformers:
            raise ValueError(f"Unknown format: {name}")
        return cls._transformers[name]

    @classmethod
    def list_formats(cls) -> list[str]:
        """List all registered formats."""
        return list(cls._transformers.keys())
