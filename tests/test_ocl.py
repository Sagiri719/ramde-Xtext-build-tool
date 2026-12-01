"""OCL constraint selection for the CLI."""
from __future__ import annotations

import shutil

import pytest
from click.testing import CliRunner

from core import paths
from core.ocl import bridge


@pytest.mark.skipif(
    bridge.find_bridge_jar() is None or bridge.render.find_java() is None,
    reason="OCL bridge jar or Java not available",
)
def test_cli_checks_constraints_from_selected_directory(tmp_path):
    from core.cli import main
    from core.languages import configure_metamodels

    original = paths.metamodels_dir()
    alternate = tmp_path / "metamodels"
    shutil.copytree(original, alternate)
    constraints = alternate / "requirements.ocl"
    constraints.write_text(constraints.read_text().replace(
        "self.status = 'APPROVED' implies self.author <> ''",
        "false",
    ))
    source = paths.models_dir() / "Example.requirements"
    runner = CliRunner()
    try:
        result = runner.invoke(main, ["--metamodel-dir", str(original), "check", str(source)])
        assert result.exit_code == 0, result.output
        result = runner.invoke(main, ["--metamodel-dir", str(alternate), "check", str(source)])
        assert result.exit_code != 0
        assert "Requirement violates OCL invariant ApprovedRequiresAuthor" in result.output
        constraints.unlink()
        result = runner.invoke(main, ["--metamodel-dir", str(alternate), "check", str(source)])
        assert result.exit_code != 0
        assert "OCL file not found:" in result.output
    finally:
        configure_metamodels(None)
