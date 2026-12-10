# JSON-LD context

Generator key: `jsonldcontext`

Writes a JSON-LD context that maps the JSON keys of your documents to the IRIs of your vocabulary,
so a JSON document can be read as RDF. The terms it expands to are the ones the [ontology](owl.md) describes.

## Enable it

```yaml
generators:
  jsonldcontext:
```

## Settings

| Setting | Required | What it does |
|---|---|---|
| `keyword_aliases` | no | Maps a JSON key to a JSON-LD keyword. The key's term becomes that keyword and gets no IRI of its own. |

```yaml
generators:
  jsonldcontext:
    keyword_aliases:
      id: "@id"       # gives "id": "@id" in the context
```

A vocabulary can also get a context of its own. See `context` under [vocabularies](../configuration.md#vocabularies).

## Output

```text
<output_dir>/jsonldcontext/context.jsonld       the terms of the root schema and all its imports
<output_dir>/jsonldcontext/<context>            one per vocabulary with a `context` file name
```

A vocabulary's own context holds only the terms and classes in the namespace of its schema's `default_prefix`.

## How terms are built

Each slot that a class uses and that has a `slot_uri` becomes a term named after the slot (its `alias`, if it has one).
Each class with a `class_uri` becomes a term too, so it can be used in `@type`.

| The slot | Its term gets |
|---|---|
| has a type as range | `@type` with the datatype, e.g. `xsd:integer`; text that may carry a language tag gets none |
| has a class as range | `@type: @id` |
| has an enum as range | `@type: @vocab` and a scoped `@context` that maps each value to its `meaning` |
| has `linkml:Any` as range | `@type: @json`, no container: the value is kept whole as one `rdf:JSON` literal |
| holds a JSON array (`multivalued`) | `@container: @list`, so the array keeps its order in RDF; also when a single value is allowed |
| holds a JSON map (`multivalued`, `inlined`, keyed by an `identifier`) | `@container: @index`; the keys are dropped in RDF unless `jsonld_index` keeps them |
| is an `identifier` without `slot_uri` | no term |
| means different things in different classes | a term in a scoped `@context` of the slot that holds each class |

The context also gets:

- `"@version": 1.1`, because maps keyed by a property and scoped terms need a JSON-LD 1.1 processor;
- the schema's `default_prefix` as `@vocab`;
- only the prefixes that a term uses, the `default_prefix`, and those listed under `emit_prefixes` of the root schema.
  `emit_prefixes` of an imported schema doesn't count.

## Annotations

| Annotation | Put it on | What it does |
|---|---|---|
| `jsonld_container` | a slot, or its `slot_usage` | Sets `@container` of the slot's term |
| `jsonld_index` | a slot, or its `slot_usage` | Makes the keys of a map values of a property of the nodes in the map |

A slot has at most one of the two. Both annotations are also read by the [OWL](owl.md) generator.

### `jsonld_container`

The value is one of `@graph`, `@id`, `@index`, `@language`, `@list`, `@set`, `@type`.
Use `@language` for a map of texts keyed by language tag:

```yaml
names:
  slot_uri: eg:hasNameInLanguage
  range: string
  annotations:
    jsonld_container: "@language"
```

```json
"names": {
  "@id": "hasNameInLanguage",
  "@container": "@language"
}
```

With `@language` the term gets no `@type`, and a class that is only the range of such slots gets no term.

### `jsonld_index`

The value is the `slot_uri` of the `identifier` slot that holds the map keys, written as a CURIE.
The keys then become values of that property, so they are kept in RDF:

```yaml
Lamp:
  attributes:
    modes:
      slot_uri: eg:hasMode
      range: Mode
      multivalued: true
      inlined: true
      annotations:
        jsonld_index: eg:hasName
Mode:
  attributes:
    name:
      identifier: true
      slot_uri: eg:hasName
```

```json
"modes": {
  "@type": "@id",
  "@container": "@index",
  "@id": "hasMode",
  "@index": "name"
}
```

## Errors

| Condition | What happens |
|---|---|
| A slot has both `jsonld_index` and `jsonld_container` | The run stops (exit code 4). |
| A `jsonld_container` value that isn't in the list above | The run stops (exit code 4). |
| A `jsonld_index` that no `identifier` slot has as `slot_uri`, or that slots with different names have | The run stops (exit code 4). |
| A slot or class named like a prefix of the context | The run stops (exit code 4): one key can't be both. |
| A JSON key with two meanings that no scoped context can separate, e.g. in two classes one slot can hold | The run stops (exit code 4). |
| The schema can't be turned into a context for another reason | The run stops with `jsonldcontext generation failed: …` (exit code 5). |

## Example

The schema from [Writing a schema](../writing-a-schema.md) gives:

```json
{
   "@context": {
      "xsd": "http://www.w3.org/2001/XMLSchema#",
      "eg": "https://example.org/lamp#",
      "@vocab": "https://example.org/lamp#",
      "@version": 1.1,
      "brightnessLevel": {
         "@type": "xsd:integer",
         "@id": "hasBrightnessLevel"
      },
      "modes": {
         "@type": "@id",
         "@container": "@index",
         "@id": "hasMode"
      },
      "color": {
         "@id": "hasColor",
         "@type": "@vocab",
         "@context": {
            "warm": "eg:Warm"
         }
      },
      "Lamp": {
         "@id": "Lamp"
      },
      "Mode": {
         "@id": "Mode"
      }
   }
}
```

`name` has no `slot_uri`, so it has no term, and the keys of `modes` are dropped in RDF.
Add `jsonld_index` to keep them, as shown [above](#jsonld_index).
