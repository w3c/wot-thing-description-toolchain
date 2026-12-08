# Classes

A class is a kind of object, such as a Lamp or a light Mode. In JSON, an instance of a class is a JSON object.

| Key | What it does |
|---|---|
| `description` | What the class is. Shown in every artifact. |
| `class_uri` | The IRI of the class. Without it, the class is not in the ontology. |
| `attributes` | The members of the class. See [Slots](slots.md). |
| `tree_root` | Marks the class a whole document is an instance of. This tool takes it from `top_class` in the [config](../generators/jsonschema.md) instead. |

## Example

```yaml
classes:
  Mode:
    class_uri: lamp:Mode
    description: A named light mode.
    attributes:
      brightness:
        slot_uri: lamp:hasBrightness
        description: Brightness of the mode.
        range: percent
```

## Output

The class in the ontology (`owl/lamp.ttl`):

```turtle
lamp:Mode
    rdf:type owl:Class ;
    rdfs:label "Mode"@en ;
    rdfs:comment "A named light mode."@en ;
    rdfs:isDefinedBy <https://example.org/lamp> ;
    skos:inScheme <https://example.org/lamp> ;
.
```

The class in the JSON Schema (`jsonschema/jsonschema.json`), under `$defs`:

```json
"Mode": {
  "additionalProperties": true,
  "properties": {
    "brightness": {
      "description": "Brightness of the mode.",
      "maximum": 100,
      "minimum": 0,
      "type": "integer"
    }
  },
  "type": "object"
}
```
