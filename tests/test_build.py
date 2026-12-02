"""core/build.py — discovery, result capture and diagram writing."""
from __future__ import annotations

from pathlib import Path
import os
import shutil

import pytest
from click.testing import CliRunner

from core import build as build_mod
from core.cli import main
from core.plantuml import output as plantuml_output


def test_sample_models_build_with_sample_metamodels(tmp_path):
    from core.languages import configure_metamodels

    project = Path(__file__).resolve().parents[1]
    try:
        result = CliRunner().invoke(main, [
            "--metamodel-dir", str(project / "02_metamodels"), "build",
            str(project / "03_models/Example.requirements"),
            str(project / "03_models/Example.usecase"), "--out", str(tmp_path),
            "--no-svg", "--no-ocl",
        ])
        assert result.exit_code == 0, result.output
        assert (tmp_path / "Example.pdf").is_file()
        assert (tmp_path / "Example.srs.pdf").is_file()
        assert not (tmp_path / "Example.requirements.puml").exists()
        assert (tmp_path / "Example.usecase.puml").is_file()
    finally:
        configure_metamodels(None)


def test_cli_switches_grammar_and_constraints_together(tmp_path):
    from core import paths
    from core.data.projdsl import SPEC
    from core.languages import configure_metamodels
    from core.ocl.bridge import ocl_file

    original = paths.metamodels_dir()
    alternate = tmp_path / "metamodels"
    shutil.copytree(original, alternate)
    grammar = alternate / "requirements.tx"
    grammar.write_text(grammar.read_text().replace("'ReqModel'", "'AltModel'", 1))
    project = Path(__file__).resolve().parents[1]
    source = project / "03_models/Example.requirements"
    modified = tmp_path / "alternate.requirements"
    modified.write_text(source.read_text().replace("ReqModel", "AltModel", 1))
    runner = CliRunner()

    def build(directory, model):
        return runner.invoke(main, [
            "--metamodel-dir", str(directory), "build", str(model),
            "--out", str(tmp_path / "out"), "--no-svg", "--no-ocl", "--output", "pdf",
        ])

    try:
        result = build(original, source)
        assert result.exit_code == 0, result.output
        result = build(alternate, modified)
        assert result.exit_code == 0, result.output
        assert ocl_file(SPEC) == alternate / "requirements.ocl"
        result = build(original, modified)
        assert result.exit_code != 0
        assert "FAIL" in result.output
    finally:
        configure_metamodels(None)


