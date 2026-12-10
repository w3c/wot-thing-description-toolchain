# SVG diagrams

Generator key: `visualization`

Draws a class diagram of each vocabulary as an SVG, in the style of the class diagrams of the TD specification.

## Enable it

You need [Graphviz](https://graphviz.org/download/): the `dot` command must be on your `PATH`.
Without it the run stops with an error. See [Errors](#errors).

Turn on the generator, and give each vocabulary that should get a diagram a `diagram` file name:

```yaml
vocabularies:
  - schema: resources/schemas/lamp.yaml
    prefix: eg
    diagram: lamp.svg      # a file name; no diagram for a vocabulary without this

generators:
  visualization:
```

## Settings

| Setting | Required | Default | What it does |
|---|---|---|---|
| `range_labels` | no | none | Text shown as the type of an attribute instead of the LinkML range name. Write each entry as `range: label` or `range: {label: label}`. |

```yaml
visualization:
  range_labels:
    uri: anyURI
    datetime: dateTime
    Any: any type
```

## Output

```text
<output_dir>/static/visualization/<diagram>        the diagram, e.g. lamp.svg
<output_dir>/static/visualization/<diagram>.dot    its Graphviz source, e.g. lamp.svg.dot
```

What a diagram shows:

| Schema | Diagram |
|---|---|
| class defined in this schema | blue box with its own slots as `name : type` |
| slot with an `alias` | the alias as its name |
| `multivalued: true` | `(Array of) type` |
| `exactly_one_of` or `any_of` | the types of the alternatives, joined with `or` |
| `required: true` | *(mandatory)* after the type |
| slot whose range is a class | an arrow to that class, labelled with the slot and `[0..1]` or `[0..*]`; several slots between the same two classes with the same multiplicity share one arrow |
| `is_a` | an arrow with an empty head to the parent |
| class from another schema that this one uses | grey box, name only |
| enum as range | `string`, or `uri` when the enum's `enum_uri` is `linkml:uri` |

Slots inherited from a parent are drawn on the parent only.
`linkml:Any` classes are not drawn.

## Errors

| Condition | What happens |
|---|---|
| A `diagram` name with a folder | The run stops before any generator runs (exit code 3). |
| `dot` is not on the `PATH` | The run stops (exit code 5), even when no vocabulary has a `diagram`. `spec` doesn't run. |

## Example

The schema from [Writing a schema](../writing-a-schema.md) gives:

![Class diagram of the lamp schema](../assets/lamp-diagram.svg)

`name` is shown as *(mandatory)* because an `identifier` slot is always required.
