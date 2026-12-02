# Install

The WoT Toolchain is built on [LinkML](https://linkml.io), the Linked Data Modeling Language.
LinkML is installed with the tool, so you don't need to install it separately.

## Requirements

| Tool | Version | Why |
|---|---|---|
| [Python](https://www.python.org/downloads/) | 3.14 or newer | Runs the tool |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | latest | Installs the tool and its dependencies |
| [Graphviz](https://graphviz.org/download/) | any | Draws the SVG diagrams (only for `visualization`) |

## Install the tool

**1. Go to your project folder**

```bash
cd my-project
```

**2. Set up a uv project** (skip if you already have a `pyproject.toml`)

```bash
uv init --python 3.14
```

**3. Add the tool**

The stable version:
```bash
uv add git+https://github.com/w3c/wot-thing-description-toolchain --tag v0.1.0-rc.1
```

or the newest one:
```bash
uv add git+https://github.com/w3c/wot-thing-description-toolchain
```

**4. Check that it works**

```bash
uv run wot-toolchain --help
```

Next: [configure](configuration.md) the tool for your project.
