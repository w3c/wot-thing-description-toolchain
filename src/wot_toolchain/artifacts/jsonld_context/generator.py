"""JSON-LD context generator for WoT schemas, a subclass of the LinkML context generator."""

from copy import copy, deepcopy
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
from linkml_runtime.utils.formatutils import camelcase, underscore
from linkml_runtime.utils.schemaview import SchemaView
from linkml_runtime.utils.rdf_terms import type_term
from rdflib import OWL, RDF, SKOS, XSD

from ...errors import SchemaError
from ...schema_utils import annotation_str_value
from .options import JsonLdContextOptions

_STRING = "xsd:string"
# Values of these datatypes are left as JSON-LD reads them: a language tag stays possible on text, and
# a JSON number with a fraction would get the lexical form of a double, which is not a valid decimal.
_TEXT_DATATYPES = frozenset({str(RDF.PlainLiteral), str(RDF.langString)})
_UNCOERCED_DATATYPES = _TEXT_DATATYPES | {str(XSD.decimal)}
_LANGUAGE_MAP = "@language"
_CONTAINERS = frozenset({_LANGUAGE_MAP, "@id", "@index", "@set", "@list", "@graph", "@type"})


type _Definition = str | dict[str, object]


@dataclass(frozen=True)
class _Term:
    """What one slot says about a JSON key: the meaning of the key, and how its values are read."""

    key: str
    slot: SlotDefinition
    definition: _Definition
    meaning: str

    @property
    def refines(self) -> bool:
        return bool(self.slot.usage_slot_name)


def _metamodel_only_prefixes(schema: SchemaDefinition) -> frozenset[str]:
    """Return the prefixes that only the LinkML metamodel schemas imported by the file of ``schema`` declare."""
    if not schema.source_file:
        return frozenset()
    schemas = SchemaView(str(schema.source_file), merge_imports=False)
    declared: dict[bool, set[str]] = {True: set(), False: set()}
    for name in schemas.imports_closure():
        imported = schemas.schema_map[name]
        declared[str(imported.id).startswith(str(LINKML))].update(imported.prefixes)
    return frozenset(declared[True] - declared[False])


