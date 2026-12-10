# Slot usage

`slot_usage` changes a slot for one class only, for example to narrow its range or to make it required.
The slot stays as it is in every other class.

## Example

`Device` defines `status` as any string. `Lamp` allows only `on` and `off`, and requires it:

```yaml
classes:
  Device:
    slots:
      - status            # range: string
  Lamp:
    is_a: Device
    slot_usage:
      status:
        range: PowerState
        required: true
```

## Output

The JSON Schema (`jsonschema/jsonschema.json`). `Device` keeps the plain string:

```json
"Device": {
  "properties": {
    "status": {
      "description": "Current status of the device.",
      "type": "string"
    }
  }
}
```

`Lamp` gets the narrowed slot:

```json
"properties": {
  "status": {
    "description": "Current status of the device.",
    "enum": [
      "on",
      "off"
    ],
    "type": "string"
  },
  …
},
"required": [
  "title",
  "status"
]
```

The ontology has one `lamp:hasStatus` property for both classes. A `slot_usage` that gives the slot a different
`slot_uri` makes a separate property.
