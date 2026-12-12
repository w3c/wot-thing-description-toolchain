"""Validate the governance metadata for approved upstream divergences."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from rdflib import Graph, URIRef
from rdflib.collection import Collection
from rdflib.namespace import OWL
from rdflib.term import Node


TESTS_DIR = Path(__file__).resolve().parent.parent
DIVERGENCES_DIR = TESTS_DIR / "resources" / "approved_divergences"
DOCUMENTS = {
    "html.yaml": {"semantic-correction", "editorial-correction", "schema-addition"},
    "snippets.yaml": {"complete-example"},
}


@pytest.mark.parametrize(("filename", "categories"), DOCUMENTS.items())
def test_approved_divergence_document_is_well_formed(filename: str, categories: set[str]) -> None:
    document = yaml.safe_load((DIVERGENCES_DIR / filename).read_text(encoding="utf-8"))

    assert set(document) == {"schema_version", "upstream", "policy", "divergences"}
    assert document["schema_version"] == 1
    assert document["upstream"]["repository"] == "w3c/wot-thing-description"
    assert document["upstream"]["artifact"] == "resources/upstream/html/index.html"
    assert document["policy"]

    divergences = document["divergences"]
    identifiers = [entry["id"] for entry in divergences]
    assert len(identifiers) == len(set(identifiers)), "divergence IDs must be unique"
    for entry in divergences:
        assert entry["category"] in categories
        assert entry["review"] in {"approved", "proposed"}
        assert entry["rationale"]
        assert entry["upstream_locator"]
        assert entry["expected_generated"]


def test_html_divergences_have_complete_locators() -> None:
    document = yaml.safe_load((DIVERGENCES_DIR / "html.yaml").read_text(encoding="utf-8"))
    for entry in document["divergences"]:
        locator = entry["upstream_locator"]
        if locator["kind"] == "table_cell":
            assert {"section_id", "table", "row_id", "column"} <= set(locator)
        elif locator["kind"] == "added_table_row":
            assert {"section_id", "table", "row_id"} <= set(locator)
        else:
            assert locator["kind"] == "assertion"
            assert locator.get("assertion_id")
        assert entry["expected_generated"].get("text")


def test_snippet_divergences_have_complete_locators() -> None:
    document = yaml.safe_load((DIVERGENCES_DIR / "snippets.yaml").read_text(encoding="utf-8"))
    for entry in document["divergences"]:
        locator = entry["upstream_locator"]
        assert locator["kind"] == "example"
        assert locator.get("example_id") or (locator.get("section_id") and locator.get("position"))
        assert entry["expected_difference_paths"]
        assert entry["expected_generated"].get("json_paths")


OWL_DIR = TESTS_DIR.parent / "resources" / "gens" / "owl"
OWL_DOCUMENT = yaml.safe_load((DIVERGENCES_DIR / "owl.yaml").read_text(encoding="utf-8"))
OWL_CATEGORIES = {"semantic-correction", "vocabulary-change"}


@pytest.fixture(scope="module")
def generated_ontologies() -> Graph:
    graph = Graph()
    for path in sorted(OWL_DIR.glob("*.ttl")):
        graph.parse(path)
    return graph


def _iri(graph: Graph, name: str) -> URIRef:
    """Return ``name`` as an IRI: an absolute IRI as it is, a CURIE expanded with the prefixes of ``graph``."""
    return URIRef(name) if "://" in name else graph.namespace_manager.expand_curie(name)


def _values(graph: Graph, subject: URIRef, predicate: URIRef) -> set[Node]:
    """Return the values of ``predicate`` on ``subject``, an owl:unionOf or owl:oneOf class as its members."""
    values: set[Node] = set()
    for value in graph.objects(subject, predicate):
        lists = [*graph.objects(value, OWL.unionOf), *graph.objects(value, OWL.oneOf)]
        values.update(member for members in lists for member in Collection(graph, members))
        if not lists:
            values.add(value)
    return values


def test_owl_divergence_document_is_well_formed() -> None:
    assert set(OWL_DOCUMENT) == {"schema_version", "upstream", "policy", "divergences"}
    assert OWL_DOCUMENT["schema_version"] == 1
    assert set(OWL_DOCUMENT["upstream"]) == {"repository", "artifact", "revision"}
    assert OWL_DOCUMENT["upstream"]["repository"] == "w3c/wot-thing-description"
    assert OWL_DOCUMENT["policy"]

    identifiers = [entry["id"] for entry in OWL_DOCUMENT["divergences"]]
    assert len(identifiers) == len(set(identifiers)), "divergence IDs must be unique"
    for entry in OWL_DOCUMENT["divergences"]:
        assert entry["category"] in OWL_CATEGORIES
        assert entry["review"] in {"approved", "proposed"}
        assert entry["rationale"]
        assert entry["upstream_locator"]
        assert entry["expected_generated"]
        assert set(entry["expected_generated"]) <= {"terms", "absent"}


@pytest.mark.parametrize("entry", OWL_DOCUMENT["divergences"], ids=lambda entry: entry["id"])
def test_owl_divergence_holds_in_generated_ontologies(entry: dict, generated_ontologies: Graph) -> None:
    graph = generated_ontologies
    expected = entry["expected_generated"]
    for term, statements in expected.get("terms", {}).items():
        for predicate, values in statements.items():
            found = _values(graph, _iri(graph, term), _iri(graph, predicate))
            assert found == {_iri(graph, value) for value in values}, f"{term} {predicate}"
    for name in expected.get("absent", []):
        node = _iri(graph, name)
        used = (node, None, None) in graph or (None, node, None) in graph or (None, None, node) in graph
        assert not used, f"{name} occurs in the generated ontologies"


CONTEXT_FILE = TESTS_DIR.parent / "resources" / "gens" / "jsonldcontext" / "context.jsonld"
CONTEXT_DOCUMENT = yaml.safe_load((DIVERGENCES_DIR / "jsonld_context.yaml").read_text(encoding="utf-8"))
CONTEXT_CATEGORIES = {"semantic-correction", "structure-change", "vocabulary-change"}


@pytest.fixture(scope="module")
def generated_context() -> dict[str, Any]:
    return json.loads(CONTEXT_FILE.read_text(encoding="utf-8"))["@context"]


def _without_scoped_context(definition: Any) -> Any:
    return {key: value for key, value in definition.items() if key != "@context"} if isinstance(definition, dict) else definition


def _term_definitions(context: dict[str, Any], path: str) -> list[Any]:
    """Return each distinct definition of the term at ``path``: for a single key the root does not define, in every context."""
    *parents, term = path.split("/")
    for parent in parents:
        context = context[parent]["@context"]
    contexts = [context] if parents or term in context else _scoped_contexts(context)
    definitions: list[Any] = []
    for scoped in contexts:
        if term in scoped and (definition := _without_scoped_context(scoped[term])) not in definitions:
            definitions.append(definition)
    return definitions


def _scoped_contexts(context: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Yield ``context`` and every context scoped to one of its terms, at any depth."""
    yield context
    for definition in context.values():
        if isinstance(definition, dict) and "@context" in definition:
            yield from _scoped_contexts(definition["@context"])


