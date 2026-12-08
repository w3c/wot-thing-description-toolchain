# Inlining

A slot whose `range` is a class can hold the nested object itself (inlined), or only a reference to it.
For a list of nested objects, the keys below decide whether it is a JSON map or a JSON array.

| Key | What it does |
|---|---|
| `inlined: true` | Nests the objects. With `multivalued` and an `identifier` in the class: a map. |
| `inlined_as_list: true` | Nests the objects as an array. |
| `identifier: true` | On a slot of the nested class: its value is the map key. |

## Example

```yaml
Lamp:
  attributes:
    modes:
      range: Mode
      multivalued: true
      inlined: true
    schedule:
      range: ScheduleEntry
      multivalued: true
      inlined_as_list: true
Mode:
  attributes:
    name:
      identifier: true
```

A matching JSON document:

```json
{
  "modes": { "night": { "brightness": 10 } },
  "schedule": [ { "at": "07:00:00", "state": "on" } ]
}
```

## Output

The JSON Schema (`jsonschema/jsonschema.json`). The identifier `name` is the key of the map, not a member of `Mode`:

```json
"modes": {
  "additionalProperties": {
    "$ref": "#/$defs/Mode"
  },
  "type": "object"
},
"schedule": {
  "items": {
    "$ref": "#/$defs/ScheduleEntry"
  },
  "type": "array"
}
```

Plain LinkML keeps the identifier as a member too. See [Writing a schema](../writing-a-schema.md#maps).
