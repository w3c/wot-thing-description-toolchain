"""Exit codes of the wot-toolchain command line interface and of the snippet validation script."""

import json
import re
import shutil
from pathlib import Path

import yaml
from click.testing import CliRunner, Result
import rdflib

from wot_toolchain.cli import main

REPO_CONFIG = Path(__file__).parents[3] / "wot-toolchain.yaml"
REPO = REPO_CONFIG.parent
TM_SCHEMA = REPO / "resources" / "upstream" / "schemas" / "tm-json-schema-validation.json"


def _config(tmp_path: Path, *generators: str, **spec) -> Path:
    """Write a copy of the repository config that runs only the named generators into tmp_path."""
    text = REPO_CONFIG.read_text(encoding="utf-8").replace(" resources/", f" {REPO}/resources/")
    data = yaml.safe_load(text.replace(f"{REPO}/resources/gens", str(tmp_path / "gens")))
    data["generators"] = {name: data["generators"][name] for name in generators}
    if spec:
        data["generators"]["spec"] |= spec
    config = tmp_path / "wot-toolchain.yaml"
    config.write_text(yaml.safe_dump(data), encoding="utf-8")
    return config


def test_missing_config_exits_3(tmp_path):
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(tmp_path / "nope.yaml")])
    assert result.exit_code == 3


def test_unknown_config_key_exits_3(tmp_path):
    config = tmp_path / "wot-toolchain.yaml"
    text = REPO_CONFIG.read_text(encoding="utf-8").replace(" resources/", f" {REPO_CONFIG.parent}/resources/")
    config.write_text(text + "bogus: 1\n", encoding="utf-8")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(config)])
    assert result.exit_code == 3


def test_missing_input_schema_exits_4(tmp_path):
    schema = tmp_path / "nope.yaml"
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(REPO_CONFIG), "-i", str(schema)])
    assert result.exit_code == 4


def test_removed_generate_docs_option_exits_2():
    result = CliRunner().invoke(main, ["generate-wot-resources", "-d"])
    assert result.exit_code == 2
    assert "No such option '-d'" in result.output


def _validate_snippets(tmp_path: Path, snippets: Path) -> Result:
    """Generate the JSON Schema into tmp_path and run the validate-snippets command against it."""
    config = _config(tmp_path, "jsonschema")
    assert CliRunner().invoke(main, ["generate-wot-resources", "-c", str(config)]).exit_code == 0
    td_schema = tmp_path / "gens" / "jsonschema" / "jsonschema.json"
    arguments = ["--snippets", str(snippets), "--td-schema", str(td_schema), "--tm-schema", str(TM_SCHEMA)]
    return CliRunner().invoke(main, ["validate-snippets", *arguments])


def test_validate_snippets_accepts_repository_snippets(tmp_path):
    result = _validate_snippets(tmp_path, REPO / "resources" / "snippets")
    assert result.exit_code == 0, result.output


def test_validate_snippets_rejects_td_snippet_that_generated_json_schema_rejects(tmp_path):
    snippets = tmp_path / "snippets"
    shutil.copytree(REPO / "resources" / "snippets", snippets)
    snippet = json.loads((snippets / "action-serialization.json").read_text(encoding="utf-8"))
    snippet["@type"] = []  # The upstream TD schema accepts an empty @type; the generated JSON Schema rejects it.
    (snippets / "action-serialization.json").write_text(json.dumps(snippet), encoding="utf-8")
    result = _validate_snippets(tmp_path, snippets)
    assert result.exit_code == 1
    assert "action-serialization.json: @type" in result.output


def test_validate_snippets_rejects_invalid_thing_model_snippet(tmp_path):
    snippets = tmp_path / "snippets"
    shutil.copytree(REPO / "resources" / "snippets", snippets)
    snippet = json.loads((snippets / "basic-on-off-tm.json").read_text(encoding="utf-8"))
    snippet["title"] = None
    (snippets / "basic-on-off-tm.json").write_text(json.dumps(snippet), encoding="utf-8")
    result = _validate_snippets(tmp_path, snippets)
    assert result.exit_code == 1
    assert "basic-on-off-tm.json: title" in result.output


