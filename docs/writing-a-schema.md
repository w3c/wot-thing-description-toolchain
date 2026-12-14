# Writing a schema

Your schema is a normal [LinkML](https://linkml.io) schema.
This page lists only the rules where the WoT Toolchain differs from plain LinkML.
New to LinkML? Start with the [LinkML tutorial](https://linkml.io/linkml/intro/tutorial.html).

If you have already a LinkML schema file the go to [Configuration](configuration.md)
Otherwise create new example.yaml schema file with an example content:

## Example

```yaml
id: https://example.org/lamp
name: example
prefixes:
  linkml: https://w3id.org/linkml/
  eg: https://example.org/lamp#
default_prefix: eg            # use this as `prefix` in wot-toolchain.yaml
default_range: string
imports:
  - linkml:types

classes:
  Lamp:
    class_uri: eg:Lamp        # needed to appear in the ontology
    tree_root: true
    description: A lamp that can be dimmed.
    attributes:
      brightnessLevel:          # = the JSON key, so camelCase
        slot_uri: eg:hasBrightnessLevel
        description: Brightness in percent.
        range: integer
      modes:
        slot_uri: eg:hasMode
        description: Light modes, keyed by name.
        range: Mode
        multivalued: true
        inlined: true           # + identifier in Mode → a JSON map

  Mode:
    class_uri: eg:Mode
    description: A named light mode.
    attributes:
      name:
        identifier: true        # the map key, not a JSON member
        annotations:
          spec_exclude: true
      color:
        slot_uri: eg:hasColor
        description: Color of the light.
        range: ColorType

enums:
  ColorType:
    enum_uri: eg:ColorType    # needed to appear in the ontology
    permissible_values:
      warm:
        meaning: eg:Warm
        description: Warm white light.
```

## Names

| Element | Name it | Example | Plain LinkML |
|---|---|---|---|
| Class, enum | `PascalCase` | `Lamp`, `ColorType` | same |
| Slot | exactly the JSON key | `brightnessLevel` | `snake_case` |
| Enum value | exactly the JSON value | `warm` | same |

Slot names become the keys of the JSON Schema, so name them the way the JSON should look.

## IRIs decide what goes into the ontology

| Element | With `class_uri` / `slot_uri` / `enum_uri` | Without |
|---|---|---|
| Class | in JSON Schema **and** ontology | JSON Schema only |
| Slot | in JSON Schema **and** ontology | JSON Schema only |
| Enum | OWL class, each `meaning` a member | JSON Schema only |

Plain LinkML makes up an IRI for every element. This tool doesn't: leave the IRI out for helper classes that only shape the JSON.

## Maps

An `identifier` slot is the **key** of a map, not a member of the object:

```text
modes:                      →   "modes": {
  range: Mode                     "night": { "color": "warm" }
  multivalued: true             }
  inlined: true
Mode.name: identifier           name is the key "night"
```

Give each identifier `spec_exclude: true`, so it's left out of the specification tables.

## Descriptions

| Field | Goes to | Format |
|---|---|---|
| `description` | JSON Schema, OWL, SHACL, spec | plain text |
| `spec_description` (annotation) | HTML spec only | may use HTML and `[[RFC…]]` references |

Add `spec_description` only when the spec text needs markup, and keep `description` the same text without it.
Markup in `description` shows up as is in the JSON Schema and the ontology's `rdfs:comment`.

## Annotations

The tool reads extra `annotations` that LinkML doesn't know about:

| Annotation | Used by | Details |
|---|---|---|
| `jsonschema_*` | JSON Schema | [JSON Schema](generators/jsonschema.md) |
| `spec_*` | HTML specification | [HTML specification](generators/spec.md) |
| `jsonld_index`, `jsonld_container` | JSON-LD context, OWL | [JSON-LD context](generators/jsonldcontext.md#annotations), [OWL ontologies](generators/owl.md) |
| any key with a `:` (e.g. `rdfs:seeAlso`) | OWL | added to the ontology as is |
