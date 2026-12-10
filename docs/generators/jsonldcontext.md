# JSON-LD context

Generator key: `jsonldcontext`

Writes a JSON-LD context that maps the JSON keys of your documents to the IRIs of your vocabulary,
so a JSON document can be read as RDF.

## Enable it

```yaml
generators:
  jsonldcontext:
```

## Settings

None.

## Output

```text
<output_dir>/jsonldcontext/context.jsonld
```

One context for the root schema and all its imports:

- every slot with a `slot_uri` becomes a term named after the slot, pointing to that IRI;
- every class becomes a term, so it can be used in `@type`;
- the schema's `prefixes` become prefix terms, and `default_prefix` becomes `@vocab`.

!!! warning "Use it with care"
    The context is LinkML's own output, unchanged. It doesn't yet produce JSON-LD containers,
    such as maps keyed by name or by language.
    See [LinkML gaps](../contributing/linkml-gaps.md#json-ld-context) for what is missing.

## Errors

| Condition | What happens |
|---|---|
| The schema can't be turned into a context | The run stops with `jsonldcontext generation failed: …` (exit code 5). |

## Example

The schema from [Writing a schema](../writing-a-schema.md) gives:

```json
{
   "@context": {
      "xsd": "http://www.w3.org/2001/XMLSchema#",
      "eg": "https://example.org/lamp#",
      "linkml": "https://w3id.org/linkml/",
      "schema": "http://schema.org/",
      "shex": "http://www.w3.org/ns/shex#",
      "skos": "http://www.w3.org/2004/02/skos/core#",
      "@vocab": "https://example.org/lamp#",
      "brightnessLevel": {
         "@type": "xsd:integer",
         "@id": "hasBrightnessLevel"
      },
      "modes": {
         "@type": "@id",
         "@id": "hasMode"
      },
      "color": {
         "@context": {
            "text": "skos:notation",
            "description": "skos:prefLabel",
            "meaning": "@id"
         },
         "@id": "hasColor"
      },
      "name": "@id",
      "Lamp": { "@id": "Lamp" },
      "Mode": { "@id": "Mode" }
   }
}
```

Note that `modes` is a map keyed by name in the JSON, but the context doesn't say so.
This is one of the gaps listed above.
