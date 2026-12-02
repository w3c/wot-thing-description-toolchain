# LinkML gaps

Where the LinkML generators (revision pinned in `uv.lock`) fall short of the TD, and what the toolchain does. **Workaround**: the toolchain compensates. **Shaping**: it reshapes valid output to the published shape. **Open**: not handled. Check a newer LinkML release before adding a workaround.

## JSON Schema

Rules live in hooks of `WotJsonSchemaGenerator` (`artifacts/jsonschema/generator.py`).

### Type designator crash

A `designates_type` slot with an enum range crashes upstream (`No such type`). `before_generate_class_slot` hands upstream a copy without the flag. *Workaround.*

### Discriminated unions

No dispatch on a discriminator value. `jsonschema_oneof_dispatch` → `_state_oneof_dispatch` emits a `oneOf` of the subclasses plus, with `include_unknown`, a catch-all branch (`scheme` matching `.+:.*`). *Workaround.*

### Form variants per affordance

One `Form` definition, but `op` is constrained by location. `jsonschema_enum_subset_partition` and `jsonschema_form_subset` emit one form variant per subset. *Workaround.*

### Subclass flattening

`DataSchema` is one flat object in the TD. `jsonschema_flatten_subclasses` merges the subclasses' members into it. *Shaping.*

### String maps

`titles`/`descriptions` values come out as `anyOf` object-or-string. `_fix_additional_props_anyof` (`refs.py`) keeps the string. *Workaround.*

### Unique items

`list_elements_unique` emits nothing. `get_subschema_for_slot` adds `uniqueItems: true`. *Workaround.*

### Slot conditions on aliased slots

Conditions use the slot name (`security_oneOf`) instead of its alias (`oneOf`). `aliased_slot_name` returns the alias. *Workaround.*

### Prefix members

No way to fix the first items of an array. `jsonschema_prefix_members` turns them into `const` items. *Workaround.*

### Smaller rewrites

*Shaping:* a one-branch `oneOf` is unwrapped; `minimum_value` plus `none_of` equal becomes `exclusiveMinimum`; identifier slots are left out; enums are inlined; `linkml:Any` references are dropped; unused helper definitions are pruned by the two post-steps.

## JSON-LD context

The context is upstream's output, unchanged. *All open:*

- no `@container` (index, id, language or set maps);
- `name`, `language_tag`, `security_scheme_key` map to `@id`;
- no scoped terms by location; all terms at the root;
- enum values are not terms (no `@type: @vocab`);
- `title`/`description` coerced to `rdf:PlainLiteral`;
- `Any`-ranged slots coerced to `@id`.

`jsonld_index` and `jsonld_container` record the intent but only OWL reads them.

## SHACL

Post-steps in `artifacts/shacl/postprocess.py`.

### Literal datatype

`rdfs:Literal`/`rdf:PlainLiteral` datatypes never match JSON-LD data. `remove_literal_datatype` drops them. *Workaround.*

### Language string alternatives

`exactly_one_of` over `string`/`langString` is ignored. `add_langstring_alternatives` writes an `sh:or` (class `slot_usage` only). LinkML discussions [#2199](https://github.com/orgs/linkml/discussions/2199), [#2896](https://github.com/orgs/linkml/discussions/2896). *Workaround.*

### Not empty when present

`minimum_cardinality: 1` also emits `sh:minCount 1`, making the slot mandatory. `_for_rdf` (`pipeline.py`) drops it for optional slots. *Workaround.*

### JSON-LD keywords in shapes

`@context`/`@type` slots get shapes with paths (`td:atType`) that never occur in data. *Open.*

## OWL

Rules live in `WotOwlGenerator` (`artifacts/owl/generator.py`).

### Annotation IRIs

CURIE-keyed annotation values become literals. `add_metadata` emits `rdfs:seeAlso`, `rdfs:subClassOf`, `rdfs:isDefinedBy` (http/https/urn) and `rdfs:subPropertyOf` as IRIs. *Workaround.*

### Multiple domains

A shared slot gets no domain. `_domain_classes` derives the using classes and emits a single class or an `owl:unionOf`. *Workaround.*

### Attribute ranges

Class attributes get no domain or range. `WotOwlGenerator` emits them as properties with both. *Workaround.*

### Other OWL rewrites

*Shaping:* no `owl:Restriction` (constraints live in SHACL); enum values as individuals (`permissible_values: instance`); only own-namespace terms (`only_root_schema`); `rules`, `none_of`, facets and foreign `is_a` dropped; an enum whose values all have a `meaning` gives an object property with an `owl:oneOf` range; two different ranges on one property stop the run.
