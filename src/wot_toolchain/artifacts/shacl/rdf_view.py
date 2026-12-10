"""The schema as RDF sees it: what remains of a JSON-oriented schema once a document is read as triples."""

import re
from collections.abc import Iterator
from copy import deepcopy

from linkml_runtime.linkml_model import ClassDefinition, EnumDefinition, SchemaDefinition, SlotDefinition, TypeDefinition
from linkml_runtime.linkml_model.meta import AnonymousSlotExpression
from linkml_runtime.utils.rdf_terms import link_root
from linkml_runtime.utils.schemaview import SchemaView
from rdflib.namespace import OWL, RDF

from ...errors import GenerationError
from ...schema_utils import annotation_str_value, annotation_tag_value
from ..jsonschema.annotations import FLATTEN_SUBCLASSES
from ..jsonld_context.classes import holds_array

_ANY_URI = TypeDefinition(name="anyURI", uri="xsd:anyURI", base="str")


def rdf_view(schema: SchemaDefinition) -> SchemaDefinition:
    """Return a copy of ``schema`` that states only what holds for the RDF form of an instance."""
    view = with_flattened_subclasses(schema)
    lists = {slot.name for slot in _slot_definitions(view) if _is_list(view, slot)}
    _read_an_attribute_as_the_shared_slot_its_key_names(view)
    _read_language_maps_as_tagged_strings(view)
    _read_fixed_vocabulary_terms_as_their_iris(view)
    _read_other_vocabulary_terms_as_iris(view)
    _drop_what_names_no_term(view)
    _read_one_value_or_an_array_as_any_number_of_values(view)
    for slot in _slot_definitions(view):
        if slot.name in lists:
            # The context reads a JSON array as a list wherever its term is used, so a single value is a list of one.
            slot.multivalued = True
            slot.list_elements_ordered = True
    _read_a_literal_as_the_datatype_its_term_gives_it(view)
    _read_links_as_literals_unless_the_property_relates_nodes(view)
    _read_types_as_iris(view)
    for slot in _slot_definitions(view):
        # A map key names an entry in JSON; in RDF the entry is a node of its own, usually blank.
        slot.identifier = None
    # Prose belongs to the ontology; a shape only constrains.
    for element in (*view.classes.values(), *_slot_definitions(view)):
        element.description = None
        element.title = None
    return view


def _is_list(schema: SchemaDefinition, slot: SlotDefinition) -> bool:
    """Return whether the JSON-LD context reads ``slot`` as a list: a JSON array, not a map and not a free JSON value."""
    declared = schema.slots.get(slot.name, slot)
    is_map = any(annotation_str_value(d, key) for d in (slot, declared) for key in ("jsonld_container", "jsonld_index"))
    is_free_json = any(
        (cls := schema.classes.get(name)) is not None and cls.class_uri == "linkml:Any" for name in _ranges(slot)
    )
    return not is_map and not is_free_json and not _states_a_type(schema, slot) and holds_array(schema, slot)


def with_flattened_subclasses(schema: SchemaDefinition) -> SchemaDefinition:
    """Return a copy of ``schema`` where a class that flattens its subclasses states their slots too, as optional.

    A node that names no subclass may still use these properties.
    """
    flattened = deepcopy(schema)
    for parent in flattened.classes.values():
        if not annotation_tag_value(parent, FLATTEN_SUBCLASSES):
            continue
        for subclass in [cls for cls in flattened.classes.values() if cls.is_a == parent.name]:
            for name in subclass.slots:
                if name not in parent.slots:
                    parent.slots.append(name)
                    if name in subclass.slot_usage:
                        parent.slot_usage[name] = _optional(subclass.slot_usage[name])
            for name, attribute in subclass.attributes.items():
                if name not in parent.slots and name not in parent.attributes:
                    parent.attributes[name] = _optional(attribute)
    return flattened


def _optional(slot: SlotDefinition) -> SlotDefinition:
    """Return a copy of ``slot`` that no longer requires a value."""
    optional = deepcopy(slot)
    optional.required = None
    return optional


