# OWL ontologies

Generator key: `owl`

Writes one OWL ontology in Turtle for each vocabulary, with its classes, properties and enum values.

## Enable it

Turn on the generator, and give each vocabulary that should get an ontology an `ontology` file name:

```yaml
vocabularies:
  - schema: resources/schemas/lamp.yaml
    prefix: lamp
    ontology: lamp.ttl     # no ontology for a vocabulary without this

generators:
  owl:
```

## Settings

| Setting | Values | Default | What it does |
|---|---|---|---|
| `metadata_profile` | `linkml`, `rdfs` | `linkml` | Writes descriptions as `skos:definition` (`linkml`) or `rdfs:comment` (`rdfs`). Most OWL tools show `rdfs:comment`. |
| `only_root_schema` | `true`, `false` | `false` | `true`: each ontology has only the terms of its own namespace. `false`: it also has the terms it imports, and the LinkML built-in types. |
| `permissible_values` | `class`, `individual`, `instance` | `class` | What an enum value becomes: a subclass of the enum's class, an `owl:NamedIndividual`, or a plain instance of the enum's class. |

The Thing Description uses `rdfs`, `true` and `instance`, which gives the shape of the published TD ontologies.

## Output

```text
<output_dir>/owl/<ontology>    one file per vocabulary with an `ontology`
```

### What goes in

Only elements with an IRI. A class without `class_uri`, a slot without `slot_uri` or an enum without `enum_uri`
only shapes the JSON and is left out. See [Writing a schema](../writing-a-schema.md#iris-decide-what-goes-into-the-ontology).

| Schema | Ontology |
|---|---|
| class with `class_uri` | `owl:Class`, with `rdfs:subClassOf` for its `is_a` parent |
| slot with a type as range | `owl:DatatypeProperty` with `rdfs:domain` and `rdfs:range` |
| slot with a class or enum as range | `owl:ObjectProperty` with `rdfs:domain` and `rdfs:range` |
| enum with `enum_uri` | `owl:Class`; each value with a `meaning` per `permissible_values` |

A slot used by several classes gets all of them as domain, joined with `owl:unionOf`.
Two different ranges for one property stop the run with an error.
Constraints such as cardinalities are not in the ontology; they are in the [SHACL shapes](shacl.md).

### Ontology header

The `owl:Ontology` is described from the schema's own metadata:

| Schema | Ontology |
|---|---|
| `id` | the ontology IRI |
| `title` | `dcterms:title` "‹title› Ontology" and `rdfs:label` |
| `description` | `rdfs:comment` |
| `default_prefix` and its namespace | `vann:preferredNamespacePrefix`, `vann:preferredNamespaceUri` |
| `version` | `owl:versionInfo` |
| `license` | `dcterms:license` |
| `created_by` | `dcterms:creator` |
| annotation `dcterms:publisher` | `dcterms:publisher`, a `schema:Organization` |
| any other annotation with a CURIE key and an IRI value, e.g. `owl:priorVersion` | added as is |

```yaml
annotations:
  dcterms:publisher:
    value:
      "@type": schema:Organization
      schema:name: W3C Web of Things Working Group
      schema:url: https://www.w3.org/WoT/WG/
  owl:priorVersion: https://www.w3.org/2022/wot/td/v1.1
```

## Annotations

| Annotation | Put it on | What it does |
|---|---|---|
| `jsonld_index: <property>` | a multivalued, inlined slot | The map key is this property of each value (e.g. `td:name` for `properties`). The property gets the value's class as its domain. |
| `jsonld_container: "@language"` | a slot | The slot is a language map, so its property has the range `rdf:langString`. |
| any key with a `:`, e.g. `rdfs:seeAlso` | a class, slot or enum | Added to the ontology as is. `rdfs:seeAlso`, `rdfs:subClassOf`, `rdfs:isDefinedBy` and `rdfs:subPropertyOf` values are written as IRIs. |

## Example

The schema from [Writing a schema](../writing-a-schema.md), with the TD settings:

```yaml
owl:
  metadata_profile: rdfs
  only_root_schema: true
  permissible_values: instance
```

gives (prefixes left out, shortened):

```turtle
<https://example.org/lamp>
    rdf:type owl:Ontology ;
    vann:preferredNamespacePrefix "lamp" ;
    vann:preferredNamespaceUri "https://example.org/lamp#" .

lamp:Lamp
    rdf:type owl:Class ;
    rdfs:label "Lamp"@en ;
    rdfs:comment "A lamp that can be dimmed."@en ;
    rdfs:isDefinedBy <https://example.org/lamp> .

lamp:ColorType
    rdf:type owl:Class ;
    rdfs:label "ColorType"@en ;
    rdfs:isDefinedBy <https://example.org/lamp> .

lamp:Warm
    rdf:type lamp:ColorType ;
    rdfs:label "Warm"@en ;
    rdfs:comment "Warm white light."@en ;
    rdfs:isDefinedBy <https://example.org/lamp> .

lamp:hasBrightnessLevel
    rdf:type owl:DatatypeProperty ;
    rdfs:label "hasBrightnessLevel"@en ;
    rdfs:comment "Brightness in percent."@en ;
    rdfs:domain lamp:Lamp ;
    rdfs:range xsd:integer ;
    rdfs:isDefinedBy <https://example.org/lamp> .
```

With the defaults instead, `lamp:Warm` is an `owl:Class` with `rdfs:subClassOf lamp:ColorType`,
descriptions are `skos:definition`, and the file also declares the `xsd` datatypes that LinkML's types use.
