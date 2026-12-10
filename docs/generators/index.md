# Generators

A generator writes one kind of artifact from your schema. Turn it on by listing its key under `generators`
in [`wot-toolchain.yaml`](../configuration.md). This page covers what all generators share.
Each generator's own page lists its settings, output and errors.

## Generators at a glance

| Key | Writes | Output, under `output_dir` | Required settings | Needs |
|---|---|---|---|---|
| [`jsonschema`](jsonschema.md) | JSON Schema | `jsonschema/jsonschema.json` | `top_class` | |
| [`shacl`](shacl.md) | SHACL shapes | `shacl/shapes.shacl.ttl` | | |
| [`jsonldcontext`](jsonldcontext.md) | JSON-LD context | `jsonldcontext/context.jsonld` | | |
| [`owl`](owl.md) | OWL ontologies | `owl/<ontology>` | `ontology` on a vocabulary | |
| [`linkml`](linkml.md) | Merged LinkML schema | `linkml/linkml.yaml` | | |
| [`visualization`](visualization.md) | SVG class diagrams | `static/visualization/<diagram>` | `diagram` on a vocabulary | [Graphviz](https://graphviz.org/download/) |
| [`spec`](spec.md) | HTML specification | the path in `output` | `template`, `output`, `sections` | |

## What a generator reads

Every generator reads the **root schema** with all its imports merged into one, except in these cases:

- `jsonschema` reads the schema in its `schema` setting instead, if you set one. See [Validation profile](jsonschema.md#validation-profile).
- `owl`, `visualization` and `spec` write one file or section per schema. The `vocabularies` list of the config
  says which schemas get one:

| Vocabulary field | Used by |
|---|---|
| `ontology` | `owl`: one ontology per vocabulary that has it |
| `diagram` | `visualization`: one diagram per vocabulary that has it |
| `schema` | `spec`: every `sections[].schema` must be the schema of a vocabulary |

## How a run works

```bash
wot-toolchain generate-wot-resources -c wot-toolchain.yaml
```

- **Every listed generator runs.** No option runs only one of them. To leave a generator out, remove its key from
  `generators`.
- **The order is fixed**, whatever the order in the config:

    ```text
    jsonschema → shacl → jsonldcontext → owl → linkml → visualization → spec
    ```

    `spec` runs last, so it can show the diagrams.
- **The first failure stops the run.** Files that earlier generators wrote stay in place, and later generators don't run.

### Command-line options

| Option | What it does |
|---|---|
| `-c`, `--config` | The config file. Default: `wot-toolchain.yaml`. |
| `-i`, `--input_schema` | Replaces `root_schema`. The `jsonschema` `schema` setting still applies. |
| `--assertions-csv` | Replaces `spec.assertions_csv`. The path is relative to the current directory, not the config. |
| `--extra-asserts` | Replaces `spec.extra_asserts`. The path is relative to the current directory, not the config. |
| `-v`, `-vv` | Shows progress messages, or progress and debug messages. Put it before the command: `wot-toolchain -v generate-wot-resources`. |
| `-q` | Shows errors only. Wins over `-v`. |

### Exit codes

The **Errors** section of each generator page names the exit code of each failure.

| Code | Meaning |
|---|---|
| 0 | Every generator succeeded. |
| 1 | Unexpected error, with a Python traceback. |
| 2 | Wrong command-line usage. |
| 3 | The config is missing or invalid, e.g. a missing required setting or a path that doesn't exist. |
| 4 | A LinkML schema is missing or invalid. |
| 5 | A generator failed. The message starts with the generator's key. |

## The examples

Each generator page ends with the output for the lamp schema from [Writing a schema](../writing-a-schema.md#example).
The output is shortened where it says so.
