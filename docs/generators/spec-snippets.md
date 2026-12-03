# Snippets

Part of the [HTML specification](spec.md) generator (`spec.snippets`).

Snippets are the JSON examples of the specification. Each one is a `.json` file in the snippets folder,
and the template shows it where it says `%snippet('name')%`.

## Enable it

```yaml
generators:
  spec:
    snippets: resources/snippets
```

```text
resources/snippets/
├─ _snippets.yaml        ← required: one entry per snippet
├─ simple-lamp.json      ← %snippet('simple-lamp')%
└─ lamp-with-modes.json
```

In the template:

```html
<p>A minimal lamp looks like this:</p>
%snippet('simple-lamp')%
```

Every snippet the template uses needs an entry in `_snippets.yaml`, and the default layout needs an `id`.
Otherwise the run stops with an error.

## `_snippets.yaml`

Two maps: `snippets` sets how one snippet is shown, and `groups` combines several snippets into one example.
The file is checked against the toolchain's snippet schema on every run; a wrong field stops the run.

```yaml
snippets:
  simple-lamp:
    id: example-simple-lamp       # HTML id, so the text can link to it: [[[#example-simple-lamp]]]
    title: A minimal lamp
  lamp-with-modes:
    id: example-lamp-with-modes
    title: A lamp with two modes
    show_paths:                   # show only these parts, "// ..." for the rest
      - modes
```

### Snippet fields

| Field | Default | What it does |
|---|---|---|
| `id` | none | HTML id of the example. Required with `layout: aside`. |
| `title` | none | Caption of the example. |
| `layout` | `aside` | `aside` gives a numbered ReSpec example, `pre` a plain code block. |
| `validate` | `true` | Whether the snippet is checked against the generated JSON Schema. Set `false` for partial examples. |
| `hide_paths` | none | Parts of the JSON to replace with `// ...`, as dot paths. `*` matches any key, e.g. `properties.*.forms`. |
| `show_paths` | none | The opposite: show only these parts. Don't use with `hide_paths`. |

### Groups

A group is written `%snippet('group-name')%` like a snippet. It has two layouts.

**Tabs**, to compare variants side by side:

```yaml
groups:
  lamp-protocols:
    title: The lamp over HTTP and CoAP
    tabs:
      - snippet: lamp-http
        label: HTTP
        selected: true            # exactly one tab
      - snippet: lamp-coap
        label: CoAP
```

**With default**, a checkbox that switches between a short and a full version:

```yaml
groups:
  lamp-defaults:
    layout: with-default
    title: A lamp with and without default values
    toggle_label: with Default Values
    compact: lamp-compact
    expanded: lamp-expanded
```

## Output

`%snippet('simple-lamp')%` with the entry above becomes:

```html
<aside class="example" id="example-simple-lamp" title="A minimal lamp">
<pre>
{
    "brightnessLevel": 80,
    "modes": { "night": { "color": "warm" } }
}</pre>
</aside>
```

ReSpec numbers the example and adds its caption when the page loads.

## Validation

The generator doesn't check the JSON of the snippets. In this repository,
`scripts/validate_snippets.py` checks every snippet with `validate: true` against the generated
Thing Description JSON Schema (and Thing Models against the TM schema), and CI runs it.
The script's paths are those of the TD, so another project needs its own copy.