def test_cli_switches_referenced_language_and_requirement_cache(tmp_path, monkeypatch):
    from core import paths
    from core.languages import configure_metamodels

    original = paths.metamodels_dir()
    alternate = tmp_path / "metamodels"
    shutil.copytree(original, alternate)
    grammar = alternate / "requirements.tx"
    grammar.write_text(grammar.read_text().replace("'ReqModel'", "'AltModel'", 1))
    models = tmp_path / "models"
    models.mkdir()
    project = Path(__file__).resolve().parents[1]
    for name in ("Example.usecase", "Example.requirements"):
        shutil.copy(project / "03_models" / name, models / name)
    requirements = models / "Example.requirements"
    runner = CliRunner()
    monkeypatch.delenv("USECASE_MODEL_ROOT", raising=False)

    def build(directory):
        return runner.invoke(main, [
            "--metamodel-dir", str(directory), "build", str(models / "Example.usecase"),
            "--out", str(tmp_path / "out"), "--output", "diagram", "--no-svg", "--no-ocl",
        ])

    try:
        result = build(original)
        assert result.exit_code == 0, result.output
        stat = requirements.stat()
        requirements.write_text(requirements.read_text().replace("ReqModel", "AltModel", 1))
        os.utime(requirements, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        result = build(alternate)
        assert result.exit_code == 0, result.output
        result = build(original)
        assert result.exit_code != 0
    finally:
        configure_metamodels(None)


def test_missing_selected_grammar_reports_error(tmp_path):
    project = Path(__file__).resolve().parents[1]
    result = CliRunner().invoke(main, [
        "--metamodel-dir", str(tmp_path), "check",
        str(project / "03_models/Example.requirements"),
    ])
    assert result.exit_code != 0
    assert "Grammar not found:" in result.output
    from core.languages import configure_metamodels
    configure_metamodels(None)


def test_switching_metamodel_directory_preserves_other_registered_languages(tmp_path):
    from textx import language_descriptions, metamodel_for_language
    from textx.registration import register_language
    from core import paths
    from core.languages import configure_metamodels

    original = paths.metamodels_dir()
    alternate = tmp_path / "metamodels"
    shutil.copytree(original, alternate)
    metamodel_for_language("projdsl")
    register_language("temporary-language", "*.temporary", metamodel=lambda: None)
    try:
        configure_metamodels(alternate)
        assert "temporary-language" in language_descriptions()
    finally:
        configure_metamodels(None)
        language_descriptions().pop("temporary-language", None)


def _touch(path: Path, text="x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def test_result_ok_property():
    ok = build_mod.Result(source=Path("a"))
    bad = build_mod.Result(source=Path("b"), error="boom")
    assert ok.ok and not bad.ok


def test_discover_expands_directories_recursively(tmp_path):
    a = _touch(tmp_path / "a.requirements")
    b = _touch(tmp_path / "sub" / "b.usecase")
    _touch(tmp_path / "old.ucdsl")
    _touch(tmp_path / "ignore.txt")
    _touch(tmp_path / "sub" / "ignore.md")
    found = build_mod.discover([tmp_path])
    assert found == sorted([a.resolve(), b.resolve()])


def test_discover_accepts_single_files(tmp_path):
    a = _touch(tmp_path / "a.requirements")
    assert build_mod.discover([a]) == [a.resolve()]


def test_discover_rejects_missing_paths(tmp_path):
    with pytest.raises(FileNotFoundError):
        build_mod.discover([tmp_path / "nope"])


def test_discover_deduplicates(tmp_path):
    a = _touch(tmp_path / "a.requirements")
    assert build_mod.discover([tmp_path, a]) == [a.resolve()]


def test_write_creates_parent_dirs(tmp_path):
    target = tmp_path / "deep" / "nested" / "f.txt"
    build_mod._write(target, "hello")
    assert target.read_text() == "hello"


def test_write_diagram_writes_requested_formats(tmp_path, monkeypatch):
    monkeypatch.setattr(plantuml_output, "to_plantuml", lambda m, l, lay, **kw: "@startuml\nX\n@enduml")
    monkeypatch.setattr(plantuml_output, "render_svg", lambda src: "<svg/>")
    monkeypatch.setattr(plantuml_output, "render", lambda src, fmt: b"PNG")
    base = tmp_path / "out" / "model.usecase"
    puml, svg, png = build_mod.write_diagram(
        object(), base, links="none", layout="dot", puml=True, svg=True, png=True
    )
    assert puml.read_text() == "@startuml\nX\n@enduml"
    assert svg.read_text() == "<svg/>"
    assert png.read_bytes() == b"PNG"


def test_write_diagram_can_skip_puml(tmp_path, monkeypatch):
    monkeypatch.setattr(plantuml_output, "to_plantuml", lambda m, l, lay, **kw: "src")
    base = tmp_path / "model.requirements"
    puml, svg, png = build_mod.write_diagram(object(), base, puml=False)
    assert puml is None and svg is None and png is None
    assert not Path(f"{base}.puml").exists()


def test_build_file_preserves_relative_folder(tmp_path, monkeypatch):
    src = _touch(tmp_path / "models" / "sub" / "m.usecase")
    captured = {}

    model = type("UCModel", (), {})()
    monkeypatch.setattr(build_mod, "load_model", lambda p: model)
    monkeypatch.setattr(
        plantuml_output,
        "write_diagram",
        lambda model, base, **kw: captured.setdefault("base", base)
        and (Path(f"{base}.puml"), None, None),
    )
    out = tmp_path / "out"
    result = build_mod.build_file(
        src.resolve(), out, tmp_path / "models", links="none", layout="dot", svg=False,
        ocl_check=False,
    )
    assert result.ok
    assert captured["base"] == out / "sub" / "m.usecase"


def test_build_file_captures_errors_and_continues(tmp_path, monkeypatch):
    src = _touch(tmp_path / "m.usecase")
    model = type("UCModel", (), {})()
    monkeypatch.setattr(build_mod, "load_model", lambda p: model)
    monkeypatch.setattr(
        plantuml_output, "write_diagram",
        lambda *a, **k: (_ for _ in ()).throw(ValueError("bad model")),
    )
    result = build_mod.build_file(
        src.resolve(), tmp_path / "out", tmp_path, links="none", layout="dot", svg=False,
        outputs=("diagram",), ocl_check=False,
    )
    assert not result.ok
    assert "bad model" in result.error


def test_build_file_falls_back_to_file_parent(tmp_path, monkeypatch):
    # A file outside every input directory lands directly under out_dir.
    src = _touch(tmp_path / "loose" / "m.usecase")
    model = type("UCModel", (), {})()
    monkeypatch.setattr(build_mod, "load_model", lambda p: model)
    monkeypatch.setattr(
        plantuml_output,
        "write_diagram",
        lambda model, base, **kw: (Path(f"{base}.puml"), None, None),
    )
    result = build_mod.build_file(
        src.resolve(), tmp_path / "out", tmp_path / "models", links="none", layout="dot", svg=False,
        outputs=("diagram",), ocl_check=False,
    )
    assert result.ok
    assert result.puml == tmp_path / "out" / "m.usecase.puml"
