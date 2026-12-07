"""The generated shapes describe a Thing Description as RDF."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF, RDFS, SH, XSD
from rdflib.term import Node

from wot_toolchain.artifacts.jsonld_context.generator import WotContextGenerator
from wot_toolchain.artifacts.shacl.generator import WotShaclGenerator
from wot_toolchain.config import load_config

ROOT = Path(__file__).resolve().parents[4]
SCHEMA_PATH = ROOT / "resources" / "schemas" / "thing_description.yaml"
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


def _list_member_paths(shapes: Graph) -> dict[Node, Node]:
    """Return the property of each path that walks a list to its members, by the path."""
    walks = {}
    for path in set(shapes.objects(None, SH.path)):
        if (path, RDF.first, None) in shapes:
            prop, rest, first = Collection(shapes, path)
            assert shapes.value(rest, SH.zeroOrMorePath) == RDF.rest
            assert first == RDF.first
            walks[path] = prop
    return walks


def _member_shapes(shapes: Graph, prop: URIRef) -> list[Node]:
    """Return the property shapes that constrain the members of the list ``prop`` holds."""
    walks = [path for path, walked in _list_member_paths(shapes).items() if walked == prop]
    return [shape for path in walks for shape in shapes.subjects(SH.path, path)]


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
    walks = _list_member_paths(shapes)
    assert {walks.get(path, path) for path in shapes.objects(None, SH.path)} <= named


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
        property_shapes = _member_shapes(shapes, path)
        assert property_shapes, path
        for property_shape in property_shapes:
            assert shapes.value(property_shape, SH.maxCount) is None, path
            assert shapes.value(property_shape, SH["or"]) is None, path


def test_operation_types_are_the_terms_the_schema_enumerates(shapes: Graph) -> None:
    operation_shapes = _member_shapes(shapes, HCTL.hasOperationType)
    assert operation_shapes
    for property_shape in operation_shapes:
        assert TD.readProperty in Collection(shapes, shapes.value(property_shape, SH["in"]))


def _list_terms(context: object, vocab: str = "") -> Iterator[str]:
    """Yield the ``@id`` of every term that ``context`` reads as a list, scoped contexts included."""
    if isinstance(context, dict):
        vocab = context.get("@vocab", vocab)
        if context.get("@container") == "@list":
            yield context["@id"] if ":" in context["@id"] else vocab + context["@id"]
        for value in context.values():
            yield from _list_terms(value, vocab)


def test_a_property_the_context_reads_as_a_list_is_checked_member_by_member(
    shapes: Graph, schema_view: SchemaView
) -> None:
    options = load_config(ROOT / "wot-toolchain.yaml").jsonld_context
    context = json.loads(WotContextGenerator.from_options(schema_view.schema, options).serialize())["@context"]
    lists = {URIRef(schema_view.expand_curie(term)) for term in _list_terms(context)}
    walks = _list_member_paths(shapes)
    paths = set(shapes.objects(None, SH.path))

    assert lists
    assert set(walks.values()) == lists
    assert not paths & lists, "a list is constrained as if it were one of its members"


def test_a_list_is_not_counted_by_its_members(shapes: Graph) -> None:
    for path in _list_member_paths(shapes):
        for property_shape in shapes.subjects(SH.path, path):
            assert shapes.value(property_shape, SH.maxCount) is None
            assert shapes.value(property_shape, SH.minCount) in (None, Literal(1))
