"""Typed options for JSON-LD context generation."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class JsonLdContextOptions:
    """The choices of JSON-LD context generation; the defaults add nothing to what the schema states."""

    # Terms that stand for a JSON-LD keyword, e.g. {"id": "@id"}; the slot of that name gets no IRI of its own.
    keyword_aliases: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
