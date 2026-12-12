"""The ontology header states the metadata of the schema it is generated from."""

from pathlib import Path

import pytest
from linkml_runtime.linkml_model.meta import SchemaDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDFS, XSD

from wot_toolchain.artifacts.owl.header import add_ontology_header

ROOT = Path(__file__).resolve().parents[4]
ONTOLOGY = URIRef("https://www.w3.org/2019/wot/td")


@pytest.fixture(scope="module")
def schema() -> SchemaDefinition:
    return SchemaView(str(ROOT / "resources" / "schemas" / "thing_description.yaml"), merge_imports=True).schema


@pytest.fixture(scope="module")
def header(schema: SchemaDefinition) -> Graph:
    graph = Graph()
    add_ontology_header(graph, schema, ONTOLOGY, f"{ONTOLOGY}#")
    return graph


def test_header_states_when_the_schema_was_created_and_last_updated(schema: SchemaDefinition, header: Graph) -> None:
    assert schema.created_on and schema.last_updated_on
    assert header.value(ONTOLOGY, DCTERMS.created) == Literal(schema.created_on, datatype=XSD.dateTime)
    assert header.value(ONTOLOGY, DCTERMS.modified) == Literal(schema.last_updated_on, datatype=XSD.dateTime)


def test_header_refers_to_each_document_the_schema_says_to_see(schema: SchemaDefinition, header: Graph) -> None:
    assert schema.see_also
    assert set(header.objects(ONTOLOGY, RDFS.seeAlso)) == {URIRef(reference) for reference in schema.see_also}


def test_header_names_each_contributor_the_schema_names(schema: SchemaDefinition, header: Graph) -> None:
    assert schema.contributors
    assert set(header.objects(ONTOLOGY, DCTERMS.contributor)) == {URIRef(contributor) for contributor in schema.contributors}
