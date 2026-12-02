"""The generated shapes describe a Thing Description as RDF."""

from pathlib import Path

import pytest
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, RDFS, SH

from wot_toolchain.artifacts.shacl.generator import WotShaclGenerator

SCHEMA_PATH = Path(__file__).resolve().parents[4] / "resources" / "schemas" / "thing_description.yaml"
TD = Namespace("https://www.w3.org/2019/wot/td#")


@pytest.fixture(scope="module")
def schema_view() -> SchemaView:
    return SchemaView(SCHEMA_PATH, merge_imports=True)


@pytest.fixture(scope="module")
def shapes(schema_view: SchemaView) -> Graph:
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


def test_every_path_is_a_property_the_schema_names(shapes: Graph, schema_view: SchemaView) -> None:
    definitions = [*schema_view.schema.slots.values()]
    for cls in schema_view.schema.classes.values():
        definitions += [*cls.attributes.values(), *cls.slot_usage.values()]
    named = {URIRef(schema_view.expand_curie(d.slot_uri)) for d in definitions if d.slot_uri}
    assert set(shapes.objects(None, SH.path)) <= named


def test_language_maps_are_language_tagged_strings(shapes: Graph) -> None:
    for path in (TD.titleInLanguage, TD.descriptionInLanguage):
        for property_shape in shapes.subjects(SH.path, path):
            assert shapes.value(property_shape, SH.datatype) == RDF.langString
            assert shapes.value(property_shape, SH.node) is None


def test_shapes_use_no_linkml_term(shapes: Graph) -> None:
    assert not [term for triple in shapes for term in triple if str(term).startswith("https://w3id.org/linkml/")]
