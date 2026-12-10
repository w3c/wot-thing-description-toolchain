# WoT LinkML Schemas

The LinkML schemas in this directory are the single source of truth for all generated WoT artifacts.

`profiles/` holds schemas that import a vocabulary schema and narrow it for one generator only, such as `profiles/td_jsonschema.yaml` for the JSON Schema (`generators.jsonschema.schema` in `wot-toolchain.yaml`).

For schema authoring rules, see the [Editing schemas](../../docs/examples/add-property.md) pages and:

- [Schema conventions](../../docs/reference/schema-conventions.md) — class/slot naming, URIs, `slot_usage`, `inlined`, `identifier`, checklists
- [Annotations](../../docs/reference/annotations.md) and [Specification annotations](../../docs/reference/spec-annotations.md) — `jsonschema_*`, `jsonld_*` and `spec_*` annotations, native LinkML features
- [Where a fix goes](../../docs/contributing/architecture.md#where-a-fix-goes) — where a generator workaround belongs
- [LinkML gaps](../../docs/contributing/linkml-gaps.md) — confirmed generator limitations and workarounds
