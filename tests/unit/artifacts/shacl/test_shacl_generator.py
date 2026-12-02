"""The generated shapes describe a Thing Description as RDF."""

from pathlib import Path

import pytest
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, Literal
from rdflib.namespace import RDF, RDFS, SH

from wot_toolchain.artifacts.shacl.generator import WotShaclGenerator

SCHEMA_PATH = Path(__file__).resolve().parents[4] / "resources" / "schemas" / "thing_description.yaml"


@pytest.fixture(scope="module")
def shapes() -> Graph:
    schema_view = SchemaView(SCHEMA_PATH, merge_imports=True)
    return WotShaclGenerator.from_schema(schema_view.schema).as_graph()


def test_shapes_are_open(shapes: Graph) -> None:
    assert (None, SH.closed, Literal(True)) not in shapes
    assert (None, SH.ignoredProperties, None) not in shapes


def test_nested_nodes_are_checked_against_a_shape_not_a_declared_type(shapes: Graph) -> None:
    assert (None, SH["class"], None) not in shapes
    referenced = set(shapes.objects(None, SH.node))
    assert referenced
    assert referenced <= set(shapes.subjects(RDF.type, SH.NodeShape))


def test_nested_nodes_may_be_blank(shapes: Graph) -> None:
    for property_shape in shapes.subjects(SH.node, None):
        assert shapes.value(property_shape, SH.nodeKind) == SH.BlankNodeOrIRI, shapes.value(property_shape, SH.path)


def test_shapes_carry_no_prose(shapes: Graph) -> None:
    for prose in (SH.description, SH.name, RDFS.comment, RDFS.label):
        assert (None, prose, None) not in shapes, prose
