"""The generated JSON Schema states the metadata of the schema its profile narrows, where the profile states none."""

import json
from pathlib import Path
from typing import Any

import pytest
from linkml_runtime.linkml_model.meta import SchemaDefinition
from linkml_runtime.utils.schemaview import SchemaView

from wot_toolchain.artifacts.jsonschema.generator import WotJsonSchemaGenerator
from wot_toolchain.artifacts.jsonschema.options import JsonSchemaOptions
from wot_toolchain.artifacts.metadata import schema_metadata
from wot_toolchain.config import load_config

ROOT = Path(__file__).resolve().parents[4]
PROFILE = ROOT / "resources" / "schemas" / "profiles" / "td_jsonschema.yaml"


@pytest.fixture(scope="module")
def schema() -> SchemaDefinition:
    return SchemaView(str(ROOT / "resources" / "schemas" / "thing_description.yaml"), merge_imports=True).schema


@pytest.fixture(scope="module")
def profile() -> SchemaDefinition:
    return SchemaView(str(PROFILE), merge_imports=True).schema


@pytest.fixture(scope="module")
def document(schema: SchemaDefinition, profile: SchemaDefinition) -> dict[str, Any]:
    options = JsonSchemaOptions(top_class=load_config(ROOT / "wot-toolchain.yaml").top_class, profiled=schema)
    return json.loads(WotJsonSchemaGenerator.from_options(profile, options).serialize())


def test_profile_repeats_no_metadata_of_the_schema_it_narrows(schema: SchemaDefinition, profile: SchemaDefinition) -> None:
    repeated = {key for key, value in schema_metadata(profile).items() if schema_metadata(schema).get(key) == value}
    assert not repeated


def test_json_schema_states_the_fields_of_the_schema(schema: SchemaDefinition, document: dict[str, Any]) -> None:
    stated = {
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
    }
    assert all(stated.values()), "the schema leaves a metadata field empty"
    assert {key: document.get(key) for key in stated} == stated
