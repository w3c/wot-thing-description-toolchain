"""Validate the RDF of valid and invalid TD samples against the generated SHACL shapes."""
import copy
import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from jsonschema import validators
from pyshacl import validate
from rdflib import RDF, SH, XSD, Graph, Literal
from rdflib.compare import isomorphic

TESTS_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = TESTS_DIR.parent
GENS_DIR = REPO_ROOT / "resources" / "gens"
CONTEXT_PATH = GENS_DIR / "jsonldcontext" / "context.jsonld"
SHAPES_PATH = GENS_DIR / "shacl" / "shapes.shacl.ttl"
SCHEMA_PATH = GENS_DIR / "jsonschema" / "jsonschema.json"
DATA_DIR = TESTS_DIR / "resources" / "td"
NOT_REJECTED = TESTS_DIR / "resources" / "known_failures" / "shacl_instances.yaml"
JSON_ONLY = TESTS_DIR / "resources" / "json_only_invalid_instances.yaml"
INSIDE_JSON_LITERALS = "inside_json_literals"
CONTEXT_URL = "https://www.w3.org/ns/wot-next/td"
BASE = "https://td.example.com/td.jsonld"
THING = "https://www.w3.org/2019/wot/td#Thing"
SAMPLE_METADATA_KEYS = ("$title", "$description")


@pytest.fixture(scope="session")
def generated_context() -> Any:
    if not CONTEXT_PATH.exists():
        pytest.fail(f"Generated context not found at {CONTEXT_PATH}; run `wot-toolchain generate-wot-resources` first.")
    return json.loads(CONTEXT_PATH.read_text(encoding="utf-8"))["@context"]


@pytest.fixture(scope="session")
def shapes() -> Graph:
    if not SHAPES_PATH.exists():
        pytest.fail(f"Generated shapes not found at {SHAPES_PATH}; run `wot-toolchain generate-wot-resources` first.")
    return Graph().parse(SHAPES_PATH, format="turtle")


@pytest.fixture(scope="session")
def schema_validator() -> Any:
    if not SCHEMA_PATH.exists():
        pytest.fail(f"Generated JSON Schema not found at {SCHEMA_PATH}; run `wot-toolchain generate-wot-resources` first.")
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    return validators.validator_for(schema)(schema)


def _rdf(document: Any, generated_context: Any) -> Graph:
    """Return the triples of ``document``, its td-next context URL replaced by the generated context.

    Any other context URL is left out, as it would be fetched: the terms it defines yield no triples.
    The root is typed as the Thing a TD document describes: its triples alone do not say what it is.
    """
    declared = document.get("@context", [])
    entries = declared if isinstance(declared, list) else [declared]
    content = {key: value for key, value in document.items() if key not in SAMPLE_METADATA_KEYS}
    content["@context"] = [
        generated_context if entry == CONTEXT_URL else entry for entry in entries if entry == CONTEXT_URL or not isinstance(entry, str)
    ]
    declared_types = document.get("@type", [])
    content["@type"] = [*(declared_types if isinstance(declared_types, list) else [declared_types]), THING]
    return _with_simple_strings(Graph().parse(data=json.dumps(content), format="json-ld", base=BASE))


def _with_simple_strings(parsed: Graph) -> Graph:
    """Return ``parsed`` with every ``xsd:string`` literal written as the simple literal RDF 1.1 says it is.

    rdflib compares the two forms as different, and the Turtle of the shapes can only carry the simple one.
    """
    graph = Graph()
    for subject, predicate, value in parsed:
        simple = isinstance(value, Literal) and value.datatype == XSD.string
        graph.add((subject, predicate, Literal(str(value)) if simple else value))
    return graph


def _violations(report: Graph) -> list[str]:
    lines = set()
    for result in report.subjects(SH.resultSeverity, SH.Violation):
        component = str(report.value(result, SH.sourceConstraintComponent)).rsplit("#", 1)[-1]
        lines.add(f"{component} on {report.value(result, SH.resultPath)} at {report.value(result, SH.focusNode)}")
    return sorted(lines)


def _by_value(parsed: Graph) -> Graph:
    """Return ``parsed`` with every typed literal in the one lexical form of its value, so ``1`` equals ``1.0``."""
    graph = Graph()
    for subject, predicate, value in parsed:
        number = Literal(str(value), datatype=value.datatype).value if isinstance(value, Literal) and value.datatype else None
        graph.add((subject, predicate, Literal(number, datatype=value.datatype) if number is not None else value))
    return graph


