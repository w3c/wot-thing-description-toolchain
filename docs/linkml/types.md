# Types

A type is a kind of plain value, such as a string or a number. It is the `range` of a slot that holds no object.

`imports: linkml:types` gives the built-in types, among them
`string`, `integer`, `decimal`, `boolean`, `uri`, `datetime` and `time`.
You can define your own types on top of them:

| Key | What it does |
|---|---|
| `typeof` | The type it builds on. |
| `uri` | The XML Schema datatype it stands for in the ontology. |
| `minimum_value`, `maximum_value`, `pattern` | Limits on the value. |

## Example

```yaml
types:
  percent:
    typeof: integer
    uri: xsd:integer
    minimum_value: 0
    maximum_value: 100

classes:
  Mode:
    attributes:
      brightness:
        slot_uri: lamp:hasBrightness
        range: percent
```

## Output

The JSON Schema (`jsonschema/jsonschema.json`) has no named types; each use gets the limits written in place:

```json
"brightness": {
  "maximum": 100,
  "minimum": 0,
  "type": "integer"
}
```

The ontology (`owl/lamp.ttl`) uses the `uri` as the range, without the limits:

```turtle
lamp:hasBrightness
    rdf:type owl:DatatypeProperty ;
    rdfs:domain lamp:Mode ;
    rdfs:range xsd:integer ;
…
```