def _states_a_type(schema: SchemaDefinition, slot: SlotDefinition) -> bool:
    """Return whether ``slot`` states ``rdf:type``, which JSON-LD writes with a keyword and never as a list."""
    uri = schema.slots.get(slot.name, slot).slot_uri
    return bool(uri) and SchemaView(deepcopy(schema)).expand_curie(uri) == str(RDF.type)


def _read_an_attribute_as_the_shared_slot_its_key_names(schema: SchemaDefinition) -> None:
    """Give an attribute the property of the slot that a related class has under its JSON key.

    Where a value may be of either class, the context gives the key one term.
    """
    holders: dict[str, list[tuple[SlotDefinition, ClassDefinition]]] = {}
    for cls in schema.classes.values():
        for slot in (schema.slots[name] for name in cls.slots):
            holders.setdefault(slot.alias or slot.name, []).append((slot, cls))
    for cls in schema.classes.values():
        for name, attribute in cls.attributes.items():
            for stated, holder in holders.get(attribute.alias or name, []):
                if stated.slot_uri and _ancestors(schema, cls) & _ancestors(schema, holder):
                    attribute.slot_uri = stated.slot_uri


def _ancestors(schema: SchemaDefinition, cls: ClassDefinition) -> set[str]:
    """Return the names of the classes that ``cls`` extends, ``cls`` left out."""
    parents = [name for name in (cls.is_a, *cls.mixins) if name]
    return set(parents).union(*(_ancestors(schema, schema.classes[name]) for name in parents))


def _read_language_maps_as_tagged_strings(schema: SchemaDefinition) -> None:
    """Give each language map the range it has in RDF: one language-tagged string per entry."""
    for slot in _slot_definitions(schema):
        if annotation_str_value(slot, "jsonld_container") == "@language":
            slot.range = "langString"
            slot.inlined = None
            slot.inlined_as_list = None


def _read_fixed_vocabulary_terms_as_their_iris(schema: SchemaDefinition) -> None:
    """Fix a slot usage to the IRIs of the vocabulary terms it names: JSON spells them as strings, RDF does not."""
    for cls in schema.classes.values():
        for name, usage in cls.slot_usage.items():
            vocabulary = _vocabulary(schema, schema.slots.get(name, usage))
            if vocabulary is None:
                continue
            for alternative in usage.any_of:
                if not alternative.equals_string_in:
                    continue
                fixed = EnumDefinition(
                    name=f"{vocabulary.name}_{cls.name}",
                    permissible_values={term: vocabulary.permissible_values[term] for term in alternative.equals_string_in},
                )
                schema.enums[fixed.name] = fixed
                alternative.range = fixed.name
                alternative.equals_string_in = []


def _read_other_vocabulary_terms_as_iris(schema: SchemaDefinition) -> None:
    """Range the alternative to a vocabulary over IRIs: the context reads every value of the slot as a term."""
    for slot in schema.slots.values():
        vocabulary = _vocabulary(schema, slot)
        if vocabulary is None:
            continue
        for alternative in slot.any_of:
            if alternative.range != vocabulary.name:
                alternative.range = "uriorcurie"
                # The JSON pattern asks for a prefix; a word without one becomes a term of the default vocabulary.
                alternative.pattern = f"^(?!{re.escape(schema.prefixes[schema.default_prefix].prefix_reference)})"


def _vocabulary(schema: SchemaDefinition, slot: SlotDefinition) -> EnumDefinition | None:
    """Return the enum among the ranges of ``slot`` whose values all mean an IRI, if there is one."""
    for name in _ranges(slot):
        enum = schema.enums.get(name)
        if enum is not None and all(value.meaning for value in enum.permissible_values.values()):
            return enum
    return None


def _drop_what_names_no_term(schema: SchemaDefinition) -> None:
    """Remove the slots without ``slot_uri`` and the classes without ``class_uri``: JSON structure, not triples."""
    unnamed_slots = {name for name, slot in schema.slots.items() if not slot.slot_uri}
    unnamed_classes = {name for name, cls in schema.classes.items() if not cls.class_uri}
    for name in unnamed_slots:
        del schema.slots[name]
    for name in unnamed_classes:
        del schema.classes[name]
    for cls in schema.classes.values():
        cls.slots = [name for name in cls.slots if name not in unnamed_slots]
        for name in unnamed_slots & cls.slot_usage.keys():
            del cls.slot_usage[name]
        for name in [name for name, attribute in cls.attributes.items() if not attribute.slot_uri]:
            del cls.attributes[name]
    for slot in _slot_definitions(schema):
        if dangling := _ranges(slot) & unnamed_classes:
            raise GenerationError(
                f"slot {slot.name!r} ranges over {sorted(dangling)}, which has no class_uri and so no form in RDF."
            )


