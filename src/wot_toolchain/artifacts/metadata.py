"""The metadata of a schema, as the members a JSON document states about itself."""

from jsonasobj2 import as_dict
from linkml_runtime.linkml_model.meta import SchemaDefinition


def schema_metadata(schema: SchemaDefinition) -> dict[str, object]:
    """Return the stated metadata of ``schema``: its fields, then each annotation whose key is a CURIE."""
    fields = {
        "title": schema.title,
        "description": " ".join(schema.description.split()) if schema.description else None,
        "version": schema.version,
        "dcterms:license": schema.license,
        "dcterms:creator": schema.created_by,
        "dcterms:contributor": [str(contributor) for contributor in schema.contributors],
        "dcterms:created": schema.created_on,
        "dcterms:modified": schema.last_updated_on,
        "rdfs:seeAlso": [str(reference) for reference in schema.see_also],
    }
    annotations = {
        key: _plain(annotation.value)
        for key, annotation in (schema.annotations or {}).items()
        if key.partition(":")[0] in schema.prefixes
    }
    return {key: value for key, value in (fields | annotations).items() if value}


def _plain(value: object) -> object:
    """Return an annotation value as plain JSON: a mapping is read by LinkML into an object of its own."""
    return value if isinstance(value, str) else as_dict(value)
