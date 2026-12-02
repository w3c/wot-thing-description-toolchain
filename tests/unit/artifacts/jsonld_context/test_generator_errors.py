"""Tests for the schema errors of the JSON-LD context generator."""

from pathlib import Path

import pytest
from linkml_runtime.utils.schemaview import SchemaView

from wot_toolchain.artifacts.jsonld_context.generator import WotContextGenerator
from wot_toolchain.artifacts.jsonld_context.options import JsonLdContextOptions
from wot_toolchain.errors import SchemaError

_HEADER = """
id: https://example.org/s
name: s
prefixes:
  linkml: https://w3id.org/linkml/
  ex: https://example.org/s#
  title: https://example.org/title#
default_prefix: ex
default_range: string
imports:
  - linkml:types
"""


def _context(tmp_path: Path, body: str) -> str:
    """Generate the context of a schema made of the shared header and ``body``."""
    path = tmp_path / "schema.yaml"
    path.write_text(_HEADER + body, encoding="utf-8")
    schema = SchemaView(str(path), merge_imports=True).schema
    return WotContextGenerator.from_options(schema, JsonLdContextOptions()).serialize()


def test_term_named_like_a_kept_prefix_is_rejected(tmp_path: Path) -> None:
    body = """
emit_prefixes: [title]
classes:
  Root:
    tree_root: true
    attributes:
      title: {}
"""
    with pytest.raises(SchemaError, match="term 'title' has the name of a prefix"):
        _context(tmp_path, body)


def test_slot_with_index_and_container_is_rejected(tmp_path: Path) -> None:
    body = """
classes:
  Root:
    tree_root: true
    attributes:
      items:
        multivalued: true
        annotations:
          jsonld_index: ex:name
          jsonld_container: "@set"
"""
    with pytest.raises(SchemaError, match="has both 'jsonld_index' and 'jsonld_container'"):
        _context(tmp_path, body)


def test_unknown_container_is_rejected(tmp_path: Path) -> None:
    body = """
classes:
  Root:
    tree_root: true
    attributes:
      items:
        multivalued: true
        annotations:
          jsonld_container: "@bag"
"""
    with pytest.raises(SchemaError, match="jsonld_container '@bag' is not one of"):
        _context(tmp_path, body)


def test_class_with_one_key_for_two_properties_is_rejected(tmp_path: Path) -> None:
    body = """
classes:
  Root:
    tree_root: true
    slots: [first, second]
slots:
  first:
    alias: value
    slot_uri: ex:first
  second:
    alias: value
    slot_uri: ex:second
"""
    with pytest.raises(SchemaError, match="class 'Root' has the key 'value' twice"):
        _context(tmp_path, body)


def test_key_whose_nodes_hold_it_again_with_other_meanings_is_rejected(tmp_path: Path) -> None:
    body = """
classes:
  Root:
    tree_root: true
    attributes:
      v: {slot_uri: ex:holds, range: C}
  Other:
    attributes:
      v: {slot_uri: ex:text}
  C:
    attributes:
      v: {slot_uri: ex:holds, range: D}
      w: {slot_uri: ex:w1}
  D:
    attributes:
      v: {slot_uri: ex:holds, range: C}
      w: {slot_uri: ex:w2}
"""
    with pytest.raises(SchemaError, match="holds nodes that hold it again with other meanings"):
        _context(tmp_path, body)


def test_key_with_two_meanings_under_one_slot_is_rejected(tmp_path: Path) -> None:
    body = """
classes:
  Root:
    tree_root: true
    attributes:
      child: {range: Base}
  Base: {}
  One:
    is_a: Base
    attributes:
      v: {slot_uri: ex:v1}
  Two:
    is_a: Base
    attributes:
      v: {slot_uri: ex:v2}
"""
    with pytest.raises(SchemaError, match="and one slot can hold both classes"):
        _context(tmp_path, body)


def test_map_key_that_the_holding_class_means_otherwise_is_rejected(tmp_path: Path) -> None:
    body = """
classes:
  Root:
    tree_root: true
    attributes:
      name: {slot_uri: ex:label}
      items:
        range: Item
        multivalued: true
        inlined: true
        annotations:
          jsonld_index: ex:name
  Item:
    attributes:
      name: {slot_uri: ex:name, identifier: true}
"""
    with pytest.raises(SchemaError, match="the map 'items' is keyed by 'name'"):
        _context(tmp_path, body)


def test_index_that_names_no_map_key_property_is_rejected(tmp_path: Path) -> None:
    body = """
classes:
  Root:
    tree_root: true
    attributes:
      items:
        range: Item
        multivalued: true
        inlined: true
        annotations:
          jsonld_index: ex:missing
  Item:
    attributes:
      name: {slot_uri: ex:name, identifier: true}
"""
    with pytest.raises(SchemaError, match="jsonld_index 'ex:missing' must be the slot_uri"):
        _context(tmp_path, body)
