# Architecture

Module paths are relative to `src/wot_toolchain/`.

```
wot-toolchain.yaml ──► config.py ──► Config
resources/schemas/ ──► schema_utils.SchemaStore ──► merged SchemaView
                                │
                     pipeline.run_pipeline
                                │
  jsonschema → shacl → jsonldcontext → owl → linkml → visualization → spec
```

## Generators

| Generator | Built by | Post-steps |
|---|---|---|
| `jsonschema` | `WotJsonSchemaGenerator` (`artifacts/jsonschema/generator.py`) on the profile | `remove_excluded_defs`, `remove_unreferenced_candidate_defs` |
| `shacl` | `WotShaclGenerator` (`artifacts/shacl/generator.py`) on the RDF view of the schema (`shacl/rdf_view.py`) | `add_langstring_alternatives`, `remove_literal_datatype` |
| `jsonldcontext` | `WotContextGenerator` (`artifacts/jsonld_context/generator.py`) | none |
| `owl` | `WotOwlGenerator` (`artifacts/owl/generator.py`), header from `owl/header.py` | Turtle via `serializers/wot_turtle.py` |
| `linkml` | LinkML `LinkmlGenerator` | none |
| `visualization` | `generators/visualization.py` (Graphviz) | none |
| `spec` | `generators/respec.py` with `specgen/` (tables, prose, snippets, Bikeshed, assertions) | none |

## Modules

| Module | Role |
|---|---|
| `cli.py` | Options, logging, exit status |
| `config.py` | Loads and checks `wot-toolchain.yaml` against `schemas/config.yaml` |
| `artifacts/transforms.py` | `Transform`: name, kind, reason, function, `after` |
| `artifacts/rdf_terms.py` | RDF terms a schema declares, for OWL |
| `artifacts/jsonschema/refs.py` | Reference resolution and inlined enums |
| `specgen/tables.py` | Vocabulary tables |
| `errors.py` | `ConfigError` (3), `SchemaError` (4), `GenerationError` (5) |

## Where a fix goes

1. **Schema** — if LinkML can express it.
2. **Generator hook** — a rule in `WotJsonSchemaGenerator` or `WotOwlGenerator`.
3. **Transform** — only when it needs the finished artifact; add a `Transform` with its reason.
4. **Serializer** — ordering and formatting only.

Record every workaround in [LinkML gaps](linkml-gaps.md). Never edit `resources/gens/`.
