# OWL ontologies

Generator key: `owl`

Writes one OWL ontology in Turtle for each vocabulary, with its classes, properties and enum values.

## Enable it

Turn on the generator, and give each vocabulary that should get an ontology an `ontology` file name:

```yaml
vocabularies:
  - schema: resources/schemas/lamp.yaml
    prefix: eg             # the schema's default_prefix
    ontology: lamp.ttl     # no ontology for a vocabulary without this

generators:
  owl:
```

The `ontology` name is a file name without folders, and it must end in `.ttl`.
The vocabulary's `prefix` must be the `default_prefix` of its schema: the ontology's namespace is read from it.

## Settings

| Setting | Required | Default | What it does |
|---|---|---|---|
| `metadata_profile` | no | `linkml` | `linkml` or `rdfs`. Writes descriptions as `skos:definition` (`linkml`) or `rdfs:comment` (`rdfs`). Most OWL tools show `rdfs:comment`. |
| `only_root_schema` | no | `false` | `true`: each ontology has only the terms of its own namespace. `false`: it also has the terms it imports, and the LinkML built-in types. |
| `permissible_values` | no | `class` | `class`, `individual` or `instance`. What an enum value becomes: a subclass of the enum's class, an `owl:NamedIndividual`, or a plain instance of the enum's class. |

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
| slot whose range is an enum without `enum_uri` | `owl:DatatypeProperty` with range `xsd:string`; but when every value of the enum has a `meaning`, an `owl:ObjectProperty` whose range is an `owl:oneOf` of those meanings |
| slot whose range is a class without `class_uri` | property with no `rdfs:range` |
| slot with range `uri` | `owl:DatatypeProperty` |
| slot with range `Any` | `owl:DatatypeProperty` with no `rdfs:range` |
| `slot_usage` that gives a slot another `slot_uri` | a property of its own |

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
| any other annotation with a CURIE key and a string value, e.g. `owl:priorVersion` | added as is; the value must be an IRI |

```yaml
annotations:
  dcterms:publisher:
    value:
      "@type": schema:Organization
      schema:name: W3C Web of Things Working Group
      schema:url: https://www.w3.org/WoT/WG/
  owl:priorVersion: https://www.w3.org/2022/wot/td/v1.1
```

`dcterms:publisher` needs all three of `"@type": schema:Organization`, `schema:name` and `schema:url`.

## Annotations

| Annotation | Put it on | What it does |
|---|---|---|
| `jsonld_index: <property>` | a multivalued, inlined slot | The map key is this property of each value (e.g. `td:name` for `properties`). The property gets the value's class as its domain. |
| `jsonld_container: "@language"` | a slot | The slot is a language map, so its property has the range `rdf:langString`. |
| any key with a `:`, e.g. `rdfs:seeAlso` | a class, slot or enum | Added to the ontology as is. `rdfs:seeAlso`, `rdfs:subClassOf`, `rdfs:isDefinedBy` and `rdfs:subPropertyOf` values are written as IRIs. |

## Errors

| Condition | What happens |
|---|---|
| An `ontology` name with a folder or without `.ttl` | The run stops before any generator runs (exit code 3). |
| A slot IRI with two different ranges in two classes | The run stops (exit code 4). The message names the property and both classes. |
| A schema-level CURIE annotation whose value isn't an IRI | The run stops (exit code 4). |
| A `dcterms:publisher` without `@type: schema:Organization`, `schema:name` or `schema:url` | The run stops (exit code 4). |
| A vocabulary `prefix` that isn't the `default_prefix` of any schema | The run stops with `owl generation failed: '<prefix>'` (exit code 5). |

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
    vann:preferredNamespacePrefix "eg" ;
    vann:preferredNamespaceUri "https://example.org/lamp#" ;
.

eg:ColorType
    rdf:type owl:Class ;
    rdfs:label "ColorType"@en ;
    rdfs:isDefinedBy <https://example.org/lamp> ;
    skos:inScheme <https://example.org/lamp> ;
.

eg:Lamp
    rdf:type owl:Class ;
    rdfs:label "Lamp"@en ;
    rdfs:comment "A lamp that can be dimmed."@en ;
    rdfs:isDefinedBy <https://example.org/lamp> ;
    skos:inScheme <https://example.org/lamp> ;
.

eg:Warm
    rdf:type eg:ColorType ;
    rdfs:label "Warm"@en ;
    rdfs:comment "Warm white light."@en ;
    rdfs:isDefinedBy <https://example.org/lamp> ;
.

eg:hasBrightnessLevel
    rdf:type owl:DatatypeProperty ;
    rdfs:label "hasBrightnessLevel"@en ;
    rdfs:comment "Brightness in percent."@en ;
    rdfs:domain eg:Lamp ;
    rdfs:range xsd:integer ;
    rdfs:isDefinedBy <https://example.org/lamp> ;
    skos:inScheme <https://example.org/lamp> ;
.
```

With the defaults instead, `eg:Warm` is an `owl:Class` with `rdfs:subClassOf eg:ColorType`,
descriptions are `skos:definition`, and the file also declares the `xsd` datatypes that LinkML's types use.
