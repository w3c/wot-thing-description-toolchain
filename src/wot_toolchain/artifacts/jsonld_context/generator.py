"""JSON-LD context generator for WoT schemas, a subclass of the LinkML context generator."""

from dataclasses import dataclass, field
from functools import cached_property
from typing import Self

from linkml.generators.jsonldcontextgen import ContextGenerator
from linkml_runtime.linkml_model.meta import (
    LINKML,
    ClassDefinition,
    ClassDefinitionName,
    SchemaDefinition,
    SlotDefinition,
)
from linkml_runtime.utils.formatutils import underscore

from .options import JsonLdContextOptions

_NO_TERM = object()


@dataclass
class WotContextGenerator(ContextGenerator):
    """Emits a context whose terms expand instances to the triples that the ontology describes."""

    options: JsonLdContextOptions = field(default_factory=JsonLdContextOptions)

    @classmethod
    def from_options(cls, schema: SchemaDefinition, options: JsonLdContextOptions) -> Self:
        """Build a generator for ``schema`` and its imports configured by ``options``."""
        return cls(schema, mergeimports=True, options=options)

    def visit_schema(self, *args: object, **kwargs: object) -> None:
        super().visit_schema(*args, **kwargs)
        # The LinkML metamodel describes schemas, not instances, so its prefix has no use in a context.
        self.emit_prefixes -= {prefix for prefix in self.emit_prefixes if self._is_metamodel(f"{prefix}:")}

    def visit_class(self, cls: ClassDefinition) -> bool:
        if self._is_metamodel(cls.class_uri):
            return True
        return bool(super().visit_class(cls))

    def _is_metamodel(self, curie: str | None) -> bool:
        """Return whether ``curie`` names a term of the LinkML metamodel."""
        return curie is not None and str(self.namespaces.uri_for(curie)).startswith(str(LINKML))

    @cached_property
    def _slots_of_classes(self) -> frozenset[str]:
        """The names of the slots that a class has, each also under the name of the slot that it refines."""
        own = {str(name) for cls in self.schema.classes.values() for name in cls.slots}
        refined = {
            str(self.schema.slots[name].usage_slot_name) for name in own if self.schema.slots[name].usage_slot_name
        }
        return frozenset(own | refined)

    def visit_slot(self, aliased_slot_name: str, slot: SlotDefinition) -> None:
        if slot.name not in self._slots_of_classes:
            # No instance can hold a slot that no class has, so it gets no term.
            return
        term = underscore(aliased_slot_name)
        before = self.context_body.get(term, _NO_TERM)
        super().visit_slot(aliased_slot_name, slot)
        if term.startswith("@"):
            # A JSON-LD keyword cannot be redefined as a term; processors reject the whole context.
            self.context_body.pop(term, None)
        elif term in self.options.keyword_aliases:
            self.context_body[term] = self.options.keyword_aliases[term]
        elif slot.identifier and self._is_map_key(slot):
            self._emit_map_key_term(term, slot, before)

    def _emit_map_key_term(self, term: str, slot: SlotDefinition, before: object) -> None:
        """Emit the term of an identifier whose value is the key of a JSON map, not the IRI of a node."""
        declared_uri = self._declared_slot_uri(slot)
        if declared_uri is not None:
            definition: dict[str, str] = {}
            self._build_element_id(definition, declared_uri)
            self.context_body[term] = definition
        elif before is _NO_TERM:
            del self.context_body[term]
        else:
            self.context_body[term] = before

    def _declared_slot_uri(self, slot: SlotDefinition) -> str | None:
        """Return the ``slot_uri`` that the schema states for an attribute; LinkML fills in a default otherwise."""
        owner = self.schema.classes.get(slot.owner)
        attribute = owner.attributes.get(slot.alias or slot.name) if owner else None
        return attribute.slot_uri if attribute else None

    def _is_map_key(self, identifier: SlotDefinition) -> bool:
        """Return whether a slot holds the class of ``identifier`` as a map keyed by that identifier."""
        return any(
            slot.multivalued and slot.inlined and not slot.inlined_as_list and identifier.owner in self._lineage(range_)
            for slot in self.schema.slots.values()
            for range_ in self._class_ranges(slot)
        )

    def _class_ranges(self, slot: SlotDefinition) -> list[str]:
        expressions = [slot, *slot.any_of, *slot.exactly_one_of, *slot.all_of]
        return [expression.range for expression in expressions if expression.range in self.schema.classes]

    def _lineage(self, class_name: str) -> set[str]:
        """Return ``class_name`` and the classes it inherits from."""
        lineage: set[str] = set()
        pending: list[str | ClassDefinitionName] = [class_name]
        while pending:
            name = str(pending.pop())
            if name not in lineage:
                lineage.add(name)
                parent = self.schema.classes[name]
                pending.extend([*parent.mixins, *([parent.is_a] if parent.is_a else [])])
        return lineage
