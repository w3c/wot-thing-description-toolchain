"""The generated context document states the metadata of the schema it is generated from."""

import json
from pathlib import Path
from typing import Any

import pytest
from linkml_runtime.linkml_model.meta import SchemaDefinition
from linkml_runtime.utils.schemaview import SchemaView

from wot_toolchain.artifacts.jsonld_context.generator import WotContextGenerator
from wot_toolchain.config import load_config

ROOT = Path(__file__).resolve().parents[4]


@pytest.fixture(scope="module")
def schema() -> SchemaDefinition:
    return SchemaView(str(ROOT / "resources" / "schemas" / "thing_description.yaml"), merge_imports=True).schema


@pytest.fixture(scope="module")
def document(schema: SchemaDefinition) -> dict[str, Any]:
    options = load_config(ROOT / "wot-toolchain.yaml").jsonld_context
    return json.loads(WotContextGenerator.from_options(schema, options).serialize())


def test_context_document_states_the_fields_of_the_schema(schema: SchemaDefinition, document: dict[str, Any]) -> None:
    stated = {key: value for key, value in document.items() if key != "@context"}
    assert stated == {
        "title": schema.title,
        "description": " ".join(schema.description.split()),
        "version": schema.version,
        "dcterms:license": schema.license,
        "dcterms:creator": schema.created_by,
        "dcterms:contributor": list(schema.contributors),
        "dcterms:created": schema.created_on,
        "dcterms:modified": schema.last_updated_on,
        "rdfs:seeAlso": list(schema.see_also),
        "dcterms:publisher": {
            "@type": "schemaorg:Organization",
            "schemaorg:name": "W3C Web of Things Working Group",
            "schemaorg:url": "https://www.w3.org/WoT/WG/",
        },
        "owl:priorVersion": "https://www.w3.org/2022/wot/td/v1.1",
    }
    assert all(stated.values()), "the schema leaves a metadata field empty"


def test_context_is_the_last_member_of_the_document(document: dict[str, Any]) -> None:
    assert list(document)[-1] == "@context"
