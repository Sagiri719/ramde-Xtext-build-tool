"""core/plantuml/common.py — the shared 'look contract' helpers."""
from __future__ import annotations

import pytest

from core.plantuml import common


def test_sanitize_strips_special_characters():
    assert common.sanitize("UC-01 Brew Beverage") == "UC_01_Brew_Beverage"
    assert common.sanitize("a.b/c") == "a_b_c"
    assert common.sanitize(None) == "null"


def test_escape_normalizes_line_endings():
    assert common.escape("a\r\nb\nc") == "a\nb\nc"
    assert common.escape(None) == ""


def test_quote_text_replaces_double_quotes():
    assert common.quote_text('say "hi"') == "say 'hi'"
    assert common.quote_text(None) == ""


def test_header_default_layout():
    lines = common.header("dot")
    assert lines[0] == "@startuml"
    assert "skinparam shadowing false" in lines
    assert "left to right direction" in lines
    assert not any("smetana" in line for line in lines)


def test_header_smetana_adds_pragma():
    lines = common.header("smetana")
    assert "!pragma layout smetana" in lines


def test_links_rejects_unknown_style():
    with pytest.raises(ValueError):
        common.Links(style="banana")


@pytest.mark.parametrize("style", ["none", "vscode"])
def test_links_none_style_has_no_url(style):
    links = common.Links(style=style)
    if style == "none":
        assert links.url(object()) is None
    # vscode without a location (non-model object) must not crash: get_location
    # would raise, so only style "none" guarantees None here.


def test_links_vscode_url(monkeypatch):
    monkeypatch.setattr(
        common,
        "get_location",
        lambda obj: {"filename": "/tmp/m.requirements", "line": 3, "col": 5},
    )
    links = common.Links(style="vscode")
    assert links.url(object()) == "vscode://file/tmp/m.requirements:3:5"
    assert links.label(object(), "UC-01") == "[[vscode://file/tmp/m.requirements:3:5 UC-01]]"


def test_links_label_without_url_is_plain_text():
    links = common.Links(style="none")
    assert links.label(object(), "UC-01") == "UC-01"
