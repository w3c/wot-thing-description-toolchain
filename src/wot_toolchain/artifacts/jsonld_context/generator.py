"""JSON-LD context generator for WoT schemas, a subclass of the LinkML context generator."""

from dataclasses import dataclass, field
from functools import cached_property
from typing import Self

from linkml.generators.jsonldcontextgen import ContextGenerator
from linkml_runtime.linkml_model.meta import (
    LINKML,
    ClassDefinition,
    ClassDefinitionName,
    EnumDefinition,
    SchemaDefinition,
    SlotDefinition,
)
from linkml_runtime.utils.formatutils import underscore
from linkml_runtime.utils.rdf_terms import type_term
from rdflib import OWL, RDF, SKOS, XSD

from ...errors import SchemaError
from ...schema_utils import annotation_str_value
from .options import JsonLdContextOptions

_NO_TERM = object()
_STRING = "xsd:string"
# Values of these datatypes are left as JSON-LD reads them: a language tag stays possible on text, and
# a JSON number with a fraction would get the lexical form of a double, which is not a valid decimal.
_UNCOERCED_DATATYPES = frozenset({str(RDF.PlainLiteral), str(RDF.langString), str(XSD.decimal)})
_LANGUAGE_MAP = "@language"
_CONTAINERS = frozenset({_LANGUAGE_MAP, "@id", "@index", "@set", "@list", "@graph", "@type"})