def _defines(context: dict[str, Any], path: str) -> bool:
    """Tell whether the scoped context at ``path`` defines its last key, or any context does for a single key."""
    *parents, term = path.split("/")
    if not parents:
        return any(term in scoped for scoped in _scoped_contexts(context))
    for parent in parents:
        context = context[parent].get("@context", {})
    return term in context


def test_context_divergence_document_is_well_formed() -> None:
    assert set(CONTEXT_DOCUMENT) == {"schema_version", "upstream", "policy", "divergences"}
    assert CONTEXT_DOCUMENT["schema_version"] == 1
    assert CONTEXT_DOCUMENT["upstream"]["repository"] == "w3c/wot-thing-description"
    assert CONTEXT_DOCUMENT["upstream"]["revision"]
    assert CONTEXT_DOCUMENT["policy"]

    identifiers = [entry["id"] for entry in CONTEXT_DOCUMENT["divergences"]]
    assert len(identifiers) == len(set(identifiers)), "divergence IDs must be unique"
    for entry in CONTEXT_DOCUMENT["divergences"]:
        assert entry["category"] in CONTEXT_CATEGORIES
        assert entry["review"] in {"approved", "proposed"}
        assert entry["rationale"]
        assert entry["upstream_locator"]
        assert entry["expected_generated"]
        assert set(entry["expected_generated"]) <= {"terms", "absent"}


@pytest.mark.parametrize("entry", CONTEXT_DOCUMENT["divergences"], ids=lambda entry: entry["id"])
def test_context_divergence_holds_in_generated_context(entry: dict, generated_context: dict[str, Any]) -> None:
    expected = entry["expected_generated"]
    for path, definition in expected.get("terms", {}).items():
        assert _term_definitions(generated_context, path) == [definition], path
    for path in expected.get("absent", []):
        assert not _defines(generated_context, path), path
