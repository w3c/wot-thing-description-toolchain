# Cardinality

Cardinality says how many values a slot has: whether it may be left out, and whether it holds a list.

| Key | What it does |
|---|---|
| `required: true` | The member must be present. Default: optional. |
| `multivalued: true` | The member holds a list of values. Default: one value. |
| `minimum_cardinality` | The smallest number of values in the list. |

## Example

```yaml
Lamp:
  attributes:
    title:
      description: Name of the lamp.
      required: true
    tags:
      description: Free-form labels.
      multivalued: true
      minimum_cardinality: 1
```

## Output

The JSON Schema (`jsonschema/jsonschema.json`):

```json
"properties": {
  "tags": {
    "description": "Free-form labels.",
    "items": {
      "type": "string"
    },
    "minItems": 1,
    "type": "array"
  },
  "title": {
    "description": "Name of the lamp.",
    "type": "string"
  }
},
"required": [
  "title"
]
```

A list of objects can also be written as a map. See [Inlining](inlining.md).
