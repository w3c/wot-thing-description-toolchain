# Configuration

Your project needs a `wot-toolchain.yaml` file at its root.
It tells the toolchain which schemas to read, what to generate and where.

!!! note "Before you start"
    You need at least one LinkML schema. See [Writing a schema](writing-a-schema.md).
    New to LinkML? Start with the [LinkML tutorial](https://linkml.io/linkml/intro/tutorial.html).

## Project structure

```text
my-project/
├─ resources/
│  ├─ schemas/
│  │  └─ main.yaml        ← your LinkML schema(s)
│  └─ gens/               ← generated files land here
├─ src/
│  └─ ...                 ← your own code (not read by the tool)
└─ wot-toolchain.yaml     ← the config, next to resources/
```

## Required Fields

There are four required fields you have to fill in the `wot-toolchain.yaml` before running the tool:

## root_schema

The schema the tool opens first. It loads every schema this file imports, too.

```text
root_schema ──► main.yaml
                  │ imports
                  ├─ part_a.yaml
                  └─ part_b.yaml   ← all three are loaded
```

Pick the schema that imports the others. If you have only one schema, use that one.

```yaml
root_schema: resources/schemas/main.yaml
```

## output_dir

The folder where generated files are written. Required.

```yaml
output_dir: resources/gens
```

```text
resources/gens/
├─ jsonschema/            ← one folder per generator
├─ shacl/
├─ owl/
└─ static/visualization/  ← diagrams
```

## vocabularies

The schemas that get their own diagram, ontology or spec section.
Add one entry per schema. At least one is required.

```yaml
vocabularies:
  - schema: resources/schemas/main.yaml  # required
    prefix: main                         # required, unique
    diagram: main.svg                    # optional
    ontology: main.ttl                   # optional
    context: main-context.jsonld         # optional
```

`context` names a second [JSON-LD context](generators/jsonldcontext.md), written next to `context.jsonld`, that holds
only the terms of this schema. It must end in `.jsonld` and can't be `context.jsonld`.

## generators

Here you can define what outputs you want. Below a list of outputs that are supported by the tool.
You just have to list its name, even with nothing after it:

```yaml
generators:
  jsonschema:
    top_class: MyThing
  shacl:          # no settings needed
```

But for some outputs some fields needed for generation process. Look into the table depending which files you want to generate.


| Generator | Produces | Details |
|---|---|---|
| `jsonschema` | JSON Schema | [JSON Schema](generators/jsonschema.md) |
| `visualization` | SVG class diagrams | [SVG diagrams](generators/visualization.md) |
| `spec` | HTML specification | [HTML specification](generators/spec.md) |
| `shacl` | SHACL shapes | [SHACL shapes](generators/shacl.md) |
| `jsonldcontext` | JSON-LD context | [JSON-LD context](generators/jsonldcontext.md) |
| `owl` | OWL ontologies | [OWL ontologies](generators/owl.md) |
| `linkml` | Merged LinkML schema | [Merged LinkML schema](generators/linkml.md) |

## Example: the WoT Thing Description

```yaml
# wot-toolchain config of the WoT Thing Description.
# Paths are relative to the directory of this file.

root_schema: resources/schemas/thing_description.yaml
output_dir: resources/gens

vocabularies:
  - schema: resources/schemas/thing_description.yaml
    prefix: td
    diagram: td.svg
    ontology: td.ttl
    context: td-context.jsonld
  - schema: resources/schemas/hypermedia.yaml
    prefix: hctl
    diagram: hctl.svg
    ontology: hctl.ttl
    context: hypermedia-context.jsonld
  - schema: resources/schemas/wot_security.yaml
    prefix: wotsec
    diagram: wotsec.svg
    ontology: wotsec.ttl
    context: wot-security-context.jsonld
  - schema: resources/schemas/jsonschema.yaml
    prefix: jsonschema
    diagram: jsonschema.svg
    ontology: jsonschema.ttl
    context: json-schema-context.jsonld

generators:
  jsonschema:
    top_class: JsonThing
    schema: resources/schemas/profiles/td_jsonschema.yaml
  jsonldcontext:
    keyword_aliases:
      id: "@id"
  shacl:
  owl:
    metadata_profile: rdfs
    only_root_schema: true
    permissible_values: instance
  linkml:
  visualization:
    # The class diagrams name these LinkML ranges as the published TD specification does.
    range_labels:
      Any: any type
      uri: anyURI
      uriorcurie: anyURI
      datetime: dateTime
      NonNegativeInteger: unsignedInt
      decimal: double
  spec:
    template: resources/index.template.html
    output: resources/gens/index.html
    # The type column of the vocabulary tables names these LinkML ranges as the published TD specification does.
    range_labels:
      Any: any type
      linkml:Any: any type
      langString: rdf:langString
      uri: anyURI
      uriorcurie: anyURI
      datetime: dateTime
      NonNegativeInteger: unsignedInt
      decimal: double
    # The "with default" assignment in the vocabulary tables links to this section of the TD specification template.
    default_values_anchor: sec-default-values
    sections:
      - id: sec-core-vocabulary-definition
        schema: resources/schemas/thing_description.yaml
      - id: sec-data-schema-vocabulary-definition
        schema: resources/schemas/jsonschema.yaml
      - id: sec-security-vocabulary-definition
        schema: resources/schemas/wot_security.yaml
      - id: sec-hypermedia-vocabulary-definition
        schema: resources/schemas/hypermedia.yaml
    # Prose of the class sections: <Class>.html after the vocabulary table, <Class>.intro.html before it.
    prose: resources/spec/sections
    # Hand-drawn figures of the TD specification, copied next to the generated class diagrams.
    figures: resources/static/visualization
    snippets: resources/snippets
    glossary: resources/xref/glossary.yaml
    # Assertions that are tested but are not in the specification. They are added to assertions_csv.
    extra_asserts: resources/upstream/extra-asserts.html
    assertions_csv: resources/gens/assertions/assertions.csv
```

Run it from the folder that holds the config:

```bash
wot-toolchain generate-wot-resources -c wot-toolchain.yaml
```
