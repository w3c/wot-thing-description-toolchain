"""The generated JSON Schema states the version of the schema its profile narrows, and no RDF metadata."""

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


def test_json_schema_states_the_version_of_its_profile(profile: SchemaDefinition, document: dict[str, Any]) -> None:
    assert profile.version, "the profile states no version"
    assert document["version"] == profile.version


def test_json_schema_states_no_rdf_metadata(document: dict[str, Any]) -> None:
    assert not [key for key in document if ":" in key]
