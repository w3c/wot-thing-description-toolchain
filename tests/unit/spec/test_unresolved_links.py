"""An unknown term in a ``[=Term=]`` link is reported as an error."""

import logging
from pathlib import Path

import pytest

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


def test_link_to_an_unknown_term_is_an_error(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.ERROR):
        _process(tmp_path, "<p>A [=Consumr=] reads it.</p>")

    errors = [record.getMessage() for record in caplog.records if record.levelno == logging.ERROR]
    assert len(errors) == 1
    assert "Consumr" in errors[0]
    assert "thing" in errors[0]


def test_link_to_a_glossary_term_is_not_an_error(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.ERROR):
        processed = _process(tmp_path, "<p>A [=Consumer=] reads it.</p>")

    assert 'href="#dfn-consumer"' in processed
    assert not [record for record in caplog.records if record.levelno == logging.ERROR]
