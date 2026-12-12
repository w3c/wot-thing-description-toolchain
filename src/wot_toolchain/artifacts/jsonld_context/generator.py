"""JSON-LD context generator for WoT schemas, a subclass of the LinkML context generator."""

import json
from copy import copy
from dataclasses import dataclass, field
from functools import cached_property
from typing import Self

from linkml.generators.jsonldcontextgen import ContextGenerator
from linkml_runtime.linkml_model.meta import LINKML, ClassDefinition, SchemaDefinition, SlotDefinition
from linkml_runtime.utils.formatutils import underscore
from linkml_runtime.utils.rdf_terms import type_term
from rdflib import OWL, RDF, XSD

from ...errors import SchemaError
from ...schema_utils import annotation_str_value
from .classes import class_ranges, declared_slot_uri, holds_array, is_map_key, value_aliases
from ..metadata import schema_metadata
from .options import JsonLdContextOptions
from .scopes import TermScopes
from .terms import CONTAINERS, LANGUAGE_MAP, Definition, Term, strings

# Values of these datatypes are left as JSON-LD reads them: a language tag stays possible on text, and
# a JSON number with a fraction would get the lexical form of a double, which is not a valid decimal.
_TEXT_DATATYPES = frozenset({str(RDF.PlainLiteral), str(RDF.langString)})
# JSON states these datatypes itself; a coercion would relabel a value of any other JSON type as one of them.
_JSON_DATATYPES = frozenset({str(XSD.string), str(XSD.boolean)})
# Text may carry a language tag; a boolean is no string, so a default language has nothing to tag.
_LANGUAGE_FREE_DATATYPES = _TEXT_DATATYPES | {str(XSD.boolean)}
_UNCOERCED_DATATYPES = _TEXT_DATATYPES | _JSON_DATATYPES | {str(XSD.decimal)}


