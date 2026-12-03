# SVG diagrams

Generator key: `visualization`

Draws a class diagram of each vocabulary as an SVG, in the style of the class diagrams of the TD specification.

## Enable it

You need [Graphviz](https://graphviz.org/download/): the `dot` command must be on your `PATH`.
Without it the run stops with an error.

Turn on the generator, and give each vocabulary that should get a diagram a `diagram` file name:

```yaml
vocabularies:
  - schema: resources/schemas/lamp.yaml
    prefix: lamp
    diagram: lamp.svg      # no diagram for a vocabulary without this

generators:
  visualization:
```

## Settings

| Setting | What it does |
|---|---|
| `range_labels` | Text shown as the type of an attribute instead of the LinkML range name. |

```yaml
visualization:
  range_labels:
    uri: anyURI
    datetime: dateTime
    Any: any type
```

## Output

```text
<output_dir>/static/visualization/<diagram>        the diagram
<output_dir>/static/visualization/<diagram>.dot    its Graphviz source
```

What a diagram shows:

| Schema | Diagram |
|---|---|
| class defined in this schema | blue box with its own slots as `name : type` |
| `required: true` | *(mandatory)* after the type |
| slot whose range is a class | an arrow to that class, labelled with the slot and `[0..1]` or `[0..*]` |
| `is_a` | an arrow with an empty head to the parent |
| class from another schema that this one uses | grey box, name only |
| enum as range | `string`, or `uri` when the enum's `enum_uri` is `linkml:uri` |

Slots inherited from a parent are drawn on the parent only.
`linkml:Any` classes are not drawn.

## Example

The schema from [Writing a schema](../writing-a-schema.md) gives:

![Class diagram of the lamp schema](../assets/lamp-diagram.svg)

`name` is shown as *(mandatory)* because an `identifier` slot is always required.
