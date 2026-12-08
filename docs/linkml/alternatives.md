# Alternatives

A slot can accept values of different forms. List each form as one branch, with its own `range` and limits.

| Key | What it does |
|---|---|
| `exactly_one_of` | The value matches exactly one branch. |
| `any_of` | The value matches at least one branch. |

## Example

A color is either a named color or a hex code:

```yaml
Lamp:
  attributes:
    color:
      description: A named color or a hex code.
      exactly_one_of:
        - range: ColorType
        - range: string
          pattern: "^#[0-9a-f]{6}$"
```

## Output

The JSON Schema (`jsonschema/jsonschema.json`). The enum values are written into their branch:

```json
"color": {
  "description": "A named color or a hex code.",
  "oneOf": [
    {
      "enum": [
        "warm",
        "cold"
      ],
      "type": "string"
    },
    {
      "pattern": "^#[0-9a-f]{6}$",
      "type": "string"
    }
  ]
}
```

`any_of` gives `anyOf` the same way.
