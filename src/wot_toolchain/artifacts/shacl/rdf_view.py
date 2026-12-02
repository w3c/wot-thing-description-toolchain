"""The schema as RDF sees it: what remains of a JSON-oriented schema once a document is read as triples."""

from collections.abc import Iterator
from copy import deepcopy

from linkml_runtime.linkml_model import SchemaDefinition, SlotDefinition


def rdf_view(schema: SchemaDefinition) -> SchemaDefinition:
    """Return a copy of ``schema`` that states only what holds for the RDF form of an instance."""
    view = deepcopy(schema)
    for slot in _slot_definitions(view):
        # "Not empty" on an optional slot; SHACL would read it as mandatory.
        if slot.minimum_cardinality == 1 and not slot.required:
            slot.minimum_cardinality = None
        # A map key names an entry in JSON; in RDF the entry is a node of its own, usually blank.
        slot.identifier = None
    # Prose belongs to the ontology; a shape only constrains.
    for element in (*view.classes.values(), *_slot_definitions(view)):
        element.description = None
        element.title = None
    return view


def _slot_definitions(schema: SchemaDefinition) -> Iterator[SlotDefinition]:
    """Yield every slot definition of ``schema``: top-level slots, class attributes and slot usages."""
    yield from schema.slots.values()
    for cls in schema.classes.values():
        yield from cls.attributes.values()
        yield from cls.slot_usage.values()
