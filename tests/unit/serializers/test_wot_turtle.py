"""The WoT Turtle serializer groups the subjects of an ontology by kind under short section headers."""

import re

import pytest
from rdflib import Graph

import wot_toolchain.artifacts.owl.postprocess  # noqa: F401  registers the serializer
import wot_toolchain.artifacts.shacl.postprocess  # noqa: F401  registers the serializer

ONTOLOGY = """
@prefix : <https://example.org/v#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix dcterms: <http://purl.org/dc/terms/> .

:b a owl:DatatypeProperty .
:a a owl:ObjectProperty .
dcterms:license a owl:AnnotationProperty .
:c a owl:AnnotationProperty .
:Thing a owl:Class .
:it a :Thing .
<https://example.org/v> a owl:Ontology .
"""


@pytest.fixture(scope="module")
def turtle() -> str:
    return Graph().parse(data=ONTOLOGY, format="turtle").serialize(format="wot-turtle")


def test_each_kind_of_subject_has_its_own_section(turtle: str) -> None:
    sections = re.split(r"^# (.+)$", turtle, flags=re.M)[1:]
    subjects = {header: re.findall(r"^(\S+)$", body, flags=re.M) for header, body in zip(sections[::2], sections[1::2])}
    assert subjects == {
        "Ontology": ["<https://example.org/v>", "."],
        "Classes": [":Thing", "."],
        "Object Properties": [":a", "."],
        "Datatype Properties": [":b", "."],
        "Annotation Properties": ["dcterms:license", ".", ":c", "."],
        "Individuals": [":it", "."],
    }


def test_sections_do_not_change_the_triples(turtle: str) -> None:
    assert Graph().parse(data=turtle, format="turtle").isomorphic(Graph().parse(data=ONTOLOGY, format="turtle"))


def test_a_kind_without_subjects_has_no_section() -> None:
    turtle = Graph().parse(data=ONTOLOGY.replace(":it a :Thing .", ""), format="turtle").serialize(format="wot-turtle")
    assert "# Individuals" not in turtle


SHAPES = """
@prefix : <https://example.org/v#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .

:AShape a sh:NodeShape .
[] a sh:NodeShape ; sh:targetClass :B .
[] a owl:Ontology ; owl:versionInfo "1" .
"""


def test_shapes_start_with_their_header() -> None:
    turtle = Graph().parse(data=SHAPES, format="turtle").serialize(format="wot-shapes-turtle")
    first = next(line for line in turtle.splitlines() if line and not line.startswith("@prefix"))
    assert first == "[] a owl:Ontology ;"
    assert Graph().parse(data=turtle, format="turtle").isomorphic(Graph().parse(data=SHAPES, format="turtle"))