def test_validate_snippets_without_json_schema_exits_2(tmp_path):
    arguments = ["--snippets", str(REPO / "resources" / "snippets"), "--tm-schema", str(TM_SCHEMA)]
    result = CliRunner().invoke(main, ["validate-snippets", *arguments, "--td-schema", str(tmp_path / "nope.json")])
    assert result.exit_code == 2
    assert "nope.json" in result.output


def test_prose_file_of_unknown_class_exits_5(tmp_path, caplog):
    prose = tmp_path / "sections"
    shutil.copytree(REPO / "resources" / "spec" / "sections", prose)
    (prose / "NoSuchClass.html").write_text("<p>Orphan.</p>\n", encoding="utf-8")
    config = _config(tmp_path, "spec", prose=str(prose))
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(config)])
    assert result.exit_code == 5
    assert "NoSuchClass.html" in caplog.text


def test_unwritable_assertions_csv_exits_5(tmp_path):
    blocker = tmp_path / "blocker"
    blocker.write_text("", encoding="utf-8")
    config = _config(tmp_path, "spec", assertions_csv=str(blocker / "assertions.csv"))
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(config)])
    assert result.exit_code == 5


def test_missing_graphviz_exits_5(tmp_path, monkeypatch, caplog):
    monkeypatch.setenv("PATH", str(tmp_path))
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(_config(tmp_path, "visualization"))])
    assert result.exit_code == 5
    assert "dot" in caplog.text


def test_invalid_snippet_metadata_exits_5(tmp_path, caplog):
    snippets = tmp_path / "snippets"
    shutil.copytree(REPO / "resources" / "snippets", snippets)
    metadata = yaml.safe_load((snippets / "_snippets.yaml").read_text(encoding="utf-8"))
    metadata["snippets"]["action-serialization"]["layout"] = "sidebar"
    (snippets / "_snippets.yaml").write_text(yaml.safe_dump(metadata), encoding="utf-8")
    config = _config(tmp_path, "spec", snippets=str(snippets))
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(config)])
    assert result.exit_code == 5
    assert "_snippets.yaml" in caplog.text
    assert "sidebar" in caplog.text


_RANGE_CONFLICT_SCHEMA = """\
id: https://example.org/probe
name: probe
prefixes:
  linkml: https://w3id.org/linkml/
  pb: https://example.org/probe#
default_prefix: pb
default_range: string
imports:
  - linkml:types
classes:
  Endpoint:
    class_uri: pb:Endpoint
    attributes:
      local:
        slot_uri: pb:local
        range: integer
  Other:
    class_uri: pb:Other
    attributes:
      local:
        slot_uri: pb:local
        range: {other_range}
"""


_BASE_SCHEMA = """
id: https://example.org/base
name: base
prefixes:
  linkml: https://w3id.org/linkml/
  base: https://example.org/base#
default_prefix: base
imports:
  - linkml:types
classes:
  Thing:
    class_uri: base:Thing
    tree_root: true
    attributes:
      label:
        slot_uri: base:label
        range: string
"""

_EXTENSION_SCHEMA = """
id: https://example.org/ext
name: ext
prefixes:
  linkml: https://w3id.org/linkml/
  base: https://example.org/base#
  ext: https://example.org/ext#
default_prefix: ext
imports:
  - linkml:types
  - base
classes:
  Gadget:
    is_a: Thing
    attributes:
      weight:
        range: integer
"""


