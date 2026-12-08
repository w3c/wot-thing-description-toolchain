# Annotations

`annotations` attach extra key–value pairs to a schema, class, slot or enum. LinkML itself ignores them;
generators can read them. This tool reads two kinds:

| Key | Read by | Example |
|---|---|---|
| A CURIE, with a `:` | The OWL generator, which adds it to the ontology as is | `rdfs:seeAlso` |
| A tool keyword, without a `:` | The generator its prefix names | `jsonschema_oneof_dispatch`, `spec_description` |

The tool keywords are listed in [Writing a schema](../writing-a-schema.md#annotations).

## Example

```yaml
prefixes:
  rdfs: http://www.w3.org/2000/01/rdf-schema#

classes:
  Lamp:
    class_uri: lamp:Lamp
    annotations:
      rdfs:seeAlso: https://en.wikipedia.org/wiki/Lamp
```

## Output

The class in the ontology (`owl/lamp.ttl`):

```turtle
lamp:Lamp
    rdf:type owl:Class ;
    rdfs:label "Lamp"@en ;
…
    rdfs:seeAlso <https://en.wikipedia.org/wiki/Lamp> ;
.
```