@dataclass
class WotContextGenerator(ContextGenerator):
    """Emits a context whose terms expand instances to the triples that the ontology describes."""

    options: JsonLdContextOptions = field(default_factory=JsonLdContextOptions)
    _map_key_terms: dict[str, str] = field(default_factory=dict, init=False, repr=False)

    @classmethod
    def from_options(cls, schema: SchemaDefinition, options: JsonLdContextOptions) -> Self:
        """Build a generator for ``schema`` and its imports configured by ``options``."""
        return cls(schema, mergeimports=True, options=options)

    def visit_schema(self, *args: object, **kwargs: object) -> None:
        super().visit_schema(*args, **kwargs)
        # The LinkML metamodel describes schemas, not instances, so its prefix has no use in a context.
        self.emit_prefixes -= {prefix for prefix in self.emit_prefixes if self._is_metamodel(f"{prefix}:")}
        # Maps keyed by a property and terms scoped to a class are read only by JSON-LD 1.1 processors.
        self.context_body["@version"] = 1.1

    def end_schema(self, *args: object, **kwargs: object) -> str:
        for term, definition in self.context_body.items():
            if isinstance(definition, dict) and "@index" in definition:
                definition["@index"] = self._map_key_term(term, definition["@index"])
        return str(super().end_schema(*args, **kwargs))

    def _map_key_term(self, term: str, index: str) -> str:
        """Return the term of the map key slot that has the property ``index``, which coerces the keys of ``term``."""
        iri = str(self.namespaces.uri_for(index))
        if iri not in self._map_key_terms:
            raise SchemaError(
                f"term {term!r}: jsonld_index {index!r} is not the slot_uri of a slot that holds the key of a map."
            )
        return self._map_key_terms[iri]

    def visit_class(self, cls: ClassDefinition) -> bool:
        if self._is_metamodel(cls.class_uri) or cls.name in self._language_map_classes:
            return True
        return bool(super().visit_class(cls))

    def _build_scoped_context(self, cls: ClassDefinition) -> dict[str, object]:
        """Return the terms that ``cls`` coerces differently, leaving out the slots that hold enum values."""
        scoped: dict[str, object] = super()._build_scoped_context(cls)
        for name in (*cls.attributes, *cls.slot_usage):
            if name in self.schema.slots and self.schema.slots[name].range in self.schema.enums:
                # A class that narrows an enum slot to some of its strings restricts the values, not their kind.
                scoped.pop(underscore(name), None)
        return scoped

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

    @cached_property
    def _language_map_classes(self) -> frozenset[str]:
        """The names of the classes that only model the entries of a language map, which JSON-LD reads itself."""
        ranges_by_use: dict[bool, set[str]] = {True: set(), False: set()}
        for slot in self.schema.slots.values():
            is_language_map = annotation_str_value(slot, "jsonld_container") == _LANGUAGE_MAP
            ranges_by_use[is_language_map].update(self._class_ranges(slot))
        return frozenset(ranges_by_use[True] - ranges_by_use[False])

    def visit_slot(self, aliased_slot_name: str, slot: SlotDefinition) -> None:
        if slot.name not in self._slots_of_classes or slot.owner in self._language_map_classes:
            # No instance can hold a slot that no class has, or a slot of a language map entry, so it gets no term.
            return
        term = underscore(aliased_slot_name)
        before = self.context_body.get(term, _NO_TERM)
        skos_was_used = self.namespaces.prefix_for(SKOS) in self.emit_prefixes
        super().visit_slot(aliased_slot_name, slot)
        if not skos_was_used:
            # LinkML adds this prefix for the enum value objects that `_coerce_values` drops.
            self.emit_prefixes.discard(self.namespaces.prefix_for(SKOS))
        if term.startswith("@"):
            # A JSON-LD keyword cannot be redefined as a term; processors reject the whole context.
            self.context_body.pop(term, None)
        elif term in self.options.keyword_aliases:
            self.context_body[term] = self.options.keyword_aliases[term]
        elif slot.identifier and self._is_map_key(slot):
            self._emit_map_key_term(term, slot, before)
        elif not slot.usage_slot_name and isinstance(self.context_body.get(term), dict):
            self._coerce_values(self.context_body[term], slot)
            self._contain_values(self.context_body[term], slot)

    def _type_coercion(self, type_name: str) -> str | None:
        """Return the datatype that values of ``type_name`` are coerced to; an IRI type gives an IRI literal."""
        datatype = self.type_schemaview().induced_type(type_name).uri
        return None if str(self.namespaces.uri_for(datatype)) in _UNCOERCED_DATATYPES else str(datatype)

    def _coerce_values(self, definition: dict[str, object], slot: SlotDefinition) -> None:
        """Set the coercion of ``definition`` where it depends on the slot and not only on its type."""
        if slot.range in self.schema.enums:
            aliases = self._value_aliases(self.schema.enums[slot.range])
            definition["@type"] = "@vocab" if aliases else _STRING
            definition.pop("@context", None)
            if aliases:
                definition["@context"] = aliases
        elif slot.range in self.schema.classes:
            if self._is_metamodel(self.schema.classes[slot.range].class_uri):
                # Any value fits a metamodel class such as `linkml:Any`, so no coercion holds for all of them.
                definition.pop("@type", None)
        elif self._is_object_property(slot) and type_term(self.type_schemaview(), slot.range).kind.is_node:
            definition["@type"] = "@id"

    @staticmethod
    def _contain_values(definition: dict[str, object], slot: SlotDefinition) -> None:
        """Set the container that the ``jsonld_container`` or ``jsonld_index`` annotation of ``slot`` asks for."""
        container = annotation_str_value(slot, "jsonld_container")
        index = annotation_str_value(slot, "jsonld_index")
        if index and container:
            raise SchemaError(f"slot {slot.name!r} has both 'jsonld_index' and 'jsonld_container'; state one of them.")
        if index:
            # The keys of the map become values of the property `index` on the nodes that the map holds.
            definition["@container"], definition["@index"] = "@index", index
        elif container:
            if container not in _CONTAINERS:
                raise SchemaError(
                    f"slot {slot.name!r}: jsonld_container {container!r} is not one of {sorted(_CONTAINERS)}."
                )
            definition["@container"] = container
            if container == _LANGUAGE_MAP:
                # The values of a language map are language-tagged strings, not nodes.
                definition.pop("@type", None)

    @staticmethod
    def _value_aliases(enum: EnumDefinition) -> dict[str, str]:
        """Return the term per value of ``enum`` that names its ``meaning``, or nothing unless every value has one."""
        values = enum.permissible_values.values()
        return {str(value.text): str(value.meaning) for value in values} if all(v.meaning for v in values) else {}

    def _is_object_property(self, slot: SlotDefinition) -> bool:
        return any(str(self.namespaces.uri_for(iri)) == str(OWL.ObjectProperty) for iri in slot.implements)

    def _emit_map_key_term(self, term: str, slot: SlotDefinition, before: object) -> None:
        """Emit the term of an identifier whose value is the key of a JSON map, not the IRI of a node."""
        declared_uri = self._declared_slot_uri(slot)
        if declared_uri is not None:
            definition: dict[str, str] = {}
            self._build_element_id(definition, declared_uri)
            coercion = self._type_coercion(slot.range) if slot.range in self.schema.types else None
            if coercion:
                # Without a datatype, a key would get the default language of the instance.
                definition["@type"] = coercion
            self.context_body[term] = definition
            self._map_key_terms[str(self.namespaces.uri_for(declared_uri))] = term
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
