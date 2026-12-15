"""An unknown term in a ``[=Term=]`` link, or Bikeshed not running, fails the generation."""

from pathlib import Path

import pytest

from wot_toolchain.errors import GenerationError
from wot_toolchain.specgen.bikeshed_processor import process_fragments

_GLOSSARY = """\
terms:
  Consumer:
    id: dfn-consumer
    aliases: []
"""


def _process(tmp_path: Path, fragment: str) -> str:
    glossary = tmp_path / "glossary.yaml"
    glossary.write_text(_GLOSSARY, encoding="utf-8")
    return process_fragments(["thing"], [fragment], glossary)[0]


def test_link_to_an_unknown_term_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(GenerationError) as raised:
        _process(tmp_path, "<p>A [=Consumr=] reads it.</p>")

    assert "Consumr" in str(raised.value)
    assert "thing" in str(raised.value)


def test_link_to_a_glossary_term_is_not_an_error(tmp_path: Path) -> None:
    processed = _process(tmp_path, "<p>A [=Consumer=] reads it.</p>")

    assert 'href="#dfn-consumer"' in processed


def test_bikeshed_that_cannot_be_run_is_an_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))

    with pytest.raises(GenerationError, match="Bikeshed"):
        _process(tmp_path, "<p>A [=Consumer=] reads it.</p>")
