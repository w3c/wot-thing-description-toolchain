# Slots

A slot is a member of a class: a key of the JSON object, and a property in the ontology.
You can write a slot in two places:

| Where | When to use it |
|---|---|
| `slots:` at the top of the schema, then listed under a class's `slots` | The slot is shared by several classes. |
| `attributes:` inside a class | The slot belongs to that class only. |

| Key | What it does |
|---|---|
| `range` | The values the slot holds: a [type](types.md), an [enum](enums.md) or a [class](classes.md). |
| `slot_uri` | The IRI of the property. Without it, the slot is not in the ontology. |
| `description` | What the slot means. |

The slot's name is the JSON key, so name it the way the JSON should look (`brightnessLevel`, not `brightness_level`).

## Example

```yaml
slots:
  status:
    slot_uri: lamp:hasStatus
    description: Current status of the device.
    range: string

classes:
  Device:
    class_uri: lamp:Device
    slots:
      - status
```

## Output

A member of `Device` in the JSON Schema (`jsonschema/jsonschema.json`):

```json
"Device": {
  "properties": {
    "status": {
      "description": "Current status of the device.",
      "type": "string"
    }
  },
  "type": "object"
}
```

A property in the ontology (`owl/lamp.ttl`). The classes that use the slot become its `rdfs:domain`:

```turtle
lamp:hasStatus
    rdf:type owl:DatatypeProperty ;
    rdfs:label "hasStatus"@en ;
    rdfs:comment "Current status of the device."@en ;
    rdfs:domain lamp:Device ;
    rdfs:range xsd:string ;
…
```
