# HTML specification

Generator key: `spec`

Fills an HTML template with a vocabulary table for each class, and writes a [ReSpec](https://respec.org/docs/)
document, like the [WoT Thing Description](https://www.w3.org/TR/wot-thing-description11/) specification.

You write the template and the prose around the tables. The tool writes the tables from your schema,
so the specification can't drift from the JSON Schema, SHACL shapes and ontologies.

## Enable it

```yaml
generators:
  spec:
    template: resources/index.template.html
    output: resources/gens/index.html
    sections:
      - id: sec-lamp-vocabulary
        schema: resources/schemas/lamp.yaml
```

The spec is built after the other generators, so it can show their diagrams.

## Settings

| Setting | Required | What it does |
|---|---|---|
| `template` | yes | The HTML template. See [Template](#template). |
| `output` | yes | Where the finished HTML is written. |
| `sections` | yes | One entry per `%s` in the template: the `id` of the template section and the `schema` whose classes fill it. Each `schema` must also be the `schema` of a vocabulary. |
| `prose` | no | Folder of HTML files shown with a class's table. See [Prose](#prose). |
| `snippets` | no | Folder of JSON examples. See [Snippets](spec-snippets.md). |
| `figures` | no | Folder of hand-made figures, copied to `<output_dir>/static/visualization/` next to the [diagrams](visualization.md). They are copied even if `visualization` isn't listed. |
| `glossary` | no | YAML file of terms that descriptions can link to. See [Glossary](#glossary). |
| `range_labels` | no | Text shown in the Type column instead of the LinkML range name, e.g. `uri: anyURI`. Also written `uri: {label: anyURI}`. |
| `default_values_anchor` | no | Section `id` that "with default" in the Assignment column links to. |
| `assertions_csv` | no | Writes a CSV of every assertion in the spec, for test reports. |
| `extra_asserts` | no | HTML file of assertions that are tested but not in the spec. They are added to the CSV. |

## Template

A normal ReSpec document. Put a `%s` where the tables of each section go:

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Lamp Vocabulary</title>
  <script src="https://www.w3.org/Tools/respec/respec-w3c" class="remove" defer></script>
  <script class="remove">
    var respecConfig = { specStatus: "unofficial", editors: [{ name: "Your Name" }] };
  </script>
</head>
<body>
  <section id="abstract"><p>The lamp vocabulary.</p></section>
  <section id="sotd"></section>

  <section id="sec-lamp-vocabulary">
    <h2>Lamp Vocabulary</h2>
    %s
  </section>
</body>
</html>
```

The `%s` markers are filled **in the order of `sections`**: the first `%s` gets the first section, and so on.
Each section shows the classes defined in its schema, in schema order.

To show an example, write `%snippet('name')%`. See [Snippets](spec-snippets.md).

## Prose

The text around a table lives in the `prose` folder, one file per class:

| File | Shown |
|---|---|
| `<Class>.intro.html` | before the table, instead of the class description |
| `<Class>.html` | after the table |

A prose file may include a table of an enum's values:

```html
<table class="def">
  <thead><tr><th>Value</th><th>Description</th></tr></thead>
  <tbody>
%enum_rows('ColorType', 'name', 'description')%
  </tbody>
</table>
```

The columns can be `name`, `description` or `comment:<prefix>`. The last one shows the value's `comments` entry
that starts with `<prefix> - `, without that start. For example, `comment:Source` shows `Source - RFC 8288` as `RFC 8288`.
A value without such a comment shows "No correlation.".

`%enum_rows` is the only marker a prose file can use. `%snippet` works only in the template.

In prose and in `spec_description`:

- write RFC 2119 keywords as bare words (`MUST`); ReSpec marks them up. `*MUST*` renders as nested emphasis;
- write `[[RFC3986]]` for a normative reference and `[[?RFC3986]]` for an informative one; ReSpec adds the bibliography entry.

A prose file marks an assertion as `<span class="rfc2119-assertion" id="…">`. Never change or remove an existing `id`:
test reports and implementations refer to it.

!!! warning
    Every file in the `prose` folder must be used, or the run stops. A file is used when its name is
    `<Class>.html` or `<Class>.intro.html` and the class has a table in the spec. So a renamed class can't silently
    lose its text, but a stray file, or prose for a class with `spec_exclude: true`, also stops the run.
    Hidden files such as `.DS_Store` are ignored.

## Glossary

A YAML file of terms. A description links to a term when it writes it as `[=term=]`:

```yaml
terms:
  Lamp:
    id: lamp                     # a term defined in this specification
    aliases: [ "lamps" ]         # other ways to write the term
  anyURI:
    href: "https://www.w3.org/TR/2012/REC-xmlschema11-2-20120405/#anyURI"   # a term defined elsewhere
```

Each term has an `id` (the `id` of its definition in this document) or an `href` (a full link).

## Output

```text
<output>            the specification, e.g. resources/gens/index.html
<assertions_csv>    if set
```

Open the HTML in a browser: ReSpec formats it when the page loads.

Every row of a vocabulary table is a testable assertion with a fixed `id`, `td-vocab-<slot>--<Class>`,
so test reports can refer to it. `<slot>` is the slot's `alias` if it has one; `@context` and `@type` become
`at-context` and `at-type`, and `@name` becomes `name`. The ids start with `td-vocab-` for every vocabulary.

The columns of a table:

| Column | Shows |
|---|---|
| Vocabulary term | the slot's `alias`, else its name |
| Description | the slot's description; see `spec_description` under [Annotations](#annotations) |
| Assignment | **with default** for `spec_default`; **mandatory** for a slot that is `required` (also in `slot_usage`), has a `minimum_value` above 0, or is required by one `exactly_one_of` / `any_of` alternative of the class; **optional** for the rest |
| Type | the range, linked to its definition; see below |

The Type column shows:

| Range | Type |
|---|---|
| a type or class | its name, or its `range_labels` label |
| `multivalued: true` | `Array of` the range |
| `multivalued` and `inlined` with an `identifier` | `Map of` the range |
| a class with an `identifier`, not `inlined` | the range of the identifier, since the value names the instance |
| `exactly_one_of` or `any_of` | the alternatives, joined with `or` |
| an enum | `string (e.g., …)` with its values; `anyURI (one of …)` when the enum's `enum_uri` is `linkml:uri` |
| a slot with LinkML `examples` | the type followed by `(e.g., …)` with the example values |

## Annotations

| Annotation | Put it on | What it does |
|---|---|---|
| `spec_description` | a class or slot | Text for the spec instead of `description`. May hold HTML and `[[RFC2119]]` references. |
| `spec_exclude: true` | a class, slot or attribute | Leaves it out of the spec. Use it for `identifier` slots. In `slot_usage` it has no effect. |
| `spec_default: true` | a slot | Assignment column says "with default", linked to `default_values_anchor`. |
| `spec_type_values` | a slot | Lists the allowed values in the Type column. See below. |
| `assertion_id`, `assertion_text`, `assertion_type` | a class | Adds one assertion after the class's prose. Use `assertions` with a list for more than one. |

A slot's description comes from the first of these that is set: `spec_description` in the class's `slot_usage`,
`description` in `slot_usage`, then the slot's own `spec_description` and `description`.

`assertion_type` is `rfc2119-assertion` (the default), `rfc2119-default-assertion` or `rfc2119-table-assertion`.
Another value is replaced by the default, with a warning. An assertion without an id or a text is left out, with a warning.

The Type column shows examples of an enum's values. To list them as the only allowed values:

```yaml
in:
  annotations:
    spec_type_values:
      value:
        mode: one_of       # "one of …"; leave it out for "e.g., …"
        values: [header, query, body, cookie, auto]
```

`mode` may also be written `one-of`, `one of` or `closed`.

## Errors

| Condition | What happens |
|---|---|
| A missing `template`, `output` or `sections` | The run stops before any generator runs (exit code 3). |
| A path that doesn't exist (`template`, `prose`, `snippets`, `figures`, `glossary`, `extra_asserts`) | The run stops before any generator runs (exit code 3). |
| A `sections[].schema` that isn't the schema of a vocabulary, or a section `id` used twice | The run stops before any generator runs (exit code 3). |
| A prose file that isn't used | The run stops (exit code 5). See [Prose](#prose). |
| An unknown marker in a prose file, e.g. `%snippet` | The run stops (exit code 5). |
| With `assertions_csv` set: two assertions with the same id, or an assertion without an id | The run stops (exit code 5). |
| More `%s` markers than `sections` | A warning; the extra `%s` stay in the output. |
| Fewer `%s` markers than `sections` | No message; the last sections are left out. Check that each section is in the output. |
| [Bikeshed](https://speced.github.io/bikeshed/), which adds the glossary links to the tables, fails | A warning; the tables are written without those links. |

## Example

With the template above, the schema from [Writing a schema](../writing-a-schema.md), and a prose file `Lamp.html`:

```html
<p>A lamp without <code>modes</code> has one fixed light.</p>
```

the `Lamp` part of the output is:

```html
<section>
 <h3 id="lamp"><code>Lamp</code></h3>
 <p>A lamp that can be dimmed.</p>
 <table class="def numbered">
  <caption>Vocabulary Terms in Lamp Level</caption>
  <thead>
   <tr><th>Vocabulary term</th><th>Description</th><th>Assignment</th><th>Type</th></tr>
  </thead>
  <tbody>
   <tr class="rfc2119-table-assertion" id="td-vocab-brightnessLevel--Lamp">
    <td><code>brightnessLevel</code></td>
    <td>Brightness in percent.</td>
    <td>optional</td>
    <td><a href="https://www.w3.org/TR/2012/REC-xmlschema11-2-20120405/#integer"><code>integer</code></a></td>
   </tr>
   <tr class="rfc2119-table-assertion" id="td-vocab-modes--Lamp">
    <td><code>modes</code></td>
    <td>Light modes, keyed by name.</td>
    <td>optional</td>
    <td><a href="https://infra.spec.whatwg.org/#ordered-map">Map</a> of <a href="#mode"><code>Mode</code></a></td>
   </tr>
  </tbody>
 </table>
 <p>A lamp without <code>modes</code> has one fixed light.</p>
</section>
```

`Mode` follows in the same way. Its `name` slot is left out because it has `spec_exclude: true`.
