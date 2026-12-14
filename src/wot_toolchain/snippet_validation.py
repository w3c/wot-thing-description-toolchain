"""Validate the specification snippets against the Thing Description and Thing Model JSON Schemas."""

import json
from pathlib import Path
from typing import Any

import yaml
from jsonschema.exceptions import SchemaError
from jsonschema.protocols import Validator
from jsonschema.validators import validator_for

METADATA_FILE = "_snippets.yaml"
THING_MODEL_TYPE = "tm:ThingModel"


class UnusableInput(Exception):
    """A JSON Schema or the snippet metadata cannot be used."""


def load_validator(schema_path: Path) -> Validator:
    """Return a validator of the dialect that the JSON Schema at ``schema_path`` declares in ``$schema``."""
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise UnusableInput(f"{schema_path}: JSON Schema could not be read: {exc}") from exc
    validator_class = validator_for(schema, default=None)
    if validator_class is None:
        raise UnusableInput(f'{schema_path}: "$schema" is missing or names an unsupported JSON Schema dialect.')
    try:
        validator_class.check_schema(schema)
    except SchemaError as exc:
        raise UnusableInput(f"{schema_path}: not a valid JSON Schema: {exc.message}") from exc
    return validator_class(schema)


def load_metadata(snippets_dir: Path) -> dict[str, dict[str, Any]]:
    """Return the metadata of every snippet that ``_snippets.yaml`` lists."""
    path = snippets_dir / METADATA_FILE
    try:
        metadata = yaml.safe_load(path.read_text(encoding="utf-8"))
        return {name: entry or {} for name, entry in metadata["snippets"].items()}
    except (OSError, yaml.YAMLError, AttributeError, KeyError, TypeError) as exc:
        raise UnusableInput(f"{path}: snippet metadata could not be read: {exc!r}") from exc


def snippet_errors(path: Path, td_validator: Validator, tm_validator: Validator) -> list[str]:
    """Return one message for each reason the snippet at ``path`` is invalid."""
    try:
        snippet = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        return [f"{path.name}: could not be read: {exc}"]
    except json.JSONDecodeError as exc:
        return [f"{path.name}: not JSON: {exc}"]
    is_thing_model = isinstance(snippet, dict) and snippet.get("@type") == THING_MODEL_TYPE
    validator = tm_validator if is_thing_model else td_validator
    return [
        f"{path.name}: {'.'.join(map(str, error.absolute_path)) or '(root)'} — {error.message}"
        f" [schema: {'/'.join(map(str, error.absolute_schema_path))}]"
        for error in validator.iter_errors(snippet)
    ]


def validate_snippets(snippets_dir: Path, td_schema: Path, tm_schema: Path) -> tuple[int, int, list[str]]:
    """Return how many snippets were validated, how many were skipped and one message for each error."""
    td_validator, tm_validator = load_validator(td_schema), load_validator(tm_schema)
    metadata = load_metadata(snippets_dir)
    validated = [name for name, entry in metadata.items() if entry.get("validate") is not False]
    errors = [
        message
        for name in validated
        for message in snippet_errors(snippets_dir / f"{name}.json", td_validator, tm_validator)
    ]
    return len(validated), len(metadata) - len(validated), errors
