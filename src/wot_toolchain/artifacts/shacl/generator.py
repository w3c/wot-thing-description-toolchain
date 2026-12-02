"""SHACL shapes generated from the RDF view of a schema."""

from dataclasses import dataclass

from linkml.generators.shaclgen import ShaclGenerator
from linkml_runtime.linkml_model import ClassDefinition, SchemaDefinition
from rdflib import Graph

from .rdf_view import rdf_view


@dataclass
class WotShaclGenerator(ShaclGenerator):
    """LinkML's SHACL generator, emitting open shapes named after the classes they describe."""

    @classmethod
    def from_schema(cls, schema: SchemaDefinition) -> WotShaclGenerator:
        """Build the generator for ``schema``."""
        return cls(rdf_view(schema), mergeimports=False, closed=False, suffix="Shape")

    def _build_ignored_properties(self, g: Graph, c: ClassDefinition) -> None:
        """Emit no ``sh:ignoredProperties``: it only has meaning on a closed shape."""