@dataclass
class WotContextGenerator(ContextGenerator):
    """Emits a context whose terms expand instances to the triples that the ontology describes."""

    options: JsonLdContextOptions = field(default_factory=JsonLdContextOptions)
    metamodel_prefixes: frozenset[str] = frozenset()
    _terms: dict[str, _Term] = field(default_factory=dict, init=False, repr=False)
    _class_scoped: dict[str, dict[str, _Term]] = field(default_factory=dict, init=False, repr=False)

    @classmethod
    def from_options(cls, schema: SchemaDefinition, options: JsonLdContextOptions) -> Self:
        """Build a generator for ``schema`` and its imports configured by ``options``."""
        return cls(schema, mergeimports=True, options=options, metamodel_prefixes=_metamodel_only_prefixes(schema))

    def visit_schema(self, *args: object, **kwargs: object) -> None:
        super().visit_schema(*args, **kwargs)
        # The LinkML metamodel describes schemas, not instances, so its prefix has no use in a context.
        self.emit_prefixes -= {prefix for prefix in self.emit_prefixes if self._is_metamodel(f"{prefix}:")}
        self.emit_prefixes -= self.metamodel_prefixes
        # Maps keyed by a property and terms scoped to a class are read only by JSON-LD 1.1 processors.
        self.context_body["@version"] = 1.1

    def end_schema(self, *args: object, **kwargs: object) -> str:
        self.context_body.update(self._root_terms())
        for class_name, terms in self._class_scoped.items():
            if self._is_left_out(self.schema.classes[class_name].class_uri):
                continue
            scoped = self.slot_class_maps.setdefault(camelcase(class_name), {}).setdefault("@context", {})
            scoped.update({key: self._define([term], {}, ()) for key, term in terms.items()})
        self._require_no_term_named_like_a_prefix()
        return str(super().end_schema(*args, **kwargs))

    def _require_no_term_named_like_a_prefix(self) -> None:
        """Reject a term or class whose key is a prefix name: a context key holds one of them, not both."""
        for key in (*self.context_body, *self.slot_class_maps):
            if key in self.emit_prefixes:
                raise SchemaError(
                    f"term {key!r} has the name of a prefix; in a JSON-LD context it would replace the prefix. "
                    "Rename the prefix or the term."
                )

    def _root_terms(self) -> dict[str, _Definition]:
        """Return the terms that hold wherever no scoped context says otherwise."""
        by_key: dict[str, list[_Term]] = {}
        for terms in self._terms_of_classes.values():
            for key, term in terms.items():
                by_key.setdefault(key, []).append(term)
        ambiguous = self._scope(self._with_descendants(self._root_classes()), own_only=True)
        for term in self._terms.values():
            if self._is_map_key_property(term):
                by_key.setdefault(term.key, []).append(term)
        terms_by_key = {
            key: ambiguous.get(key, terms)
            for key, terms in by_key.items()
            if key not in self._ambiguous_keys or key in ambiguous
        } | {key: terms for key, terms in ambiguous.items() if key not in by_key}
        return {
            key: self._define(terms, {}, ())
            for key, terms in terms_by_key.items()
            if not self._is_left_out(terms[0].meaning)
        }

    def _root_classes(self) -> list[str]:
        """Return the classes of the node that a document starts with; any class of the schema itself when alone."""
        if self.options.only_root_schema:
            return [str(name) for name, cls in self.schema.classes.items() if not self._is_left_out(cls.class_uri)]
        return [str(name) for name, cls in self.schema.classes.items() if cls.tree_root]

    def _is_left_out(self, curie: str | None) -> bool:
        """Return whether ``only_root_schema`` excludes the element named ``curie``."""
        if not self.options.only_root_schema or curie is None:
            return False
        own_namespace = str(self.namespaces.uri_for(f"{self.schema.default_prefix}:"))
        return not str(self.namespaces.uri_for(curie)).startswith(own_namespace)

    def _is_map_key_property(self, term: _Term) -> bool:
        """Return whether a ``jsonld_index`` annotation names the property of ``term`` and no class has its slot."""
        return term.meaning in self._map_key_properties and term.slot.name not in self._slots_of_classes

    @cached_property
    def _terms_of_classes(self) -> dict[str, dict[str, _Term]]:
        """The term per JSON key of each class whose instances are nodes; what a class states beats what it refines."""
        result: dict[str, dict[str, _Term]] = {}
        for name, cls in self.schema.classes.items():
            if self._is_metamodel(cls.class_uri) or name in self._language_map_classes:
                continue
            terms = result.setdefault(str(name), {})
            for term in (self._terms[slot] for slot in cls.slots if slot in self._terms):
                held = terms.get(term.key)
                if held is None or (held.refines and not term.refines):
                    terms[term.key] = term
                elif held.meaning != term.meaning and held.refines == term.refines:
                    raise SchemaError(
                        f"class {name!r} has the key {term.key!r} twice, as {held.meaning!r} and as {term.meaning!r}."
                    )
        return result

    @cached_property
    def _ambiguous_keys(self) -> frozenset[str]:
        """The JSON keys that mean one thing in one class and another thing in another class."""
        meanings: dict[str, set[str]] = {}
        for terms in self._terms_of_classes.values():
            for key, term in terms.items():
                meanings.setdefault(key, set()).add(term.meaning)
        return frozenset(key for key, found in meanings.items() if len(found) > 1)

    def _define(self, terms: list[_Term], enclosing: dict[str, str], path: tuple[tuple[str, str], ...]) -> _Definition:
        """Return the definition of the key that ``terms`` share, with a scoped context for the nodes it holds.

        ``enclosing`` gives the meaning of each ambiguous key in the scoped context that this definition goes
        into; a context that says nothing new is left out, because a scoped context also holds for nested nodes.
        """
        first = next((term for term in terms if not term.refines), terms[0])
        if isinstance(first.definition, str):
            return first.definition
        definition = deepcopy(first.definition)
        if "@index" in definition:
            definition["@index"] = self._map_key_term(first, str(definition["@index"])).key
        scope = self._scope(self._with_descendants([name for term in terms for name in self._node_ranges(term.slot)]))
        meanings = {key: scoped[0].meaning for key, scoped in scope.items()}
        if meanings.items() <= enclosing.items():
            return definition
        step = (first.key, first.meaning)
        if step in path:
            raise SchemaError(
                f"key {first.key!r} ({first.meaning}) holds nodes that hold it again with other meanings of "
                f"{sorted(meanings)}; no scoped context can state both."
            )
        nested = {key: self._define(scoped, meanings, (*path, step)) for key, scoped in scope.items()}
        definition["@context"] = {**dict(definition.get("@context", {})), **nested}  # type: ignore[call-overload]
        return definition

    def _scope(self, class_names: set[str], *, own_only: bool = False) -> dict[str, list[_Term]]:
        """Return the terms per ambiguous key that nodes of ``class_names`` need; a key gets one meaning.

        ``own_only`` drops the terms that ``only_root_schema`` leaves out, which a context of own terms never states.

        Where a class states a key as its own attribute against a slot that the other classes share, the shared
        slot gets the key, and the attribute goes to the context scoped to the type of its class.
        """
        scope: dict[str, list[_Term]] = {}
        for name in sorted(class_names & self._terms_of_classes.keys()):
            for key, term in self._needs(name).items():
                if own_only and self._is_left_out(term.meaning):
                    continue
                held = scope.setdefault(key, [term])
                if held[0].meaning == term.meaning:
                    held.extend([term] if term not in held else [])
                elif self._is_attribute(term.slot) != self._is_attribute(held[0].slot):
                    attribute = term if self._is_attribute(term.slot) else held[0]
                    self._class_scoped.setdefault(str(attribute.slot.owner), {})[key] = attribute
                    if attribute is not term:
                        scope[key] = [term]
                else:
                    raise SchemaError(
                        f"key {key!r} means {held[0].meaning!r} in class {held[0].slot.owner!r} and {term.meaning!r} "
                        f"in class {name!r}, and one slot can hold both classes; no scoped context can state both."
                    )
        return scope

    def _needs(self, class_name: str) -> dict[str, _Term]:
        """Return the ambiguous keys of ``class_name``, and those that name the keys of the maps it holds."""
        terms = self._terms_of_classes[class_name]
        needs = {key: term for key, term in terms.items() if key in self._ambiguous_keys}
        for term in terms.values():
            if isinstance(term.definition, dict) and "@index" in term.definition:
                map_key = self._map_key_term(term, str(term.definition["@index"]))
                if map_key.key in self._ambiguous_keys:
                    if needs.setdefault(map_key.key, map_key).meaning != map_key.meaning:
                        raise SchemaError(
                            f"class {class_name!r}: the map {term.key!r} is keyed by {map_key.key!r} "
                            f"({map_key.meaning}), but the class has that key as {needs[map_key.key].meaning!r}."
                        )
        return needs

    def _map_key_term(self, term: _Term, index: str) -> _Term:
        """Return the term of the property ``index``, which coerces the keys of the map ``term``."""
        iri = str(self.namespaces.uri_for(index))
        found = {
            candidate.key: candidate
            for candidate in self._terms.values()
            if candidate.meaning == iri and isinstance(candidate.definition, dict)
        }
        if len(found) != 1:
            raise SchemaError(
                f"term {term.key!r}: jsonld_index {index!r} must be the slot_uri of slots under one name that "
                f"hold the key of a map; found {sorted(found) or 'none'}."
            )
        return next(iter(found.values()))

    def _node_ranges(self, slot: SlotDefinition) -> list[str]:
        """Return the classes whose nodes ``slot`` holds itself; a node referred to by its name is held elsewhere."""
        holders = (slot, *slot.any_of, *slot.exactly_one_of)
        embeds = any(holder.inlined or holder.inlined_as_list for holder in holders)
        return [name for name in self._class_ranges(slot) if embeds or not self._has_identifier(name)]

    def _has_identifier(self, class_name: str) -> bool:
        return any(self.schema.slots[name].identifier for name in self.schema.classes[class_name].slots)

    def _with_descendants(self, class_names: list[str]) -> set[str]:
        """Return the classes a node declared as one of ``class_names`` can be.

        JSON nodes carry no class, so a node is any descendant of its declared class, and a class that
        mixes another one in is any descendant of that mixin too.
        """
        found: set[str] = set()
        pending = list(class_names)
        while pending:
            ancestor = pending.pop()
            for name in map(str, self.schema.classes):
                if name not in found and ancestor in self._lineage(name):
                    found.add(name)
                    pending.extend(map(str, self.schema.classes[name].mixins))
        return found

    def _is_attribute(self, slot: SlotDefinition) -> bool:
        """Tell whether a class states ``slot`` itself, under the JSON key that the slot has."""
        owner = self.schema.classes.get(slot.owner)
        if owner is None or slot.usage_slot_name:
            return False
        key = slot.alias or slot.name
        return any((attribute.alias or name) == key for name, attribute in owner.attributes.items())

    def visit_class(self, cls: ClassDefinition) -> bool:
        if self._is_metamodel(cls.class_uri) or cls.name in self._language_map_classes:
            return True
        if self._is_left_out(cls.class_uri):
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
        """The names of the slots that a class has."""
        return frozenset(str(name) for cls in self.schema.classes.values() for name in cls.slots)

    @cached_property
    def _map_key_properties(self) -> frozenset[str]:
        """The properties that a ``jsonld_index`` annotation names for the keys of a map."""
        indexes = (annotation_str_value(slot, "jsonld_index") for slot in self.schema.slots.values())
        return frozenset(str(self.namespaces.uri_for(index)) for index in indexes if index)

    @cached_property
    def _language_map_classes(self) -> frozenset[str]:
        """The names of the classes that only model the entries of a language map, which JSON-LD reads itself."""
        ranges_by_use: dict[bool, set[str]] = {True: set(), False: set()}
        for slot in self.schema.slots.values():
            is_language_map = self._annotation(slot, "jsonld_container") == _LANGUAGE_MAP
            ranges_by_use[is_language_map].update(self._class_ranges(slot))
        return frozenset(ranges_by_use[True] - ranges_by_use[False])

    def visit_slot(self, aliased_slot_name: str, slot: SlotDefinition) -> None:
        meaning = str(self.namespaces.uri_for(slot.slot_uri))
        if slot.owner in self._language_map_classes or (
            slot.name not in self._slots_of_classes and meaning not in self._map_key_properties
        ):
            # No instance holds a slot that no class has, or a slot of a language map entry; it gets no term
            # unless it is the property that the keys of a map become values of.
            return
        key = underscore(aliased_slot_name)
        if key.startswith("@"):
            # A JSON-LD keyword cannot be redefined as a term; processors reject the whole context.
            return
        definition = self._definition(aliased_slot_name, slot)
        if keyword := self.options.keyword_aliases.get(key):
            definition = meaning = keyword
        elif slot.identifier and self._is_map_key(slot):
            definition = self._map_key_definition(slot)
        if definition:
            self._terms[str(slot.name)] = _Term(key, slot, definition, meaning)

    def _definition(self, aliased_slot_name: str, slot: SlotDefinition) -> _Definition | None:
        """Return what LinkML defines for ``slot`` read on its own, with the coercion and container of its values."""
        stated = copy(slot)
        # LinkML defines nothing for a slot that refines another one; the refinement may change every part.
        stated.usage_slot_name = None
        skos_was_used = self.namespaces.prefix_for(SKOS) in self.emit_prefixes
        super().visit_slot(aliased_slot_name, stated)
        if not skos_was_used:
            # LinkML adds this prefix for the enum value objects that `_coerce_values` drops.
            self.emit_prefixes.discard(self.namespaces.prefix_for(SKOS))
        definition: _Definition | None = self.context_body.pop(underscore(aliased_slot_name), None)
        if isinstance(definition, dict):
            self._coerce_values(definition, slot)
            self._contain_values(definition, slot)
            self._limit_default_language(definition, slot)
        return definition

    def _limit_default_language(self, definition: dict[str, object], slot: SlotDefinition) -> None:
        """Keep the default language of an instance away from the values of ``slot`` unless they are text."""
        if "@type" in definition or definition.get("@container") == _LANGUAGE_MAP or self._is_text(slot):
            return
        # JSON-LD gives the default language to every string of a term that states no coercion and no language.
        definition["@language"] = None

    def _is_text(self, slot: SlotDefinition) -> bool:
        """Return whether the values of ``slot`` are text that may carry a language tag."""
        if slot.range not in self.schema.types:
            return False
        datatype = self.type_schemaview().induced_type(slot.range).uri
        return str(self.namespaces.uri_for(datatype)) in _TEXT_DATATYPES

    def _annotation(self, slot: SlotDefinition, key: str) -> str | None:
        """Return the annotation ``key`` of ``slot``; a slot that refines another one keeps what it does not restate."""
        if (stated := annotation_str_value(slot, key)) is not None or not slot.usage_slot_name:
            return stated
        return annotation_str_value(self.schema.slots.get(slot.usage_slot_name), key)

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

    def _contain_values(self, definition: dict[str, object], slot: SlotDefinition) -> None:
        """Set the container that the ``jsonld_container`` or ``jsonld_index`` annotation of ``slot`` asks for."""
        container = self._annotation(slot, "jsonld_container")
        index = self._annotation(slot, "jsonld_index")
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

    def _map_key_definition(self, slot: SlotDefinition) -> _Definition | None:
        """Return the definition of an identifier whose value is the key of a JSON map, not the IRI of a node."""
        declared_uri = self._declared_slot_uri(slot)
        if declared_uri is None:
            return None
        definition: dict[str, object] = {}
        self._build_element_id(definition, declared_uri)
        coercion = self._type_coercion(slot.range) if slot.range in self.schema.types else None
        if coercion:
            # Without a datatype, a key would get the default language of the instance.
            definition["@type"] = coercion
        return definition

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