@dataclass
class WotContextGenerator(ContextGenerator):
    """Emits a context whose terms expand instances to the triples that the ontology describes."""

    options: JsonLdContextOptions = field(default_factory=JsonLdContextOptions)
    _terms: dict[str, Term] = field(default_factory=dict, init=False, repr=False)

    @classmethod
    def from_options(cls, schema: SchemaDefinition, options: JsonLdContextOptions) -> Self:
        """Build a generator for ``schema`` and its imports configured by ``options``."""
        return cls(schema, mergeimports=True, fix_multivalue_containers=True, options=options)

    def visit_schema(self, *args: object, **kwargs: object) -> None:
        super().visit_schema(*args, **kwargs)
        # Maps keyed by a property and terms scoped to a class are read only by JSON-LD 1.1 processors.
        self.context_body["@version"] = 1.1

    def end_schema(self, *args: object, **kwargs: object) -> str:
        self.context_body.update(self._root_terms())
        self.emit_prefixes &= self._used_prefixes() | {self.default_ns, *self.schema.emit_prefixes}
        self._require_no_term_named_like_a_prefix()
        document = json.loads(str(super().end_schema(*args, **kwargs)))
        return json.dumps(schema_metadata(self.schema) | document, indent=3)

    def _used_prefixes(self) -> set[str]:
        """Return the prefixes of the compact IRIs in the definitions of the context."""
        return {text.partition(":")[0] for text in strings([self.context_body, self.slot_class_maps])}

    def _require_no_term_named_like_a_prefix(self) -> None:
        """Reject a term or class whose key is a prefix name: a context key holds one of them, not both."""
        for key in (*self.context_body, *self.slot_class_maps):
            if key in self.emit_prefixes:
                raise SchemaError(
                    f"term {key!r} has the name of a prefix; in a JSON-LD context it would replace the prefix. "
                    "Rename the prefix or the term."
                )

    def _root_terms(self) -> dict[str, Definition]:
        """Return the terms that hold wherever no scoped context says otherwise."""
        scopes = TermScopes(
            schema=self.schema,
            terms=self._terms,
            node_classes=self._node_classes(),
            expand=lambda curie: str(self.namespaces.uri_for(curie)),
            is_left_out=self._is_left_out,
        )
        map_key_terms = [term for term in self._terms.values() if self._is_map_key_property(term)]
        return scopes.root_terms(self._root_classes(), map_key_terms)

    def _node_classes(self) -> list[str]:
        """Return the names of the classes whose instances are nodes."""
        return [
            str(name)
            for name, cls in self.schema.classes.items()
            if not self._is_metamodel(cls.class_uri) and name not in self._language_map_classes
        ]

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

    def _is_map_key_property(self, term: Term) -> bool:
        """Return whether a ``jsonld_index`` annotation names the property of ``term`` and no class has its slot."""
        return term.meaning in self._map_key_properties and term.slot.name not in self._slots_of_classes

    def visit_class(self, cls: ClassDefinition) -> bool:
        if self._is_metamodel(cls.class_uri) or cls.name in self._language_map_classes:
            return True
        if self._is_left_out(cls.class_uri):
            return True
        return bool(super().visit_class(cls))

    def _build_scoped_context(self, cls: ClassDefinition) -> dict[str, object]:
        """Return no terms: a context scoped to a class applies only to a node that states the class with @type."""
        return {}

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
            is_language_map = self._annotation(slot, "jsonld_container") == LANGUAGE_MAP
            ranges_by_use[is_language_map].update(class_ranges(self.schema, slot))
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
        elif slot.identifier and is_map_key(self.schema, slot):
            definition = self._map_key_definition(slot)
        if definition:
            self._terms[str(slot.name)] = Term(key, slot, definition, meaning)

    def _definition(self, aliased_slot_name: str, slot: SlotDefinition) -> Definition | None:
        """Return what LinkML defines for ``slot`` read on its own, with the coercion and container of its values."""
        stated = copy(slot)
        # LinkML defines nothing for a slot that refines another one; the refinement may change every part.
        stated.usage_slot_name = None
        super().visit_slot(aliased_slot_name, stated)
        definition: Definition | None = self.context_body.pop(underscore(aliased_slot_name), None)
        if isinstance(definition, dict):
            self._coerce_values(definition, slot)
            self._keep_json_datatype(definition)
            self._contain_values(definition, slot)
            self._limit_default_language(definition, slot)
        return definition

    def _keep_json_datatype(self, definition: dict[str, object]) -> None:
        """Drop the coercion to a datatype that JSON states itself, so a value keeps the datatype it is written in."""
        coercion = definition.get("@type")
        if not isinstance(coercion, str) or coercion.startswith("@"):
            return
        if str(self.namespaces.uri_for(coercion)) in _JSON_DATATYPES:
            del definition["@type"]

    def _limit_default_language(self, definition: dict[str, object], slot: SlotDefinition) -> None:
        """Keep the default language of an instance away from the strings of ``slot`` unless they are text."""
        datatype = self._datatype(slot)
        if "@type" in definition or definition.get("@container") == LANGUAGE_MAP or datatype in _LANGUAGE_FREE_DATATYPES:
            return
        # JSON-LD gives the default language to every string of a term that states no coercion and no language.
        definition["@language"] = None

    def _datatype(self, slot: SlotDefinition) -> str | None:
        """Return the datatype of the values of ``slot``, none when its range is not a type."""
        if slot.range not in self.schema.types:
            return None
        return str(self.namespaces.uri_for(self.type_schemaview().induced_type(slot.range).uri))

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
            aliases = value_aliases(self.schema.enums[slot.range])
            definition.pop("@type", None)
            definition.pop("@context", None)
            if aliases:
                definition["@type"], definition["@context"] = "@vocab", aliases
        elif aliases := self._alternative_aliases(slot):
            # A vocabulary open to other terms: the listed values keep their aliases, any other is a term too.
            definition.pop("@type", None)
            definition["@type"] = "@vocab"
            definition["@context"] = aliases
        elif slot.range in self.schema.classes:
            if self._is_metamodel(self.schema.classes[slot.range].class_uri):
                # Any JSON value fits a metamodel class such as `linkml:Any`; it is kept whole, as it is written.
                definition["@type"] = "@json"
                definition.pop("@container", None)
        elif self._is_object_property(slot) and type_term(self.type_schemaview(), slot.range).kind.is_node:
            definition["@type"] = "@id"

    def _alternative_aliases(self, slot: SlotDefinition) -> dict[str, str]:
        """Return the value aliases of the enum among the ``any_of`` alternatives of ``slot``, if one has them."""
        enums = (self.schema.enums[a.range] for a in slot.any_of if a.range in self.schema.enums)
        return next((aliases for enum in enums if (aliases := value_aliases(enum))), {})

    def _contain_values(self, definition: dict[str, object], slot: SlotDefinition) -> None:
        """Set the container of ``slot``: the one that an annotation asks for, or a list for a JSON array."""
        container = self._annotation(slot, "jsonld_container")
        index = self._annotation(slot, "jsonld_index")
        if index and container:
            raise SchemaError(f"slot {slot.name!r} has both 'jsonld_index' and 'jsonld_container'; state one of them.")
        if index:
            # The keys of the map become values of the property `index` on the nodes that the map holds.
            definition["@container"], definition["@index"] = "@index", index
        elif container:
            if container not in CONTAINERS:
                raise SchemaError(
                    f"slot {slot.name!r}: jsonld_container {container!r} is not one of {sorted(CONTAINERS)}."
                )
            definition["@container"] = container
            if container == LANGUAGE_MAP:
                # The values of a language map are language-tagged strings, not nodes.
                definition.pop("@type", None)
        elif self._is_ordered_array(definition, slot):
            # A set would lose the order of a JSON array. A term has one container wherever it is used,
            # so a single value is a list of one.
            definition["@container"] = "@list"

    def _is_ordered_array(self, definition: dict[str, object], slot: SlotDefinition) -> bool:
        """Return whether ``slot`` holds a JSON array that is neither a map nor kept whole as a JSON value."""
        is_plain = definition.get("@type") != "@json" and definition.get("@container", "@set") == "@set"
        return is_plain and holds_array(self.schema, slot)

    def _is_object_property(self, slot: SlotDefinition) -> bool:
        return any(str(self.namespaces.uri_for(iri)) == str(OWL.ObjectProperty) for iri in slot.implements)

    def _map_key_definition(self, slot: SlotDefinition) -> Definition | None:
        """Return the definition of an identifier whose value is the key of a JSON map, not the IRI of a node."""
        declared_uri = declared_slot_uri(self.schema, slot)
        if declared_uri is None:
            return None
        definition: dict[str, object] = {}
        self._build_element_id(definition, declared_uri)
        coercion = self._type_coercion(slot.range) if slot.range in self.schema.types else None
        if coercion:
            definition["@type"] = coercion
        self._limit_default_language(definition, slot)
        return definition
