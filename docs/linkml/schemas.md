# Schemas

A schema is one YAML file. Its header names the vocabulary, gives it an IRI, and lists the prefixes and other schemas it uses.
Classes, slots, types and enums follow below the header.

| Key | What it does |
|---|---|
| `id` | The IRI of the vocabulary. |
| `name` | A short name for the schema. |
| `prefixes` | Short names for IRIs, so you can write `lamp:Mode` instead of the full IRI. |
| `default_prefix` | The prefix of the schema's own terms. Must be one of `prefixes`. |
| `imports` | Other schemas to load. `linkml:types` gives the built-in [types](types.md). |
| `default_range` | The [type](types.md) of a slot that names no `range`. |

## Example

```yaml
id: https://example.org/lamp
name: lamp
title: Lamp
description: A vocabulary for dimmable lamps.
version: "1.0"
prefixes:
  linkml: https://w3id.org/linkml/
  lamp: https://example.org/lamp#
default_prefix: lamp
default_range: string
imports:
  - linkml:types
```

## Output

The header of the ontology (`owl/lamp.ttl`):

```turtle
<https://example.org/lamp>
    rdf:type owl:Ontology ;
    dcterms:title "Lamp Ontology"@en ;
    rdfs:label "Lamp"@en ;
    rdfs:comment "A vocabulary for dimmable lamps."@en ;
    vann:preferredNamespacePrefix "lamp" ;
    vann:preferredNamespaceUri "https://example.org/lamp#" ;
    owl:versionInfo "1.0" ;
.
```

The JSON Schema uses the `id` as its `$id`, and the `title` as its `title`.
