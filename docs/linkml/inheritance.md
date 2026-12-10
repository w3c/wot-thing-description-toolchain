# Inheritance

A class can build on other classes and get their slots.

| Key | What it does |
|---|---|
| `is_a` | The one parent class. The child is a kind of the parent. |
| `abstract: true` | The class is only a parent; no object is an instance of it directly. |
| `mixins` | Extra classes whose slots are added, without being a parent. |
| `mixin: true` | Marks a class that is only used as a mixin. |

## Example

```yaml
classes:
  Device:
    class_uri: lamp:Device
    abstract: true
    slots:
      - status
  Dimmable:
    mixin: true
    attributes:
      brightnessLevel:
        range: percent
  Lamp:
    class_uri: lamp:Lamp
    is_a: Device
    mixins:
      - Dimmable
```

## Output

In the ontology (`owl/lamp.ttl`), `is_a` becomes `rdfs:subClassOf`. `Dimmable` has no `class_uri`, so it isn't in the ontology:

```turtle
lamp:Lamp
    rdf:type owl:Class ;
    rdfs:subClassOf lamp:Device ;
…
```

In the JSON Schema (`jsonschema/jsonschema.json`), `Lamp` has the members of `Device` and `Dimmable` next to its own:

```json
"properties": {
  "brightnessLevel": { … },
  "status": { … },
  …
}
```
