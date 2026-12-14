"""Custom Turtle serializer matching W3C WoT upstream ontology style."""

from __future__ import annotations

from rdflib import OWL, RDF, RDFS, SKOS, BNode, Graph, Namespace
from rdflib.plugins.serializers.longturtle import LongTurtleSerializer
from rdflib.term import Node

SCHEMA = Namespace("http://schema.org/")
DCTERMS = Namespace("http://purl.org/dc/terms/")
VANN = Namespace("http://purl.org/vocab/vann/")


class WotTurtleSerializer(LongTurtleSerializer):
    """Long-form Turtle serializer, registered as ``wot-turtle``, with WoT ontology predicate and subject order."""

    short_name = "wot-turtle"

    predicateOrder = [
        RDF.type,
        DCTERMS.title,
        RDFS.label,
        RDFS.subClassOf,
        RDFS.subPropertyOf,
        RDFS.comment,
        SKOS.definition,
        VANN.preferredNamespacePrefix,
        VANN.preferredNamespaceUri,
        OWL.versionInfo,
        DCTERMS.license,
        DCTERMS.author,
        DCTERMS.creator,
        DCTERMS.contributor,
        DCTERMS.publisher,
        RDFS.domain,
        SCHEMA.rangeIncludes,
        RDFS.range,
        RDFS.isDefinedBy,
        SKOS.inScheme,
    ]

    sections: tuple[tuple[str, tuple[Node, ...]], ...] = (
        ("Ontology", (OWL.Ontology,)),
        ("Classes", (OWL.Class, RDFS.Class)),
        ("Object Properties", (OWL.ObjectProperty,)),
        ("Datatype Properties", (OWL.DatatypeProperty,)),
        ("Annotation Properties", (OWL.AnnotationProperty,)),
        ("Individuals", ()),
    )

    def __init__(self, store: Graph) -> None:
        """Create a serializer for ``store`` that writes ``rdf:type`` in full instead of ``a``."""
        super().__init__(store)
        self.keywords = {}
        self._section_starts: dict[Node, str] = {}

    def startDocument(self) -> None:
        """Write the optional ``BASE`` and the namespace declarations as ``@prefix`` lines, sorted by prefix."""
        self._started = True
        ns_list = sorted(self.namespaces.items())
        if self.base:
            self.write(self.indent() + f"BASE <{self.base}>\n")
        for prefix, uri in ns_list:
            self.write(self.indent() + f"@prefix {prefix}: <{uri}> .\n")
        if ns_list and self._spacious:
            self.write("\n")

    def orderSubjects(self) -> list[Node]:
        """Order subjects by section, each section by IRI, and blank nodes last.

        A subject belongs to the first section whose type it has; a named subject of another type is an individual.
        """
        named = sorted((s for s in self._subjects if not isinstance(s, BNode)), key=str)
        ordered: dict[Node, None] = {}
        self._section_starts = {}
        for header, types in self.sections:
            members = [s for s in named if s not in ordered and self._belongs_to(s, types)]
            if members:
                self._section_starts[members[0]] = header
            ordered.update(dict.fromkeys(members))
        for subject in ordered:
            self._topLevels[subject] = True
        return [*ordered, *(s for s in self._subjects if s not in ordered)]

    def _belongs_to(self, subject: Node, types: tuple[Node, ...]) -> bool:
        """Return whether ``subject`` has one of ``types``; a section without types takes every subject."""
        return not types or any((subject, RDF.type, kind) in self.store for kind in types)

    def statement(self, subject: Node) -> bool:
        """Write the header of the section that ``subject`` starts, then the subject."""
        if header := self._section_starts.get(subject):
            self.write(f"\n# {header}\n")
        return bool(super().statement(subject))