def test_vocabulary_context_holds_only_the_terms_of_its_schema(tmp_path):
    (tmp_path / "base.yaml").write_text(_BASE_SCHEMA, encoding="utf-8")
    (tmp_path / "ext.yaml").write_text(_EXTENSION_SCHEMA, encoding="utf-8")
    vocabulary = {"schema": "ext.yaml", "prefix": "ext", "context": "ext-context.jsonld"}
    data = {"root_schema": "ext.yaml", "output_dir": "out", "vocabularies": [vocabulary]}
    data["generators"] = {"jsonldcontext": None}
    (tmp_path / "wot-toolchain.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(tmp_path / "wot-toolchain.yaml")])
    assert result.exit_code == 0
    contexts = tmp_path / "out" / "jsonldcontext"
    full = json.loads((contexts / "context.jsonld").read_text(encoding="utf-8"))["@context"]
    own = json.loads((contexts / "ext-context.jsonld").read_text(encoding="utf-8"))["@context"]
    assert {"label", "weight", "Thing", "Gadget"} <= full.keys()
    assert {"weight", "Gadget"} <= own.keys()
    assert not {"label", "Thing"} & own.keys()
    assert own["@vocab"] == "https://example.org/ext#"


_PARTS_SCHEMA = _BASE_SCHEMA + """      parts:
        slot_uri: base:hasPart
        range: Part
        multivalued: true
        inlined_as_list: true
  Part:
    class_uri: base:Part
    attributes:
      mass:
        slot_uri: base:mass
        range: integer
"""


def test_key_gets_its_term_only_inside_the_classes_that_have_it(tmp_path):
    (tmp_path / "base.yaml").write_text(_PARTS_SCHEMA, encoding="utf-8")
    vocabulary = {"schema": "base.yaml", "prefix": "base"}
    data = {"root_schema": "base.yaml", "output_dir": "out", "vocabularies": [vocabulary], "generators": {"jsonldcontext": None}}
    (tmp_path / "wot-toolchain.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(tmp_path / "wot-toolchain.yaml")])
    assert result.exit_code == 0
    context = json.loads((tmp_path / "out" / "jsonldcontext" / "context.jsonld").read_text(encoding="utf-8"))["@context"]
    assert {"label", "parts"} <= context.keys()
    assert "mass" not in context
    assert "mass" in context["parts"]["@context"]


def test_ontology_is_generated_for_a_vocabulary_the_root_schema_does_not_import(tmp_path):
    (tmp_path / "base.yaml").write_text(_BASE_SCHEMA, encoding="utf-8")
    (tmp_path / "ext.yaml").write_text(_EXTENSION_SCHEMA.replace("  Gadget:\n", "  Gadget:\n    class_uri: ext:Gadget\n"), encoding="utf-8")
    vocabulary = {"schema": "ext.yaml", "prefix": "ext", "ontology": "ext.ttl"}
    data = {"root_schema": "base.yaml", "output_dir": "out", "vocabularies": [vocabulary]}
    data["generators"] = {"owl": yaml.safe_load(REPO_CONFIG.read_text(encoding="utf-8"))["generators"]["owl"]}
    (tmp_path / "wot-toolchain.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(tmp_path / "wot-toolchain.yaml")])
    assert result.exit_code == 0
    ontology = rdflib.Graph().parse(tmp_path / "out" / "owl" / "ext.ttl")
    assert (rdflib.URIRef("https://example.org/ext#Gadget"), rdflib.RDF.type, rdflib.OWL.Class) in ontology


def test_diagram_is_drawn_for_a_vocabulary_the_root_schema_does_not_import(tmp_path):
    (tmp_path / "base.yaml").write_text(_BASE_SCHEMA, encoding="utf-8")
    (tmp_path / "ext.yaml").write_text(_EXTENSION_SCHEMA, encoding="utf-8")
    vocabulary = {"schema": "ext.yaml", "prefix": "ext", "diagram": "ext.svg"}
    data = {"root_schema": "base.yaml", "output_dir": "out", "vocabularies": [vocabulary]}
    data["generators"] = {"visualization": None}
    (tmp_path / "wot-toolchain.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(tmp_path / "wot-toolchain.yaml")])
    assert result.exit_code == 0
    assert "Gadget" in (tmp_path / "out" / "static" / "visualization" / "ext.svg").read_text(encoding="utf-8")


_MIXED_ARRAY_SCHEMA = _BASE_SCHEMA + """      scope:
        slot_uri: base:scope
        exactly_one_of:
          - range: uri
          - multivalued: true
            any_of:
              - range: uri
              - range: Any
      names:
        slot_uri: base:names
        exactly_one_of:
          - range: uri
          - multivalued: true
            any_of:
              - range: uri
  Any:
    class_uri: linkml:Any
"""


def test_diagram_shows_an_array_of_several_member_types_as_array(tmp_path):
    (tmp_path / "base.yaml").write_text(_MIXED_ARRAY_SCHEMA, encoding="utf-8")
    vocabulary = {"schema": "base.yaml", "prefix": "base", "diagram": "base.svg"}
    data = {"root_schema": "base.yaml", "output_dir": "out", "vocabularies": [vocabulary]}
    data["generators"] = {"visualization": {"range_labels": {"uri": "anyURI"}}}
    (tmp_path / "wot-toolchain.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(tmp_path / "wot-toolchain.yaml")])
    assert result.exit_code == 0, result.output
    dot = (tmp_path / "out" / "static" / "visualization" / "base.svg.dot").read_text(encoding="utf-8")
    types = {row.split("</FONT> : ")[0].rsplit(">", 1)[-1]: re.sub(r"<[^>]+>", "", row.split("</FONT> : ")[1].split("</TD>")[0]) for row in dot.split("<TR>") if "</FONT> : " in row}
    assert types["scope"] == "anyURI or Array"
    assert types["names"] == "anyURI or (Array of) anyURI"
    assert types["label"] == "string"
    assert '<FONT COLOR="black">Array</FONT>' in dot


_CARDINALITY_SCHEMA = _BASE_SCHEMA + """      parts:
        slot_uri: base:parts
        range: Part
        required: true
        multivalued: true
        inlined_as_list: true
      spare:
        slot_uri: base:spare
        range: Part
      extras:
        slot_uri: base:extras
        range: Part
        exactly_one_of:
          - range: Part
          - range: Part
            multivalued: true
  Part:
    class_uri: base:Part
    attributes:
      first:
        slot_uri: base:first
        range: string
      second:
        slot_uri: base:second
        range: string
      third:
        slot_uri: base:third
        range: string
    exactly_one_of:
      - slot_conditions:
          first:
            required: true
      - slot_conditions:
          second:
            required: true
  MultiLanguage:
    class_uri: base:MultiLanguage
    attributes:
      text:
        slot_uri: base:text
        range: string
"""


def test_diagram_takes_mandatory_and_multiplicity_from_the_schema(tmp_path):
    (tmp_path / "base.yaml").write_text(_CARDINALITY_SCHEMA, encoding="utf-8")
    vocabulary = {"schema": "base.yaml", "prefix": "base", "diagram": "base.svg"}
    data = {"root_schema": "base.yaml", "output_dir": "out", "vocabularies": [vocabulary]}
    data["generators"] = {"visualization": None}
    (tmp_path / "wot-toolchain.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(tmp_path / "wot-toolchain.yaml")])
    assert result.exit_code == 0, result.output
    dot = (tmp_path / "out" / "static" / "visualization" / "base.svg.dot").read_text(encoding="utf-8")
    rows = [re.sub(r"<[^>]+>", "", row).strip() for row in re.findall(r"<TR>.*?</TR>", dot, re.S)]
    assert {"parts [1..*]", "spare [0..1]", "extras [0..*]"} <= set(rows)
    assert {"first : string (mandatory)", "second : string (mandatory)", "third : string"} <= set(rows)
    assert "text : string" in rows


def test_diagram_leaves_out_what_the_specification_tables_leave_out(tmp_path):
    hidden = "      third:\n        annotations:\n          spec_exclude: true\n"
    (tmp_path / "base.yaml").write_text(_CARDINALITY_SCHEMA.replace("      third:\n", hidden), encoding="utf-8")
    vocabulary = {"schema": "base.yaml", "prefix": "base", "diagram": "base.svg"}
    data = {"root_schema": "base.yaml", "output_dir": "out", "vocabularies": [vocabulary]}
    data["generators"] = {"visualization": None}
    (tmp_path / "wot-toolchain.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(tmp_path / "wot-toolchain.yaml")])
    assert result.exit_code == 0, result.output
    dot = (tmp_path / "out" / "static" / "visualization" / "base.svg.dot").read_text(encoding="utf-8")
    rows = [re.sub(r"<[^>]+>", "", row).strip() for row in re.findall(r"<TR>.*?</TR>", dot, re.S)]
    assert "second : string (mandatory)" in rows
    assert not [row for row in rows if row.startswith("third")]


def test_diagram_declares_the_most_referenced_classes_first(tmp_path):
    (tmp_path / "base.yaml").write_text(_CARDINALITY_SCHEMA, encoding="utf-8")
    vocabulary = {"schema": "base.yaml", "prefix": "base", "diagram": "base.svg"}
    data = {"root_schema": "base.yaml", "output_dir": "out", "vocabularies": [vocabulary]}
    data["generators"] = {"visualization": None}
    (tmp_path / "wot-toolchain.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(tmp_path / "wot-toolchain.yaml")])
    assert result.exit_code == 0, result.output
    dot = (tmp_path / "out" / "static" / "visualization" / "base.svg.dot").read_text(encoding="utf-8")
    assert re.findall(r'^  "(\w+)" \[label=', dot, re.M) == ["Part", "Thing", "MultiLanguage"]


def _generated_files(tmp_path: Path, name: str, vocabularies: list[dict[str, str]]) -> dict[str, bytes]:
    """Generate every artifact of ``vocabularies`` into the directory ``name`` and return the bytes of each file."""
    generators = yaml.safe_load(REPO_CONFIG.read_text(encoding="utf-8"))["generators"]
    data = {"root_schema": "base.yaml", "output_dir": name, "vocabularies": vocabularies}
    data["generators"] = {"jsonschema": {"top_class": "Thing"}, "jsonldcontext": None, "shacl": None, "owl": generators["owl"]}
    (tmp_path / "wot-toolchain.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(tmp_path / "wot-toolchain.yaml")])
    assert result.exit_code == 0, result.output
    out = tmp_path / name
    return {path.relative_to(out).as_posix(): path.read_bytes() for path in sorted(out.rglob("*")) if path.is_file()}


def test_extension_vocabulary_leaves_the_existing_artifacts_unchanged(tmp_path):
    (tmp_path / "base.yaml").write_text(_PARTS_SCHEMA, encoding="utf-8")
    (tmp_path / "ext.yaml").write_text(_EXTENSION_SCHEMA.replace("  Gadget:\n", "  Gadget:\n    class_uri: ext:Gadget\n"), encoding="utf-8")
    base = {"schema": "base.yaml", "prefix": "base", "ontology": "base.ttl", "context": "base-context.jsonld"}
    extension = {"schema": "ext.yaml", "prefix": "ext", "ontology": "ext.ttl", "context": "ext-context.jsonld"}
    alone = _generated_files(tmp_path, "alone", [base])
    extended = _generated_files(tmp_path, "extended", [base, extension])
    assert alone
    assert {name: extended.get(name) for name in alone} == alone
    assert extended.keys() - alone.keys() == {"owl/ext.ttl", "jsonldcontext/ext-context.jsonld"}


def test_term_named_like_a_prefix_exits_4(tmp_path, caplog):
    schema = _BASE_SCHEMA.replace("label:", "base:")
    assert schema != _BASE_SCHEMA
    (tmp_path / "base.yaml").write_text(schema, encoding="utf-8")
    vocabulary = {"schema": "base.yaml", "prefix": "base"}
    data = {"root_schema": "base.yaml", "output_dir": "out", "vocabularies": [vocabulary]}
    data["generators"] = {"jsonldcontext": None}
    (tmp_path / "wot-toolchain.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(tmp_path / "wot-toolchain.yaml")])
    assert result.exit_code == 4
    assert "term 'base' has the name of a prefix; in a JSON-LD context it would replace the prefix." in caplog.text


def _one_ontology_config(tmp_path: Path, other_range: str) -> Path:
    """Write a schema whose two classes define pb:local, and a config that generates only its ontology."""
    (tmp_path / "probe.yaml").write_text(_RANGE_CONFLICT_SCHEMA.format(other_range=other_range), encoding="utf-8")
    vocabulary = {"schema": "probe.yaml", "prefix": "pb", "ontology": "probe.ttl"}
    data = {"root_schema": "probe.yaml", "output_dir": "out", "vocabularies": [vocabulary]}
    data["generators"] = {"owl": yaml.safe_load(REPO_CONFIG.read_text(encoding="utf-8"))["generators"]["owl"]}
    config = tmp_path / "wot-toolchain.yaml"
    config.write_text(yaml.safe_dump(data), encoding="utf-8")
    return config


def test_one_property_with_two_ranges_exits_4(tmp_path, caplog):
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(_one_ontology_config(tmp_path, "string"))])
    assert result.exit_code == 4
    expected = "has range 'integer' in class 'Endpoint' and 'string' in class 'Other'; one property has one range."
    assert f"property <https://example.org/probe#local> {expected}" in caplog.text


def test_one_property_with_one_range_in_two_classes_is_generated(tmp_path):
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(_one_ontology_config(tmp_path, "integer"))])
    assert result.exit_code == 0
    ontology = rdflib.Graph().parse(tmp_path / "out" / "owl" / "probe.ttl")
    assert list(ontology.objects(rdflib.URIRef("https://example.org/probe#local"), rdflib.RDFS.range)) == [
        rdflib.XSD.integer
    ]


def test_spec_is_generated_from_another_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = _config(tmp_path, "spec", output=str(tmp_path / "gens" / "index.html"))
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(config)])
    assert result.exit_code == 0
    assert (tmp_path / "gens" / "index.html").stat().st_size > 0
    assert (tmp_path / "gens" / "static" / "visualization" / "binding-templates.svg").is_file()


def test_spec_without_figures_copies_none(tmp_path):
    config = _config(tmp_path, "spec", output=str(tmp_path / "gens" / "index.html"))
    data = yaml.safe_load(config.read_text(encoding="utf-8"))
    del data["generators"]["spec"]["figures"]
    config.write_text(yaml.safe_dump(data), encoding="utf-8")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(config)])
    assert result.exit_code == 0
    assert not (tmp_path / "gens" / "static").exists()


def _spec_without_snippets(tmp_path: Path, template_body: str) -> Path:
    """Write a config whose spec has no snippets and whose glossary has the one term every class table links to."""
    (tmp_path / "base.yaml").write_text(_BASE_SCHEMA, encoding="utf-8")
    (tmp_path / "glossary.yaml").write_text("terms:\n  Vocabulary term:\n    id: dfn-vocab-term\n", encoding="utf-8")
    template = '<html><body>%s<section id="sec-base">%%s</section></body></html>' % template_body
    (tmp_path / "index.template.html").write_text(template, encoding="utf-8")
    spec = {"template": "index.template.html", "output": "gens/index.html", "glossary": "glossary.yaml"}
    spec["sections"] = [{"id": "sec-base", "schema": "base.yaml"}]
    data = {"root_schema": "base.yaml", "output_dir": "gens", "generators": {"spec": spec}}
    data["vocabularies"] = [{"schema": "base.yaml", "prefix": "base"}]
    config = tmp_path / "wot-toolchain.yaml"
    config.write_text(yaml.safe_dump(data), encoding="utf-8")
    return config


def test_spec_is_generated_without_snippets(tmp_path):
    config = _spec_without_snippets(tmp_path, "")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(config)])
    assert result.exit_code == 0
    assert 'id="thing"' in (tmp_path / "gens" / "index.html").read_text(encoding="utf-8")


