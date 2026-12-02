# Setup and tests

## Set up

```bash
git clone https://github.com/w3c/wot-thing-description-toolchain-tmp.git
cd wot-thing-description-toolchain-tmp
uv sync --locked
uvx pre-commit install
```

The hooks run `ruff --fix`, `ruff-format`, and `linkml-lint` on the four vocabulary schemas.

## Generate and test

```bash
uv run wot-toolchain generate-wot-resources
uv run python scripts/validate_snippets.py
uv run pytest
```

Most tests read `resources/gens/`, so generate first.

## Tests

| Folder | Checks |
|---|---|
| `tests/unit/` | CLI, transforms, RDF terms, SHACL post-steps, snippet metadata, spec defaults; no generated files needed |
| `tests/conformance/` | TD instances in `tests/resources/td/<topic>/{valid,invalid}/` against the generated JSON Schema, and verdicts against upstream |
| `tests/goldens/` | Snapshots, upstream specification HTML and assertion inventory, snippets, approved divergences |

| Data | Updated |
|---|---|
| `tests/resources/snapshots/` | `uv run pytest tests/goldens/test_snapshots.py --update-goldens`, after review |
| `tests/resources/approved_divergences/` | by hand, with maintainer approval |
| `resources/upstream/` | never by a test; maintainer approval only |

To add a test instance, drop a `.jsonld` file into `valid/` or `invalid/` of its topic.

## CI

`.github/workflows/main.yaml`:

| Job | Does |
|---|---|
| `static-analysis` | ruff, mypy, LinkML lint (non-blocking), strict docs build |
| `build` | generate, validate snippets, check artifacts, build package |
| `tests` | `uv run pytest` |
| `deploy-pages` | on `main`: publish `resources/gens/` |

`deploy-docs.yaml` publishes this site; `release.yaml` attaches `jsonschema.json` to a release.

## This site

```bash
uv run --group docs zensical serve
```

Add a new page to `nav` in `zensical.toml`. CI builds with `--strict`, which fails on a broken link.
