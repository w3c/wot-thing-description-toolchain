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

**2. Set up a uv project**

```bash
uv init --bare --python 3.14
```

This creates only a `pyproject.toml` file. It does not create a `src/` folder or any sample code.
Your project only needs to list the tool as a dependency.

Already have a `pyproject.toml`? You can skip this step. Make sure the file has no
`[build-system]` or `[project.scripts]` section, unless your project is a Python package
with its own code.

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

## If something goes wrong

You may see this error when you run `uv run wot-toolchain`:

```text
error: Failed to build `my-project @ file:///.../my-project`
  cause: Expected a Python module at: src/my_project/__init__.py
```

This means uv is trying to build your project as a Python package, and it can't find the
package code. Your project doesn't need that. It only uses the tool.

To fix it, open `pyproject.toml` and remove the `[build-system]` and `[project.scripts]`
sections. Then run the command again.

Before:

```toml
[project]
name = "my-project"
version = "0.1.0"
requires-python = ">=3.14"
dependencies = ["wot-toolchain"]

[project.scripts]
my-project = "my_project:main"

[build-system]
requires = ["uv_build"]
build-backend = "uv_build"
```

After:

```toml
[project]
name = "my-project"
version = "0.1.0"
requires-python = ">=3.14"
dependencies = ["wot-toolchain"]
```

Next you will learn how to write a schema
