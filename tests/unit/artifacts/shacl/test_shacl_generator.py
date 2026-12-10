"""The generated shapes describe a Thing Description as RDF."""

from pathlib import Path

import pytest
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF, RDFS, SH, XSD

from wot_toolchain.artifacts.shacl.generator import WotShaclGenerator

SCHEMA_PATH = Path(__file__).resolve().parents[4] / "resources" / "schemas" / "thing_description.yaml"
TD = Namespace("https://www.w3.org/2019/wot/td#")
HCTL = Namespace("https://www.w3.org/2019/wot/hypermedia#")
WOTSEC = Namespace("https://www.w3.org/2019/wot/security#")
QUDT = Namespace("http://qudt.org/schema/qudt/")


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


def test_uri_values_are_literals_as_in_the_ontology_and_the_context(shapes: Graph) -> None:
    for path in (TD.baseURI, TD.followsProfile, HCTL.hasTarget):
        for property_shape in shapes.subjects(SH.path, path):
            assert shapes.value(property_shape, SH.nodeKind) == SH.Literal, path
            assert shapes.value(property_shape, SH.datatype) == XSD.anyURI, path


def test_uri_values_of_an_object_property_are_nodes(shapes: Graph) -> None:
    unit_shapes = list(shapes.subjects(SH.path, QUDT.unit))
    assert unit_shapes
    for property_shape in unit_shapes:
        assert shapes.value(property_shape, SH.nodeKind) == SH.IRI


def test_one_value_or_an_array_of_them_is_any_number_of_values(shapes: Graph) -> None:
    for path in (HCTL.hasOperationType, HCTL.hasHreflang, TD.followsProfile, WOTSEC.scopes):
        property_shapes = list(shapes.subjects(SH.path, path))
        assert property_shapes, path
        for property_shape in property_shapes:
            assert shapes.value(property_shape, SH.maxCount) is None, path
            assert shapes.value(property_shape, SH["or"]) is None, path


def test_operation_types_are_the_terms_the_schema_enumerates(shapes: Graph) -> None:
    operation_shapes = list(shapes.subjects(SH.path, HCTL.hasOperationType))
    assert operation_shapes
    for property_shape in operation_shapes:
        assert TD.readProperty in Collection(shapes, shapes.value(property_shape, SH["in"]))
