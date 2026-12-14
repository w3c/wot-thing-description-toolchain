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

## Example

A config with only the required fields, for the schema from [Writing a schema](writing-a-schema.md)
saved as `resources/schemas/example.yaml`:

```yaml
root_schema: resources/schemas/example.yaml
output_dir: resources/gens

vocabularies:
  - schema: resources/schemas/example.yaml
    prefix: eg                # the default_prefix of the schema

generators:
  jsonldcontext:              # at least one generator; this one needs no settings
```

It writes `resources/gens/jsonldcontext/context.jsonld`. For a config that uses every generator, see the
[`wot-toolchain.yaml`](https://github.com/w3c/wot-thing-description-toolchain/blob/main/wot-toolchain.yaml)
of the WoT Thing Description.

Run it from the folder that holds the config:

```bash
uv run wot-toolchain generate-wot-resources
```