def _read_one_value_or_an_array_as_any_number_of_values(schema: SchemaDefinition) -> None:
    """Make each "one value or an array of them" slot multivalued: both spellings give the same triples."""
    for slot in _slot_definitions(schema):
        for alternatives in (slot.exactly_one_of, slot.any_of):
            if (one := _the_one_of_one_or_many(alternatives)) is None:
                continue
            # The range a slot declares stands; an alternative of a slot usage may only spell its JSON form.
            declared = schema.slots.get(slot.name, slot)
            for name in ("range", "pattern", "none_of", "inlined", "inlined_as_list"):
                if (value := getattr(one, name)) and not (name == "range" and (slot.range or declared.range)):
                    setattr(slot, name, value)
            # One value is one member, so an array that may not be empty leaves no spelling without a member.
            if any(alternative.minimum_cardinality for alternative in alternatives):
                slot.minimum_cardinality = 1
            slot.multivalued = True
            alternatives.clear()


def _the_one_of_one_or_many(alternatives: list[AnonymousSlotExpression]) -> AnonymousSlotExpression | None:
    """Return the single-valued alternative if ``alternatives`` are one value of a range or many of the same."""
    if len(alternatives) != 2 or alternatives[0].range != alternatives[1].range:
        return None
    one = [alternative for alternative in alternatives if not alternative.multivalued]
    return one[0] if len(one) == 1 else None


def _read_links_as_literals_unless_the_property_relates_nodes(schema: SchemaDefinition) -> None:
    """Range a link-valued slot over ``xsd:anyURI`` literals, unless the slot implements ``owl:ObjectProperty``.

    The same reading as the ontology, where such a slot is a datatype property, and as the JSON-LD context,
    which coerces its values to ``xsd:anyURI`` and to ``@id`` only for an object property.
    """
    types = SchemaView(deepcopy(schema))
    for slot in _slot_definitions(schema):
        declared = schema.slots.get(slot.name, slot)
        if any(types.expand_curie(term) == str(OWL.ObjectProperty) for term in (*slot.implements, *declared.implements)):
            continue
        if _vocabulary(schema, declared) is not None:
            # The context reads every value of such a slot as a vocabulary term, so a link stays an IRI.
            continue
        for expression in (slot, *slot.any_of, *slot.exactly_one_of):
            if expression.range in schema.types and link_root(types, expression.range):
                schema.types.setdefault(_ANY_URI.name, deepcopy(_ANY_URI))
                expression.range = _ANY_URI.name


def _read_a_literal_as_the_datatype_its_term_gives_it(schema: SchemaDefinition) -> None:
    """Drop the datatype a class narrows a slot to: the context coerces a term once, whichever class uses it."""
    for cls in schema.classes.values():
        for usage in cls.slot_usage.values():
            stated = schema.slots.get(usage.name)
            if stated and {usage.range, stated.range} <= schema.types.keys() and usage.range != stated.range:
                usage.range = None


def _read_types_as_iris(schema: SchemaDefinition) -> None:
    """Range each slot that states ``rdf:type`` over IRIs: RDF names a type, where JSON spells a word."""
    for slot in _slot_definitions(schema):
        if _states_a_type(schema, slot):
            slot.range = "uriorcurie"
            slot.pattern = None


def _ranges(slot: SlotDefinition) -> set[str]:
    """Return every range ``slot`` states, alternatives included."""
    alternatives = (*slot.any_of, *slot.exactly_one_of, *slot.all_of, *slot.none_of)
    return {expression.range for expression in (slot, *alternatives) if expression.range}


def _slot_definitions(schema: SchemaDefinition) -> Iterator[SlotDefinition]:
    """Yield every slot definition of ``schema``: top-level slots, class attributes and slot usages."""
    yield from schema.slots.values()
    for cls in schema.classes.values():
        yield from cls.attributes.values()
        yield from cls.slot_usage.values()
