"""languages.py / generators.py — entry points manufactured from the registry."""
from __future__ import annotations

import pytest


def test_language_entrypoints_exist_for_each_spec():
    from core import languages
    from core.dsl import DSL_REGISTRY

    for name in DSL_REGISTRY:
        fn = getattr(languages, name, None)
        assert callable(fn), f"missing language entry point {name}"
        assert DSL_REGISTRY[name].description in (fn.__doc__ or "")


def test_generator_entrypoints_exist_for_each_spec_and_target():
    from core import generators
    from core.dsl import DSL_REGISTRY

    for name in DSL_REGISTRY:
        if DSL_REGISTRY[name].renderer is None:
            continue
        for target in ("plantuml", "svg"):
            fn = getattr(generators, f"{name}_{target}", None)
            assert callable(fn), f"missing generator entry point {name}_{target}"


def test_generator_refuses_to_overwrite(tmp_path, monkeypatch, capsys):
    from core import generators

    target = tmp_path / "m.usecase.svg"
    target.write_text("old")
    fake_model = type("M", (), {"_tx_filename": str(tmp_path / "m.usecase")})()

    generators._run(fake_model, tmp_path, overwrite=False, links="none", layout="dot", svg=True)
    out = capsys.readouterr().out
    assert "Not overwriting" in out
    assert target.read_text() == "old"  # untouched
