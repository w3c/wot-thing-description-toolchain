# SHACL shapes

Generator key: `shacl`

Writes SHACL shapes that check RDF data, for example a JSON document after it has been
converted to RDF with the [JSON-LD context](jsonldcontext.md).

## Enable it

```yaml
generators:
  shacl:
```

## Settings

None.

## Output

```text
<output_dir>/shacl/shapes.shacl.ttl
```

One file with a shape for each class of the root schema and its imports:

| Schema | Shape |
|---|---|
| class `Lamp` | node shape `LampShape` (the class IRI plus `Shape`) with `sh:targetClass` the class IRI |
| slot with `slot_uri` | `sh:property` with that IRI as `sh:path` |
| `required: true` | `sh:minCount 1` |
| not `multivalued` | `sh:maxCount 1` |
| range a type (`integer`, `string`, …) | `sh:datatype` and `sh:nodeKind sh:Literal` |
| range a class | `sh:class` |
| range an enum with `meaning`s | `sh:in` with the meanings |

Shapes are **closed**: a node may only have the properties its shape lists (and `rdf:type`).
The shapes of `abstract` and `mixin` classes are the exception: they are open (`sh:closed false`).

Compared to plain LinkML (`gen-shacl`), the tool:

- leaves out `sh:datatype rdfs:Literal` and `rdf:PlainLiteral`, which no literal in JSON-LD data has;
- writes an `sh:or` for a slot that is either a `string` or a `langString` (`exactly_one_of` in `slot_usage`);
- doesn't make an optional slot mandatory because it has `minimum_cardinality: 1`.

See [LinkML gaps](../contributing/linkml-gaps.md#shacl) for details.

## Errors

| Condition | What happens |
|---|---|
| The schema can't be turned into SHACL | The run stops with `shacl generation failed: …` (exit code 5). |

## Example

The schema from [Writing a schema](../writing-a-schema.md) gives (prefixes left out):

```turtle
eg:LampShape a sh:NodeShape ;
    rdfs:comment "A lamp that can be dimmed." ;
    sh:closed true ;
    sh:ignoredProperties ( rdf:type ) ;
    sh:property [ sh:class eg:Mode ;
            sh:description "Light modes, keyed by name." ;
            sh:nodeKind sh:IRI ;
            sh:order 1 ;
            sh:path eg:hasMode ],
        [ sh:datatype xsd:integer ;
            sh:description "Brightness in percent." ;
            sh:maxCount 1 ;
            sh:nodeKind sh:Literal ;
            sh:order 0 ;
            sh:path eg:hasBrightnessLevel ] ;
    sh:targetClass eg:Lamp .

eg:ModeShape a sh:NodeShape ;
    rdfs:comment "A named light mode." ;
    sh:closed true ;
    sh:ignoredProperties ( rdf:type ) ;
    sh:property [ sh:datatype xsd:string ;
            sh:maxCount 1 ;
            sh:nodeKind sh:Literal ;
            sh:order 0 ;
            sh:path eg:name ],
        [ sh:description "Color of the light." ;
            sh:in ( eg:Warm ) ;
            sh:maxCount 1 ;
            sh:order 1 ;
            sh:path eg:hasColor ] ;
    sh:targetClass eg:Mode .
```
