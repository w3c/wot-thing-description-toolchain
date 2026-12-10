# JSON Schema

Generator key: `jsonschema`

Writes one JSON Schema that checks whether a JSON document is a valid instance of your top class,
for example a Thing Description.

## Enable it

```yaml
generators:
  jsonschema:
    top_class: Lamp
```

## Settings

| Setting | Required | Default | What it does |
|---|---|---|---|
| `top_class` | yes | | The class the whole document is an instance of. Its members become the top-level `properties`. |
| `schema` | no | `root_schema` | A different LinkML schema to generate from. See [Validation profile](#validation-profile). |

## Output

```text
<output_dir>/jsonschema/jsonschema.json
```

The schema is built from the root schema with all its imports merged. Compared to plain LinkML (`gen-json-schema`):

| | This tool | Plain LinkML |
|---|---|---|
| Undeclared members | allowed (`additionalProperties` is not set to `false`) | rejected |
| `null` for optional members | rejected | allowed |
| `identifier` slots | never members: map keys where the class is inlined as a map | members |
| Enums | values written in place at each use | separate `$defs` |
| Unused helper definitions | removed | kept |
| `description` and `title` of each `$defs` entry | removed | kept |
| `metamodel_version` | removed | kept |
| `title` | the schema's `title`, else its `name` | the schema's `name` |

The tool also works around a few LinkML gaps, such as `list_elements_unique` and exclusive minimums.
See [LinkML gaps](../contributing/linkml-gaps.md#json-schema) for the full list.

## Annotations

Some JSON shapes can't be written in plain LinkML. These `annotations` ask the generator for them:

| Annotation | Put it on | Gives |
|---|---|---|
| `jsonschema_oneof_dispatch` | a class | a `oneOf` of its direct subclasses, picked by a discriminator slot |
| `jsonschema_flatten_subclasses: true` | a class | one flat object that may hold the members of all its subclasses |
| `jsonschema_enum_subset_partition` | a class | one variant per subset of an enum slot |
| `jsonschema_form_subset` | a slot (`slot_usage`) | the items of the slot limited to one of those variants |
| `jsonschema_prefix_members` | a slot | fixed first items of an array, e.g. a required first `@context` entry |

### Flatten subclasses

With `jsonschema_flatten_subclasses: true`, the class gets the members of all its direct subclasses as optional
members, and the subclasses get no `$defs` entry of their own. A class that has the flattened class as a mixin
gets the same members.

### Dispatch on a discriminator

`SecurityScheme` in the TD has one subclass per `scheme` value:

```yaml
SecurityScheme:
  annotations:
    jsonschema_oneof_dispatch:
      value:
        discriminator: scheme   # the slot whose value picks the subclass
        include_unknown: true   # also accept values with a prefix, like "ace:ACESecurityScheme"
```

The class's JSON Schema becomes a `oneOf` with one `$ref` per direct subclass, in name order. With
`include_unknown: true`, one more branch accepts the class's own members with a discriminator value that contains
a `:`.

### Variants by enum subset

A TD `Form` allows different `op` values depending on where it sits. Put each enum value in a `subset`,
partition the class by that enum, then pick a subset where the class is used:

```yaml
Form:
  annotations:
    jsonschema_enum_subset_partition:
      value:
        slot: op
        enum: OperationType

PropertyAffordance:
  slot_usage:
    forms:
      annotations:
        jsonschema_form_subset:
          value: property_ops    # only the values of OperationType in subset property_ops
```

### Fixed first items

```yaml
"@context":
  annotations:
    jsonschema_prefix_members: ["https://www.w3.org/ns/wot-next/td"]
```

## Validation profile

Some rules matter only for JSON validation and don't belong in the vocabulary.
Keep them in a second schema that imports the main one, and generate the JSON Schema from it:

```yaml
generators:
  jsonschema:
    top_class: JsonThing
    schema: resources/schemas/profiles/td_jsonschema.yaml
```

The TD profile adds a `JsonThing` class (`is_a: Thing`) that narrows the `@context` array.
The other generators still read `root_schema`.

## Errors

| Condition | What happens |
|---|---|
| `jsonschema:` with no settings, or no `top_class` | The run stops before any generator runs (exit code 3). |
| The `schema` file doesn't exist | The run stops before any generator runs (exit code 3). |
| The schema can't be turned into a JSON Schema | The run stops with `jsonschema generation failed: …` (exit code 5). |

## Example

The schema from [Writing a schema](../writing-a-schema.md) with `top_class: Lamp` gives:

```json
{
  "$defs": {
    "Mode": {
      "additionalProperties": true,
      "properties": {
        "color": {
          "description": "Color of the light.",
          "enum": ["warm"],
          "type": "string"
        }
      },
      "type": "object"
    }
  },
  "$id": "https://example.org/lamp",
  "$schema": "https://json-schema.org/draft/2019-09/schema",
  "additionalProperties": true,
  "description": "A lamp that can be dimmed.",
  "properties": {
    "brightnessLevel": {
      "description": "Brightness in percent.",
      "type": "integer"
    },
    "modes": {
      "additionalProperties": { "$ref": "#/$defs/Mode" },
      "description": "Light modes, keyed by name.",
      "type": "object"
    }
  },
  "title": "example",
  "type": "object"
}
```

`Lamp` is the top level, so it has no entry in `$defs`. `name` is the map key of `modes`, so `Mode` has no `name` member.
The schema has no `title`, so the JSON Schema's `title` is the schema's `name`, `example`.
