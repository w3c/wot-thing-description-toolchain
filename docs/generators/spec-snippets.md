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
Otherwise the run stops with an error; see [Errors](#errors).
`%snippet` works in the template only, not in [prose](spec.md#prose) files.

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
| `show_paths` | none | The opposite: show only these parts. Don't use with `hide_paths`: if both are set, only `hide_paths` applies. |

### Groups

A group is written `%snippet('group-name')%` like a snippet. It has two layouts.
Each snippet a group shows needs its own entry under `snippets`, which sets how that snippet is shown.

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

### Group fields

| Field | Layout | Default | What it does |
|---|---|---|---|
| `title` | both | required | Caption of the example. |
| `layout` | both | tabs | `with-default` for the checkbox layout; leave it out for tabs. |
| `tabs` | tabs | | The tabs, in order. |
| `id` | with-default | none | HTML id of the example. The tabs layout ignores it. |
| `toggle_label` | with-default | `with Default Values` | Text of the checkbox. |
| `compact`, `expanded` | with-default | | The snippets shown with the checkbox off and on. |

Each entry of `tabs` has these fields:

| Field | Default | What it does |
|---|---|---|
| `snippet` | required | The snippet shown in the tab. |
| `label` | the snippet name | Text of the tab button. |
| `selected` | `false` | Whether the tab is open when the page loads. Set it on exactly one tab; this isn't checked. |
| `tab_class` | the snippet name, `-` replaced by `_` | CSS class that the tab-switching script uses. |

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

## Errors

All of these stop the run (exit code 5), except where it says otherwise.

| Condition | What happens |
|---|---|
| The template uses `%snippet` but `spec` has no `snippets` setting | The run stops. |
| `_snippets.yaml` is missing, or doesn't match the snippet schema | The run stops. |
| A snippet or group with no entry in `_snippets.yaml`, or no `.json` file | The run stops. |
| A snippet with layout `aside` and no `id` | The run stops. |
| A name that is both a snippet and a group | The run stops. |
| `%snippet` in a prose file | The run stops: an unknown marker. |
| A `.json` file that isn't valid JSON | No error; the file is shown as it is, and `hide_paths` and `show_paths` don't apply. |
