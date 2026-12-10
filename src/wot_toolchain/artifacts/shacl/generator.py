"""SHACL shapes generated from the RDF view of a schema."""

from collections.abc import Callable
from dataclasses import dataclass

from linkml.generators.shaclgen import ShaclGenerator
from linkml_runtime.linkml_model import ClassDefinition, SchemaDefinition
from rdflib import Graph, URIRef
from rdflib.namespace import SH

from .rdf_view import rdf_view


@dataclass
class WotShaclGenerator(ShaclGenerator):
    """LinkML's SHACL generator, emitting open shapes named after the classes they describe."""

    @classmethod
    def from_schema(cls, schema: SchemaDefinition) -> WotShaclGenerator:
        """Build the generator for ``schema``."""
        return cls(rdf_view(schema), mergeimports=False, closed=False, suffix="Shape")

    def as_graph(self) -> Graph:
        """Return the shapes, without one for ``linkml:Any``: "any value" constrains nothing."""
        graph = super().as_graph()
        graph.remove((URIRef(self.schemaview.get_uri("Any", expand=True) + self.suffix), None, None))
        return graph

    def _add_class(self, func: Callable[..., None], r: str) -> None:
        """Point at the shape of class ``r``; ``sh:class`` would demand an ``rdf:type`` nested nodes do not state."""
        range_class = self.schemaview.get_class(r)
        if range_class.class_uri != "linkml:Any":
            func(SH.node, URIRef(self.schemaview.get_uri(range_class, expand=True) + self.suffix))

    def _build_ignored_properties(self, g: Graph, c: ClassDefinition) -> None:
        """Emit no ``sh:ignoredProperties``: it only has meaning on a closed shape."""
