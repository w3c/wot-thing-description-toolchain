"""The generated context reads every JSON array as an ordered list and every free JSON value as it is written."""

import json
from pathlib import Path

import pytest
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.term import Node

from wot_toolchain.artifacts.jsonld_context.generator import WotContextGenerator
from wot_toolchain.config import load_config

ROOT = Path(__file__).resolve().parents[4]
INSTANCE = ROOT / "tests" / "resources" / "td" / "19-ordered-arrays" / "valid" / "arrays-keep-order-td-valid.jsonld"
BASE = "https://example.com/thing"
TD = Namespace("https://www.w3.org/2019/wot/td#")
HCTL = Namespace("https://www.w3.org/2019/wot/hypermedia#")
JSONSCHEMA = Namespace("https://www.w3.org/2019/wot/json-schema#")
WOTSEC = Namespace("https://www.w3.org/2019/wot/security#")


@pytest.fixture(scope="module")
def context() -> dict[str, object]:
    schema = SchemaView(str(ROOT / "resources" / "schemas" / "thing_description.yaml"), merge_imports=True).schema
    options = load_config(ROOT / "wot-toolchain.yaml").jsonld_context
    body: dict[str, object] = json.loads(WotContextGenerator.from_options(schema, options).serialize())["@context"]
    return body


@pytest.fixture(scope="module")
def graph(context: dict[str, object]) -> Graph:
    document = json.loads(INSTANCE.read_text(encoding="utf-8")) | {"@context": context, "id": BASE}
    return Graph().parse(data=json.dumps(document), format="json-ld", base=BASE)


def _only(graph: Graph, subject: Node | None, predicate: URIRef) -> Node:
    """Return the one value of ``predicate``; an array that spread into several values fails here."""
    (value,) = set(graph.objects(subject, predicate))
    return value


def _items(graph: Graph, subject: Node | None, predicate: URIRef) -> list[Node]:
    return list(Collection(graph, _only(graph, subject, predicate)))


def _json(graph: Graph, predicate: URIRef) -> object:
    value = _only(graph, None, predicate)
    assert isinstance(value, Literal)
    assert value.datatype == RDF.JSON
    return json.loads(str(value))


def _forms(graph: Graph) -> list[Node]:
    return _items(graph, _only(graph, URIRef(BASE), TD.hasPropertyAffordance), TD.hasForm)


def test_forms_keep_their_order(graph: Graph) -> None:
    targets = [str(graph.value(form, HCTL.hasTarget)) for form in _forms(graph)]
    assert targets == ["https://example.com/z", "https://example.com/a"]


def test_links_keep_their_order(graph: Graph) -> None:
    targets = [str(graph.value(link, HCTL.hasTarget)) for link in _items(graph, URIRef(BASE), TD.hasLink)]
    assert targets == ["https://example.com/second", "https://example.com/first"]


def test_security_of_a_thing_keeps_its_order(graph: Graph) -> None:
    names = [str(name).rpartition("/")[2] for name in _items(graph, URIRef(BASE), TD.hasSecurityConfiguration)]
    assert names == ["nosec_sc", "basic_sc"]


def test_arrays_of_a_form_keep_their_order(graph: Graph) -> None:
    form = _forms(graph)[0]
    assert [str(op).rpartition("#")[2] for op in _items(graph, form, HCTL.hasOperationType)] == [
        "writeProperty",
        "readProperty",
    ]
    assert [str(scope) for scope in _items(graph, form, WOTSEC.scopes)] == ["write", "read"]
    security = [str(name).rpartition("/")[2] for name in _items(graph, form, TD.hasSecurityConfiguration)]
    assert security == ["nosec_sc", "basic_sc"]


def test_a_single_value_is_a_list_of_one(graph: Graph) -> None:
    form = _forms(graph)[1]
    assert [str(op).rpartition("#")[2] for op in _items(graph, form, HCTL.hasOperationType)] == ["readProperty"]


def test_required_names_keep_their_order(graph: Graph) -> None:
    schema = _only(graph, URIRef(BASE), TD.hasPropertyAffordance)
    assert [str(name) for name in _items(graph, schema, JSONSCHEMA.required)] == ["mode", "level"]


def test_const_is_the_json_value_as_written(graph: Graph) -> None:
    assert _json(graph, JSONSCHEMA.const) == [2, 1, 2]


def test_default_is_the_json_value_as_written(graph: Graph) -> None:
    assert _json(graph, JSONSCHEMA.default) == {"b": [2, 1], "a": None}


def test_enum_is_the_json_array_as_written(graph: Graph) -> None:
    assert _json(graph, JSONSCHEMA.enum) == ["on", "off", 1, None]


def test_maps_are_not_lists(graph: Graph) -> None:
    affordances = set(graph.objects(URIRef(BASE), TD.hasPropertyAffordance))
    assert len(affordances) == 1
    assert (affordances.pop(), TD.name, None) in graph


def test_keywords_take_no_container(context: dict[str, object]) -> None:
    assert not {"@type", "@context"} & set(context)
