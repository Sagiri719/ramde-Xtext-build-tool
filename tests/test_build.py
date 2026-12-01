"""core/build.py — discovery, result capture and diagram writing."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import struct
import zlib

import pytest
from click.testing import CliRunner

from core import build as build_mod
from core.cli import main
from core.codegen import generate_python, generate_source
from core.plantuml import output as plantuml_output


def test_generate_standalone_coffee_simulator(tmp_path):
    project = Path(__file__).resolve().parents[1]
    target = tmp_path / "nested" / "coffee_machine.py"
    result = CliRunner().invoke(main, [
        "generate", str(project / "03_models/CoffeeMachine.state"),
        "--domain", str(project / "03_models/CoffeeMachine.domain"),
        "--out", str(target), "--no-ocl",
    ])
    assert result.exit_code == 0, result.output
    assert target.with_suffix(".html").exists()
    namespace = {"__name__": "generated_test"}
    exec(compile(target.read_text(), str(target), "exec"), namespace)
    simulator = namespace["Simulator"]()
    assert simulator.state == "Self Test"
    assert simulator.select_recipe("Espresso")["waterMl"] == 40
    for expected in ["Idle", "Choose Beverage", "Check Resources", "Grind Beans",
                     "Heat Water", "Brew", "Dispense", "Idle"]:
        assert simulator.step(1) == expected
    with pytest.raises(ValueError):
        simulator.step(0)
    assert simulator.state == "Idle"
    with pytest.raises(ValueError):
        simulator.select_recipe("unknown")
    run = subprocess.run(
        [sys.executable, "-I", str(target)],
        input="recipe Espresso\n1\nreset\nquit\n",
        text=True, capture_output=True, check=True,
    )
    assert "Recipe:" in run.stdout
    assert "State: Idle" in run.stdout
    assert run.stdout.count("State: Self Test") == 3


def test_generate_state_only_and_error_path():
    project = Path(__file__).resolve().parents[1]
    namespace = {"__name__": "generated_test"}
    exec(generate_python(build_mod.load_model(project / "03_models/CoffeeMachine.state")), namespace)
    simulator = namespace["Simulator"]()
    assert simulator.step(2) == "Error"
    assert simulator.step(1) == "Idle"
    assert namespace["MODEL"]["machines"] == []


def test_generate_rejects_wrong_model_without_writing(tmp_path):
    project = Path(__file__).resolve().parents[1]
    target = tmp_path / "coffee_machine.py"
    result = CliRunner().invoke(main, [
        "generate", str(project / "03_models/CoffeeMachine.domain"), "--out", str(target),
    ])
    assert result.exit_code != 0
    assert "Expected a StateMachineModel" in result.output
    assert not target.exists()


def test_generate_blocks_ocl_violations(tmp_path, monkeypatch):
    from core import ocl

    project = Path(__file__).resolve().parents[1]
    target = tmp_path / "coffee_machine.py"

    class Violation:
        def format(self, source):
            return f"{source}: RecipesBelowCutoff failed"

    monkeypatch.setattr(ocl, "available", lambda: True)
    monkeypatch.setattr(ocl, "validate", lambda *args: [Violation()])
    result = CliRunner().invoke(main, [
        "generate", str(project / "03_models/CoffeeMachine.state"),
        "--domain", str(project / "03_models/CoffeeMachine.domain"),
        "--out", str(target),
    ])
    assert result.exit_code != 0
    assert "RecipesBelowCutoff failed" in result.output
    assert not target.exists()


def test_generate_web_embeds_model_safely(tmp_path):
    import json
    import re

    project = Path(__file__).resolve().parents[1]
    state = build_mod.load_model(project / "03_models/CoffeeMachine.state")
    state.name = "</script><script>alert('model')</script>"
    html = generate_source(state, target="web")
    embedded = re.search(r'<script id="model-data" type="application/json">(.*?)</script>', html, re.S)
    data = json.loads(embedded.group(1))
    assert data["name"] == state.name
    assert data["initial"] == "Self Test"
    assert data["machines"] == []
    assert state.name not in html
    target = tmp_path / "coffee.html"
    result = CliRunner().invoke(main, [
        "generate", str(project / "03_models/CoffeeMachine.state"),
        "--domain", str(project / "03_models/CoffeeMachine.domain"),
        "--out", str(target), "--no-ocl",
    ])
    assert result.exit_code == 0, result.output
    assert "Espresso" in target.read_text()
    assert target.with_suffix(".py").exists()


def test_generate_all_default_outputs(tmp_path, monkeypatch):
    project = Path(__file__).resolve().parents[1]
    runner = CliRunner()
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(main, ["generate", str(project / "03_models/CoffeeMachine.state")])
    assert result.exit_code == 0, result.output
    assert Path("generated/coffee_machine.py").is_file()
    assert Path("generated/coffee_machine.html").is_file()
    assert "--target" not in runner.invoke(main, ["generate", "--help"]).output


def _one_pixel_png():
    def chunk(name, data):
        body = name + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">2I5B", 1, 1, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"\x00\xff\xff\xff"))
        + chunk(b"IEND", b"")
    )


def test_build_renders_requirement_pdf_and_diagram(tmp_path, monkeypatch):
    from core.plantuml import render as plantuml_render

    project = Path(__file__).resolve().parents[1]
    source = project / "03_models/CoffeeMachine.requirements"
    output = tmp_path / "generated"
    monkeypatch.setattr(plantuml_render, "render", lambda source, fmt: _one_pixel_png())
    result = CliRunner().invoke(main, [
        "build", str(source), "--out", str(output), "--no-ocl",
        "--no-svg", "--output", "pdf", "--output", "diagram",
    ])

    assert result.exit_code == 0, result.output
    pdf = output / "CoffeeMachine.pdf"
    assert pdf.is_file()
    assert pdf.read_bytes().startswith(b"%PDF-")
    assert b"/Subtype /Image" in pdf.read_bytes()
    assert (output / "CoffeeMachine.requirements.puml").is_file()
    assert (output / "CoffeeMachine.requirements.part-2.puml").is_file()
    assert (output / "CoffeeMachine.requirements.part-3.puml").is_file()
    assert "CoffeeMachine.pdf" in result.output
    assert "CoffeeMachine.requirements.puml" in result.output
    assert not list(output.rglob("*.svg"))


def test_build_can_select_pdf_without_standalone_diagram(tmp_path, monkeypatch):
    from core.plantuml import render as plantuml_render

    project = Path(__file__).resolve().parents[1]
    source = project / "03_models/CoffeeMachine.requirements"
    output = tmp_path / "pdf-only"
    monkeypatch.setattr(plantuml_render, "render", lambda source, fmt: _one_pixel_png())
    result = CliRunner().invoke(main, [
        "build", str(source), "--out", str(output), "--no-ocl", "--no-svg", "--output", "pdf",
    ])

    assert result.exit_code == 0, result.output
    assert (output / "CoffeeMachine.pdf").is_file()
    assert not list(output.rglob("*.puml"))


def test_build_can_select_standalone_srs_pdf(tmp_path, monkeypatch):
    from core.plantuml import render as plantuml_render

    project = Path(__file__).resolve().parents[1]
    source = project / "03_models/CoffeeMachine.requirements"
    output = tmp_path / "srs"
    def reject_plantuml(*args, **kwargs):
        pytest.fail("SRS-only builds must not require PlantUML")

    monkeypatch.setattr(plantuml_render, "render", reject_plantuml)
    monkeypatch.setattr(plantuml_render, "find_plantuml_jar", reject_plantuml)
    result = CliRunner().invoke(main, [
        "build", str(source), "--out", str(output), "--no-ocl", "--no-svg", "--output", "srs",
    ])

    assert result.exit_code == 0, result.output
    assert (output / "CoffeeMachine.srs.pdf").read_bytes().startswith(b"%PDF-")
    assert not (output / "CoffeeMachine.pdf").exists()


def test_build_can_select_interactive_state_machine_output(tmp_path):
    project = Path(__file__).resolve().parents[1]
    source = project / "03_models/CoffeeMachine.state"
    output = tmp_path / "generated"
    result = CliRunner().invoke(main, [
        "build", str(source), "--out", str(output), "--no-ocl", "--output", "web",
    ])

    assert result.exit_code == 0, result.output
    html = output / "CoffeeMachine.html"
    assert html.is_file()
    assert "temperature exceeds safety limit" in html.read_text()
    assert "AutomaticCoffeeMachine.FR-08" in html.read_text()
    assert not list(output.rglob("*.puml"))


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


def test_build_accepts_an_input_folder(tmp_path):
    project = Path(__file__).resolve().parents[1]
    input_dir = tmp_path / "models"
    input_dir.mkdir()
    source = project / "03_models/CoffeeMachine.domain"
    (input_dir / source.name).write_text(source.read_text())
    output = tmp_path / "output"

    result = CliRunner().invoke(main, [
        "build", str(input_dir), "--out", str(output), "--no-ocl", "--no-svg",
    ])

    assert result.exit_code == 0, result.output
    assert (output / "CoffeeMachine.domain.puml").is_file()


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
