# Basics of LinkML

[LinkML](https://linkml.io) is a language for describing data in YAML.
A LinkML schema says which kinds of objects exist, which members they have, and which values those members take.
The WoT Toolchain reads such a schema and generates the JSON Schema, ontologies and specification from it.

This section explains only the parts of LinkML that this project's schemas use. Each page covers one concept:

| Page | What it covers |
|---|---|
| [Schemas](schemas.md) | The schema file: its IRI, prefixes and imports |
| [Classes](classes.md) | The kinds of objects |
| [Slots](slots.md) | The members of an object |
| [Cardinality](cardinality.md) | Required members and lists |
| [Types](types.md) | The values a member can hold |
| [Enums](enums.md) | A fixed list of allowed values |
| [Inheritance](inheritance.md) | Classes that build on other classes |
| [Slot usage](slot-usage.md) | Changing a member for one class |
| [Inlining](inlining.md) | Nested objects, as a map or a list |
| [Alternatives](alternatives.md) | A member that takes one of several forms |
| [Annotations](annotations.md) | Extra information for the generators |

Every example is part of one small Lamp vocabulary. The outputs come from running the tool on it
with the `jsonschema` generator (`top_class: Lamp`) and the `owl` generator turned on.

For the full language, see the [LinkML tutorial](https://linkml.io/linkml/intro/tutorial.html).
For the rules where this tool differs from plain LinkML, see [Writing a schema](../writing-a-schema.md).
