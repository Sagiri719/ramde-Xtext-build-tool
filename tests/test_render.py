"""core/plantuml/render.py — external tool discovery and the render subprocess."""
from __future__ import annotations

import subprocess

import pytest

from core.plantuml import render as render_mod
from core.plantuml.render import RenderError


@pytest.fixture()
def tools(tmp_path, monkeypatch):
    d = tmp_path / "tools"
    d.mkdir()
    monkeypatch.setattr(render_mod.paths, "tools_dir", lambda: d)
    return d


def _mk(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x")
    return path


def test_find_jar_env_wins(monkeypatch, tmp_path):
    jar = _mk(tmp_path / "custom" / "p.jar")
    monkeypatch.setenv("PLANTUML_JAR", str(jar))
    assert render_mod.find_plantuml_jar() == jar


def test_find_jar_env_missing_file_is_none(monkeypatch, tmp_path):
    monkeypatch.setenv("PLANTUML_JAR", str(tmp_path / "absent.jar"))
    assert render_mod.find_plantuml_jar() is None


def test_find_jar_bundled_and_sorted(tools):
    older = _mk(tools / "plantuml-1.2020.jar")
    newer = _mk(tools / "plantuml-1.2024.jar")
    assert render_mod.find_plantuml_jar() == newer
    newer.unlink()
    assert render_mod.find_plantuml_jar() == older


def test_find_jar_none_anywhere(monkeypatch, tools):
    monkeypatch.delenv("PLANTUML_JAR", raising=False)
    assert render_mod.find_plantuml_jar() is None


def test_find_java_env_home(tools, monkeypatch):
    java = _mk(tools / "jdk" / "bin" / "java")
    monkeypatch.setenv("JAVA_HOME", str(tools / "jdk"))
    assert render_mod.find_java() == str(java)


def test_find_java_bundled_jre(tools, monkeypatch):
    monkeypatch.delenv("JAVA_HOME", raising=False)
    java = _mk(tools / "jre" / "bin" / "java")
    assert render_mod.find_java() == str(java)


def test_find_java_falls_back_to_path(tools, monkeypatch):
    monkeypatch.delenv("JAVA_HOME", raising=False)
    monkeypatch.setattr(render_mod.shutil, "which", lambda name: f"/usr/bin/{name}")
    assert render_mod.find_java() == "/usr/bin/java"


def test_find_dot_prefers_env(tools, monkeypatch, tmp_path):
    env_dot = _mk(tmp_path / "special" / "dot")
    monkeypatch.setenv("GRAPHVIZ_DOT", str(env_dot))
    _mk(tools / "graphviz" / "bin" / "dot")
    assert render_mod.find_dot() == str(env_dot)


def test_find_dot_bundled_then_path(tools, monkeypatch):
    monkeypatch.delenv("GRAPHVIZ_DOT", raising=False)
    bundled = _mk(tools / "graphviz" / "bin" / "dot")
    assert render_mod.find_dot() == str(bundled)
    bundled.unlink()
    monkeypatch.setattr(render_mod.shutil, "which", lambda name: None)
    assert render_mod.find_dot() is None


def test_render_without_jar_raises(monkeypatch):
    monkeypatch.setattr(render_mod, "find_plantuml_jar", lambda: None)
    with pytest.raises(RenderError, match="PlantUML jar not found"):
        render_mod.render("@startuml\n@enduml")


def test_render_plantuml_failure_includes_stderr(monkeypatch, tmp_path):
    monkeypatch.setattr(render_mod, "find_plantuml_jar", lambda: tmp_path / "p.jar")
    monkeypatch.setattr(render_mod, "find_java", lambda: "/java")
    monkeypatch.setattr(render_mod, "find_dot", lambda: None)

    def fake_run(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 200, stdout=b"", stderr=b"syntax error near dot")

    monkeypatch.setattr(render_mod.subprocess, "run", fake_run)
    with pytest.raises(RenderError, match="exit 200") as excinfo:
        render_mod.render("bad source")
    assert "smetana" in str(excinfo.value)  # dot mentioned + dot missing → hint appended


def test_render_success_returns_bytes(monkeypatch, tmp_path):
    monkeypatch.setattr(render_mod, "find_plantuml_jar", lambda: tmp_path / "p.jar")
    monkeypatch.setattr(render_mod, "find_java", lambda: "/java")
    monkeypatch.setattr(render_mod, "find_dot", lambda: "/dot")
    calls = {}

    def fake_run(cmd, **kw):
        calls["cmd"] = cmd
        calls["env"] = kw.get("env")
        return subprocess.CompletedProcess(cmd, 0, stdout=b"<svg/>", stderr=b"")

    monkeypatch.setattr(render_mod.subprocess, "run", fake_run)
    out = render_mod.render("src", "svg")
    assert out == b"<svg/>"
    assert "-pipe" in calls["cmd"] and "-tsvg" in calls["cmd"]
    assert calls["env"]["GRAPHVIZ_DOT"] == "/dot"  # dot path forwarded to PlantUML


def test_render_svg_decodes(monkeypatch, tmp_path):
    monkeypatch.setattr(render_mod, "find_plantuml_jar", lambda: tmp_path / "p.jar")
    monkeypatch.setattr(render_mod, "find_java", lambda: "/java")
    monkeypatch.setattr(render_mod, "find_dot", lambda: None)
    monkeypatch.setattr(
        render_mod.subprocess,
        "run",
        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, stdout=b"<svg/>", stderr=b""),
    )
    assert render_mod.render_svg("src") == "<svg/>"
