# WoT Toolchain

The WoT Toolchain generates the artifacts of a Web of Things (WoT) vocabulary from LinkML schemas written in YAML:
JSON Schema, JSON-LD context, SHACL shapes, OWL ontologies, SVG class diagrams and an HTML specification.
It is built on [LinkML](https://linkml.io), with extra rules for what WoT specifications need.

## Why this tool

A WoT vocabulary, like the [Thing Description](https://www.w3.org/TR/wot-thing-description11/),
is published in many forms at once. Written by hand, they drift apart: a term is added to the specification
but not to the JSON Schema, or the ontology has a different range than the SHACL shape.

With this tool, the LinkML schema is the only source:

```text
                         ┌─► JSON Schema       validates JSON documents
                         ├─► JSON-LD context   reads JSON as RDF
LinkML schema(s) ───────►├─► SHACL shapes      validates RDF data
  + wot-toolchain.yaml   ├─► OWL ontologies    defines the terms
                         ├─► SVG diagrams      shows the classes
                         └─► HTML spec         tables of every term, in your template
```

Change the schema, run the tool, and every artifact changes with it.

Plain LinkML generators can do much of this, but not in the shape WoT specifications publish.
This tool adds what's missing: JSON maps keyed by name, discriminated unions, the published ontology layout,
specification tables with testable assertions, and more.
See [LinkML gaps](contributing/linkml-gaps.md) for the full list.

## Where to start

1. [Install](install.md) the tool.
2. [Write a LinkML schema](writing-a-schema.md) for your vocabulary.
3. [Configure](configuration.md) which artifacts to generate.
4. Look up the settings of each artifact under **Generators**.
