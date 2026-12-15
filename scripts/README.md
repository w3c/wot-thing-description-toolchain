# Scripts

## `prepare_upstream_template.py`

Temporary migration helper that replaces inline examples in the upstream W3C template (`resources/upstream/html/index.template.html`) with `%snippet()%` placeholder calls, producing `resources/index.template.html`. This script will be removed once the snippet system is merged upstream.

```bash
uv run python scripts/prepare_upstream_template.py
```

## `expand_instances.mjs`

Expands the valid instances in `tests/resources/td/` and the snippets in `resources/snippets/` that `_snippets.yaml` does not exclude from validation with the generated JSON-LD context (`resources/gens/jsonldcontext/context.jsonld`) using jsonld.js, without network access. It fails when an instance does not expand, or when an instance uses a key that the context defines, in a place where the context has no term for it. Instances that name a context other than `https://www.w3.org/ns/wot-next/td` by URL are skipped and listed.

It then compacts each expansion with the document's own `@context` and fails when the result differs from the document. Four differences in form are not counted: `@id` for `id`, a single value for an array of one value, the case of a language tag, and the order of keys. The documents listed in `tests/resources/known_failures/jsonld_roundtrip.yaml` are known to differ and are still to be checked; the script reports them as `TO CHECK` and fails when one of them differs in another way than listed, or no longer differs.

```bash
uv run wot-toolchain generate-wot-resources
npm ci --prefix scripts
node scripts/expand_instances.mjs
```
