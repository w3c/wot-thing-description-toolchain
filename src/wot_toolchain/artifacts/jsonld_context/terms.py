"""The term that a slot gives a JSON key, and the JSON-LD words that term definitions share."""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass

from linkml_runtime.linkml_model.meta import SlotDefinition

LANGUAGE_MAP = "@language"
CONTAINERS = frozenset({LANGUAGE_MAP, "@id", "@index", "@set", "@list", "@graph", "@type"})

type Definition = str | dict[str, object]


@dataclass(frozen=True)
class Term:
    """What one slot says about a JSON key: the meaning of the key, and how its values are read."""

    key: str
    slot: SlotDefinition
    definition: Definition
    meaning: str

    @property
    def refines(self) -> bool:
        return bool(self.slot.usage_slot_name)


def strings(value: object) -> Iterator[str]:
    """Yield every string held in ``value``, a nesting of mappings and sequences."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for held in value.values():
            yield from strings(held)
    elif isinstance(value, Iterable):
        for held in value:
            yield from strings(held)