def _repaired(document: Any, repairs: list[dict[str, Any]]) -> Any:
    """Return ``document`` with the value at each JSON Pointer ``at`` replaced by ``to``, or removed when there is no ``to``."""
    twin = copy.deepcopy(document)
    for repair in repairs:
        *parents, last = [step.replace("~1", "/").replace("~0", "~") for step in repair["at"].split("/")[1:]]
        node = twin
        for step in parents:
            node = node[int(step) if isinstance(node, list) else step]
        key = int(last) if isinstance(node, list) else last
        if "to" in repair:
            node[key] = repair["to"]
        else:
            del node[key]
    return twin


def _documents(listing: Path, group: str = "documents") -> dict[str, Any]:
    return yaml.safe_load(listing.read_text(encoding="utf-8")).get(group, {}) if listing.exists() else {}


def _without_json_text(parsed: Graph) -> Graph:
    """Return ``parsed`` with the text of every ``rdf:JSON`` literal emptied: a shape sees the literal, not what it holds."""
    graph = Graph()
    for subject, predicate, value in parsed:
        opaque = isinstance(value, Literal) and value.datatype == RDF.JSON
        graph.add((subject, predicate, Literal("", datatype=RDF.JSON) if opaque else value))
    return graph


def _samples() -> list[Any]:
    not_rejected = _documents(NOT_REJECTED)
    json_only = _documents(JSON_ONLY) | _documents(JSON_ONLY, INSIDE_JSON_LITERALS)
    params = []
    for path in sorted(DATA_DIR.rglob("*.jsonld")):
        sample = path.relative_to(REPO_ROOT).as_posix()
        if sample in json_only:
            continue
        marks = [pytest.mark.xfail(strict=True, reason=not_rejected[sample])] if sample in not_rejected else []
        params.append(pytest.param(path, id=path.relative_to(DATA_DIR).as_posix(), marks=marks))
    return params


@pytest.mark.parametrize("td_path", _samples())
def test_td_instance_against_shapes(generated_context: Any, shapes: Graph, td_path: Path) -> None:
    expected_valid = td_path.parent.name == "valid"
    try:
        data = _rdf(json.loads(td_path.read_text(encoding="utf-8")), generated_context)
    except Exception as error:
        assert not expected_valid, f"expected VALID but {td_path.name} has no RDF: {error}"
        return
    conforms, report, _ = validate(data, shacl_graph=shapes, inference="none")
    if expected_valid:
        assert conforms, "\n".join(_violations(report)[:20])
    else:
        assert not conforms, f"expected INVALID but the shapes accept {td_path.name}"


@pytest.mark.parametrize("sample, repairs", sorted(_documents(JSON_ONLY).items()), ids=lambda value: Path(value).name if isinstance(value, str) else "")
def test_json_only_invalid_instance_has_the_rdf_of_a_valid_one(generated_context: Any, schema_validator: Any, sample: str, repairs: list[dict[str, Any]]) -> None:
    document = json.loads((REPO_ROOT / sample).read_text(encoding="utf-8"))
    twin = _repaired(document, repairs)
    assert Path(sample).parent.name == "invalid", f"{sample} is not an invalid sample"
    assert list(schema_validator.iter_errors(document)), f"the JSON Schema accepts {sample}"
    assert not list(schema_validator.iter_errors(twin)), f"the repaired {sample} is still not a valid document"
    same = isomorphic(_by_value(_rdf(document, generated_context)), _by_value(_rdf(twin, generated_context)))
    assert same, f"the RDF of {sample} differs from that of its repaired document: the shapes must reject it"


@pytest.mark.parametrize("sample, repairs", sorted(_documents(JSON_ONLY, INSIDE_JSON_LITERALS).items()), ids=lambda value: Path(value).name if isinstance(value, str) else "")
def test_invalid_instance_differs_from_a_valid_one_only_inside_json_literals(generated_context: Any, schema_validator: Any, sample: str, repairs: list[dict[str, Any]]) -> None:
    document = json.loads((REPO_ROOT / sample).read_text(encoding="utf-8"))
    twin = _repaired(document, repairs)
    assert Path(sample).parent.name == "invalid", f"{sample} is not an invalid sample"
    assert list(schema_validator.iter_errors(document)), f"the JSON Schema accepts {sample}"
    assert not list(schema_validator.iter_errors(twin)), f"the repaired {sample} is still not a valid document"
    graphs = [_without_json_text(_by_value(_rdf(each, generated_context))) for each in (document, twin)]
    assert isomorphic(*graphs), f"the RDF of {sample} differs from its repaired document outside rdf:JSON literals: the shapes must reject it"