def test_spec_without_glossary_is_rejected(tmp_path, caplog):
    config = _spec_without_snippets(tmp_path, "")
    data = yaml.safe_load(config.read_text(encoding="utf-8"))
    del data["generators"]["spec"]["glossary"]
    config.write_text(yaml.safe_dump(data), encoding="utf-8")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(config)])
    assert result.exit_code == 5
    assert "[=Vocabulary term=]" in caplog.text


def test_snippet_in_template_without_snippets_directory_is_rejected(tmp_path, caplog):
    config = _spec_without_snippets(tmp_path, "%snippet('simple-td')%")
    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(config)])
    assert result.exit_code != 0
    assert "simple-td" in caplog.text + result.output


def test_class_defined_in_two_schemas_exits_4(tmp_path, caplog):
    config = _one_ontology_config(tmp_path, "integer")
    probe = yaml.safe_load((tmp_path / "probe.yaml").read_text(encoding="utf-8"))
    probe["imports"] = [*probe.get("imports", []), "other"]
    (tmp_path / "probe.yaml").write_text(yaml.safe_dump(probe), encoding="utf-8")
    other = {
        "id": "https://example.org/other",
        "name": "other",
        "prefixes": {"ot": "https://example.org/other#"},
        "default_prefix": "ot",
        "classes": {"Endpoint": {"class_uri": "ot:Endpoint"}},
    }
    (tmp_path / "other.yaml").write_text(yaml.safe_dump(other), encoding="utf-8")

    result = CliRunner().invoke(main, ["generate-wot-resources", "-c", str(config)])

    assert result.exit_code == 4
    assert "class 'Endpoint' is defined in schema 'other' and in schema 'probe'" in caplog.text
