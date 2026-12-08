# Enums

An enum is a fixed list of allowed values. Use it as the `range` of a slot.

| Key | What it does |
|---|---|
| `permissible_values` | The allowed values, written exactly as they appear in JSON. |
| `meaning` | The IRI of one value. |
| `enum_uri` | The IRI of the enum. Without it, the enum is not in the ontology. |

## Example

```yaml
enums:
  PowerState:             # no enum_uri: JSON Schema only
    permissible_values:
      "on":
        description: The lamp is on.
      "off":
        description: The lamp is off.
  ColorType:
    enum_uri: lamp:ColorType
    permissible_values:
      warm:
        meaning: lamp:Warm
        description: Warm white light.
```

Quote values such as `"on"` and `"off"`: YAML reads them as `true` and `false` otherwise.

## Output

A slot with `range: PowerState` in the JSON Schema (`jsonschema/jsonschema.json`). The values are written in place:

```json
"state": {
  "enum": [
    "on",
    "off"
  ],
  "type": "string"
}
```

`ColorType` in the ontology (`owl/lamp.ttl`). Each value with a `meaning` becomes a member of the enum's class:

```turtle
lamp:ColorType
    rdf:type owl:Class ;
    rdfs:label "ColorType"@en ;
…
lamp:Warm
    rdf:type lamp:ColorType ;
    rdfs:label "Warm"@en ;
    rdfs:comment "Warm white light."@en ;
…
```

How enum values appear in the ontology depends on the `permissible_values` setting of the
[OWL generator](../generators/owl.md#settings); this output uses `instance`.
