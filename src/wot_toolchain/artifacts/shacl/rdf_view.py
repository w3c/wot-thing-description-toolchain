"""The schema as RDF sees it: what remains of a JSON-oriented schema once a document is read as triples."""

from copy import deepcopy

from linkml_runtime.linkml_model import SchemaDefinition


def rdf_view(schema: SchemaDefinition) -> SchemaDefinition:
    """Return a copy of ``schema`` that states only what holds for the RDF form of an instance."""
    view = deepcopy(schema)
    for slot in view.slots.values():
        # "Not empty" on an optional slot; SHACL would read it as mandatory.
        if slot.minimum_cardinality == 1 and not slot.required:
            slot.minimum_cardinality = None
    return view
