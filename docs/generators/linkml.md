# Merged LinkML schema

Generator key: `linkml`

Writes your root schema and everything it imports as one LinkML file.

## Enable it

```yaml
generators:
  linkml:
```

## Settings

None.

## Output

```text
<output_dir>/linkml/linkml.yaml
```

Use it when you need the whole schema as one file:

- to publish it, so others don't need your folder of imports;
- to feed it to other LinkML tools, such as `gen-python` or `gen-pydantic`;
- to see exactly what the generators read, with every class, slot and imported type in one place.

Imports, including `linkml:types`, are copied in, so the file has no `imports`.

## Errors

| Condition | What happens |
|---|---|
| The schema can't be serialized | The run stops with `linkml generation failed: …` (exit code 5). |

## Example

The schema from [Writing a schema](../writing-a-schema.md) gives a file of about 300 lines; most of it is the
built-in types from `linkml:types`. It starts with:

```yaml
name: example
id: https://example.org/lamp
prefixes:
  linkml:
    prefix_prefix: linkml
    prefix_reference: https://w3id.org/linkml/
  eg:
    prefix_prefix: eg
    prefix_reference: https://example.org/lamp#
  ...
default_prefix: eg
default_range: string
types:
  string:
    name: string
    description: A character string
    ...
```
