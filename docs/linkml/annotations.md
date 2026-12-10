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

## When to add one

A tool keyword is a workaround, not a feature: each one exists because plain LinkML can't express a WoT requirement,
and it should go once LinkML can. So before you add one:

1. Check whether plain LinkML can say it, e.g. with `exactly_one_of`, `rules`, `minimum_value` or `multivalued`.
2. Check [LinkML gaps](../contributing/linkml-gaps.md): a workaround may already exist.
3. Follow [Where a fix goes](../contributing/architecture.md#where-a-fix-goes) to decide between the schema, a
   generator and a post-step.

A keyword belongs to the generator its prefix names: `spec_*` changes only the HTML specification,
`jsonschema_*` only the JSON Schema, `jsonld_*` the JSON-LD context and the ontology.
