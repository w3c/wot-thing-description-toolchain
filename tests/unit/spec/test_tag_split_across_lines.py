"""A start tag split across lines, as Prettier writes it, yields the same specification."""

from pathlib import Path

from wot_toolchain.specgen.bikeshed_processor import process_fragments

_ONE_LINE = '<p><span class="rfc2119-assertion" id="td-x">A Thing MUST have a title.</span></p>'
_SPLIT = '<p>\n  <span class="rfc2119-assertion" id="td-x"\n    >A Thing MUST have a title.</span\n  >\n</p>'


def _process(fragment: str) -> str:
    return process_fragments(["thing"], [fragment], None)[0]


def test_split_start_tag_keeps_the_assertion() -> None:
    processed = _process(_SPLIT)

    assert '<span class="rfc2119-assertion" id="td-x">' in processed
    assert "&lt;span" not in processed
    assert "<blockquote>" not in processed


def test_split_start_tag_gives_the_same_text_as_one_line() -> None:
    assert "".join(_process(_SPLIT).split()) == "".join(_process(_ONE_LINE).split())
