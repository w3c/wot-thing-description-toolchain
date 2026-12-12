"""The generated shapes describe a Thing Description as RDF."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SH, XSD
from rdflib.term import Node

from wot_toolchain.artifacts.jsonld_context.generator import WotContextGenerator
from wot_toolchain.artifacts.shacl.generator import WotShaclGenerator
from wot_toolchain.config import load_config

ROOT = Path(__file__).resolve().parents[4]
SCHEMA_PATH = ROOT / "resources" / "schemas" / "thing_description.yaml"
TD = Namespace("https://www.w3.org/2019/wot/td#")
JSONSCHEMA = Namespace("https://www.w3.org/2019/wot/json-schema#")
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
    for path in set(shapes.objects(None, SH.path)) - set(_nth_member_paths(shapes)):
        if (path, RDF.first, None) in shapes:
            prop, rest, first = Collection(shapes, path)
            assert shapes.value(rest, SH.zeroOrMorePath) == RDF.rest
            assert first == RDF.first
            walks[path] = prop
    return walks


def _nth_member_paths(shapes: Graph) -> dict[Node, Node]:
    """Return the property of each path that steps to one member of a list by its position, by the path."""
    steps = {path: _steps(shapes, path) for path in set(shapes.objects(None, SH.path))}
    return {
        path: prop
        for path, (prop, *rests, last) in ((path, taken) for path, taken in steps.items() if len(taken) > 1)
        if last == RDF.first and all(rest == RDF.rest for rest in rests)
    }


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


def test_nested_nodes_may_be_blank_unless_they_are_named(shapes: Graph) -> None:
    kinds = {shapes.value(property_shape, SH.nodeKind) for property_shape in shapes.subjects(SH.node, None)}
    assert kinds == {SH.BlankNodeOrIRI, SH.IRI}


def test_shapes_carry_no_prose(shapes: Graph) -> None:
    (header,) = shapes.subjects(RDF.type, OWL.Ontology)
    for prose in (SH.description, SH.name, RDFS.comment, RDFS.label):
        assert set(shapes.subjects(prose, None)) <= {header}, prose


def test_every_path_is_a_property_the_schema_names(shapes: Graph, schema_view: SchemaView) -> None:
    definitions = [*schema_view.schema.slots.values()]
    for cls in schema_view.schema.classes.values():
        definitions += [*cls.attributes.values(), *cls.slot_usage.values()]
    named = {URIRef(schema_view.expand_curie(d.slot_uri)) for d in definitions if d.slot_uri}
    assert {_steps(shapes, path)[0] for path in shapes.objects(None, SH.path)} <= named


def test_language_maps_are_language_tagged_strings(shapes: Graph) -> None:
    for path in (TD.titleInLanguage, TD.descriptionInLanguage):
        for property_shape in shapes.subjects(SH.path, path):
            assert shapes.value(property_shape, SH.datatype) == RDF.langString
            assert shapes.value(property_shape, SH.node) is None


def test_shapes_use_no_linkml_term(shapes: Graph) -> None:
    assert not [term for triple in shapes for term in triple if str(term).startswith("https://w3id.org/linkml/")]


def test_uri_values_are_literals_as_in_the_ontology_and_the_context(shapes: Graph) -> None:
    for path in (TD.baseURI, TD.followsProfile, HCTL.hasTarget):
        for property_shape in _value_constraints(shapes, path):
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
    of_a_form = [shape for shape in operation_shapes if (HCTL.FormShape, SH.property, shape) in shapes]
    assert of_a_form
    for property_shape in of_a_form:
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
    for path in paths & lists:
        for property_shape in shapes.subjects(SH.path, path):
            stated = set(shapes.predicates(property_shape)) - {SH.path}
            assert stated <= {SH.minCount, SH.maxCount}, "a list is constrained as if it were one of its members"


def test_a_list_is_counted_by_reaching_a_member_at_a_position(shapes: Graph) -> None:
    for path in _nth_member_paths(shapes):
        for property_shape in shapes.subjects(SH.path, path):
            assert set(shapes.predicate_objects(property_shape)) == {(SH.path, path), (SH.minCount, Literal(1))}


def test_a_list_is_not_counted_by_its_members(shapes: Graph) -> None:
    for path in _list_member_paths(shapes):
        for property_shape in shapes.subjects(SH.path, path):
            assert shapes.value(property_shape, SH.maxCount) is None
            assert shapes.value(property_shape, SH.minCount) in (None, Literal(1))


def test_a_document_root_that_states_no_type_is_still_checked(shapes: Graph) -> None:
    targets = set(shapes.objects(TD.ThingShape, SH.targetSubjectsOf))
    assert TD.definesSecurityScheme in targets
    paths_of_other_shapes = {
        path
        for shape in set(shapes.subjects(RDF.type, SH.NodeShape)) - {TD.ThingShape}
        for property_shape in shapes.objects(shape, SH.property)
        for path in shapes.objects(property_shape, SH.path)
    }
    assert not targets & paths_of_other_shapes
    assert all(target.startswith(TD) for target in targets)
    assert {shape for shape in shapes.subjects(SH.targetSubjectsOf, None) if isinstance(shape, URIRef)} == {TD.ThingShape}


def test_a_node_is_checked_against_the_class_its_value_names(shapes: Graph) -> None:
    dispatched = {}
    for dispatch in shapes.subjects(SH.targetSubjectsOf, WOTSEC.scheme):
        unless, variant = Collection(shapes, shapes.value(dispatch, SH["or"]))
        other_value = shapes.value(unless, SH["not"])
        assert shapes.value(other_value, SH.path) == WOTSEC.scheme
        dispatched[shapes.value(other_value, SH.hasValue)] = variant
    assert dispatched[WOTSEC.BasicSecurityScheme] == WOTSEC.BasicSecuritySchemeShape
    assert set(dispatched) == {
        named for shape, named in shapes.subject_objects(SH.targetClass) if named in dispatched and dispatched[named] == shape
    }
    assert len(dispatched) > 1


def test_a_type_is_an_iri(shapes: Graph) -> None:
    constraints = list(shapes.subjects(SH.path, RDF.type))
    assert constraints
    for constraint in constraints:
        assert shapes.value(constraint, SH.nodeKind) == SH.IRI
        assert shapes.value(constraint, SH.datatype) is None


def test_a_value_a_slot_rules_out_is_not_admitted(shapes: Graph) -> None:
    thing_model = URIRef("https://www.w3.org/2019/wot/tm#ThingModel")
    for constraint in shapes.subjects(SH.path, RDF.type):
        ruled_out = {shapes.value(negated, SH.hasValue) for negated in shapes.objects(constraint, SH["not"])}
        assert ruled_out == {thing_model}


def test_an_optional_property_with_a_least_number_of_values_may_be_absent(shapes: Graph) -> None:
    combo = WOTSEC.ComboSecuritySchemeShape
    for constraint in shapes.objects(combo, SH.property):
        if shapes.value(constraint, SH.path) in (WOTSEC.oneOf, WOTSEC.allOf):
            assert shapes.value(constraint, SH.minCount) is None
    counted = {
        (_steps(shapes, shapes.value(branch, SH.path)), shapes.value(branch, SH.maxCount), shapes.value(branch, SH.minCount))
        for alternatives in shapes.objects(combo, SH["or"])
        for branch in Collection(shapes, alternatives)
    }
    assert ((WOTSEC.oneOf,), Literal(0), None) in counted
    # A list is counted by reaching its second member: the members a path arrives at are a set, not a length.
    assert ((WOTSEC.oneOf, RDF.rest, RDF.first), None, Literal(1)) in counted


def _steps(shapes: Graph, path: Node) -> tuple[Node, ...]:
    return (path,) if isinstance(path, URIRef) else tuple(Collection(shapes, path))


def test_the_conditions_between_the_slots_of_a_class_are_stated(shapes: Graph) -> None:
    exactly_one = [
        {shapes.value(required, SH.path) for branch in Collection(shapes, branches) for required in shapes.objects(branch, SH.property)}
        for branches in shapes.objects(WOTSEC.ComboSecuritySchemeShape, SH.xone)
    ]
    assert exactly_one == [{WOTSEC.oneOf, WOTSEC.allOf}]
    never = [
        (shapes.value(condition, SH.path), shapes.value(condition, SH.minCount))
        for negated in shapes.objects(WOTSEC.AutoSecuritySchemeShape, SH["not"])
        for condition in shapes.objects(negated, SH.property)
    ]
    assert never == [(WOTSEC.name, Literal(1))]


def test_a_number_a_slot_rules_out_is_not_admitted_however_it_is_spelled(shapes: Graph) -> None:
    multiple_of = URIRef("https://www.w3.org/2019/wot/json-schema#multipleOf")
    constraints = list(shapes.subjects(SH.path, multiple_of))
    assert constraints
    for constraint in constraints:
        bounds = [
            (shapes.value(branch, SH.maxExclusive), shapes.value(branch, SH.minExclusive))
            for branch in Collection(shapes, shapes.value(constraint, SH["or"]))
        ]
        zero = Literal(0, datatype=shapes.value(constraint, SH.datatype))
        assert bounds == [(zero, None), (None, zero)]


def test_a_slot_with_exclusive_alternatives_admits_exactly_one_of_them(shapes: Graph) -> None:
    constraints = list(shapes.subjects(SH.path, TD.description))
    assert constraints
    for constraint in constraints:
        alternatives = Collection(shapes, shapes.value(constraint, SH.xone))
        assert [shapes.value(alternative, SH.datatype) for alternative in alternatives] == [XSD.string, RDF.langString]


def test_a_value_is_held_to_the_bounds_of_its_type(shapes: Graph) -> None:
    constraints = list(shapes.subjects(SH.path, JSONSCHEMA.minLength))
    assert constraints
    for constraint in constraints:
        assert shapes.value(constraint, SH.minInclusive) == Literal(0)


def test_the_forms_of_an_affordance_take_only_the_operation_types_of_its_kind(shapes: Graph) -> None:
    admitted = {}
    for shape in (TD.ActionAffordanceShape, TD.EventAffordanceShape, TD.PropertyAffordanceShape, TD.ThingShape):
        (forms,) = [constraint for constraint in shapes.objects(shape, SH.property) if constraint in _member_shapes(shapes, TD.hasForm)]
        (narrowing,) = [stated for stated in shapes.objects(forms, SH.property) if shapes.value(stated, SH["in"])]
        assert narrowing in _member_shapes(shapes, HCTL.hasOperationType)
        admitted[shape] = set(Collection(shapes, shapes.value(narrowing, SH["in"])))
    assert admitted[TD.ActionAffordanceShape] == {TD.invokeAction, TD.queryAction, TD.cancelAction}
    assert admitted[TD.EventAffordanceShape] == {TD.subscribeEvent, TD.unsubscribeEvent}
    assert TD.readProperty in admitted[TD.PropertyAffordanceShape]
    assert TD.readAllProperties in admitted[TD.ThingShape]
    assert not admitted[TD.ThingShape] & admitted[TD.PropertyAffordanceShape]


def test_a_rule_of_a_class_holds_a_node_that_meets_its_precondition_to_its_postcondition(shapes: Graph) -> None:
    stated = [list(Collection(shapes, branches)) for branches in shapes.objects(HCTL.LinkShape, SH["or"])]
    (rule,) = [branches for branches in stated if shapes.value(branches[0], SH["not"])]
    unmet, postcondition = rule
    (precondition,) = shapes.objects(shapes.value(unmet, SH["not"]), SH.property)
    assert (shapes.value(precondition, SH.path), shapes.value(precondition, SH.minCount)) == (HCTL.hasSizes, Literal(1))
    assert HCTL.hasRelationType in {shapes.value(stated, SH.path) for stated in shapes.objects(postcondition, SH.property)}
    assert Literal("icon") in {shapes.value(stated, SH.hasValue) for stated in shapes.objects(postcondition, SH.property)}


def test_a_node_of_a_map_keyed_by_a_property_states_that_property(shapes: Graph) -> None:
    constraints = list(shapes.subjects(SH.path, TD.hasActionAffordance)) + list(shapes.subjects(SH.path, JSONSCHEMA.properties))
    assert constraints
    for constraint in constraints:
        keys = list(Collection(shapes, shapes.value(constraint, SH["or"])))
        assert {shapes.value(key, SH.path) for key in keys} == {TD.name, JSONSCHEMA.propertyName}
        assert all(shapes.value(key, SH.minCount) == Literal(1) for key in keys)


def test_a_node_of_a_map_keyed_by_identifier_is_named(shapes: Graph) -> None:
    constraints = list(shapes.subjects(SH.path, TD.definesSecurityScheme)) + list(shapes.subjects(SH.path, TD.schemaDefinitions))
    assert constraints
    for constraint in constraints:
        assert shapes.value(constraint, SH.nodeKind) == SH.IRI


def test_a_reference_to_a_node_defined_elsewhere_is_named(shapes: Graph) -> None:
    constraints = _value_constraints(shapes, HCTL.hasAdditionalOutputSchema) + _value_constraints(shapes, TD.hasSecurityConfiguration)
    assert constraints
    for constraint in constraints:
        assert shapes.value(constraint, SH.nodeKind) == SH.IRI


def _value_constraints(shapes: Graph, path: URIRef) -> list[Node]:
    """Return the property shapes on ``path`` that constrain its values, not only how many there are."""
    return [shape for shape in shapes.subjects(SH.path, path) if set(shapes.predicates(shape)) - {SH.path, SH.minCount, SH.maxCount}]


def _coerced_datatypes(context: object, vocab: str = "") -> Iterator[tuple[str, str]]:
    """Yield the ``@id`` and the datatype of every term that ``context`` coerces to an XSD datatype."""
    if isinstance(context, dict):
        vocab = context.get("@vocab", vocab)
        if str(context.get("@type", "")).startswith("xsd:"):
            yield (context["@id"] if ":" in context["@id"] else vocab + context["@id"]), context["@type"]
        for value in context.values():
            yield from _coerced_datatypes(value, vocab)


def test_a_literal_has_the_datatype_the_context_gives_it(shapes: Graph, schema_view: SchemaView) -> None:
    options = load_config(ROOT / "wot-toolchain.yaml").jsonld_context
    context = json.loads(WotContextGenerator.from_options(schema_view.schema, options).serialize())["@context"]
    coerced: dict[URIRef, set[URIRef]] = {}
    for term, datatype in _coerced_datatypes(context):
        coerced.setdefault(URIRef(schema_view.expand_curie(term)), set()).add(URIRef(schema_view.expand_curie(datatype)))

    assert coerced
    for property_shape, path in shapes.subject_objects(SH.path):
        for datatype in shapes.objects(property_shape, SH.datatype):
            assert datatype in coerced.get(_steps(shapes, path)[0], {datatype}), f"{path} is never {datatype}"


def test_shapes_state_the_version_of_the_schema(shapes: Graph, schema_view: SchemaView) -> None:
    (header,) = shapes.subjects(RDF.type, OWL.Ontology)
    assert shapes.value(header, OWL.versionInfo) == Literal(schema_view.schema.version)


def test_shapes_state_the_metadata_of_the_schema(shapes: Graph, schema_view: SchemaView) -> None:
    schema = schema_view.schema
    (header,) = shapes.subjects(RDF.type, OWL.Ontology)
    assert shapes.value(header, RDFS.label) == Literal(schema.title, lang="en")
    assert shapes.value(header, DCTERMS.license) == URIRef(schema.license)
    assert shapes.value(header, DCTERMS.creator) == URIRef(schema.created_by)
    assert schema.contributors
    assert set(shapes.objects(header, DCTERMS.contributor)) == {URIRef(contributor) for contributor in schema.contributors}
    assert shapes.value(header, DCTERMS.created) == Literal(schema.created_on, datatype=XSD.dateTime)
    assert shapes.value(header, DCTERMS.modified) == Literal(schema.last_updated_on, datatype=XSD.dateTime)
    assert set(shapes.objects(header, RDFS.seeAlso)) == {URIRef(reference) for reference in schema.see_also}
    assert shapes.value(shapes.value(header, DCTERMS.publisher), RDF.type) == URIRef("http://schema.org/Organization")
