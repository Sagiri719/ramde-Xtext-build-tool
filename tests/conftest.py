"""Shared fixtures for the RAMDE core test-suite.

Only core functionality is covered here: paths, discovery, build plumbing,
PlantUML helpers, tool discovery and the CLI. No ``03_models/`` content is
required; every test builds its own temporary workspace.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Make the package importable when tests run from a source checkout without
# an editable install (harmless when it is installed).
SRC = Path(__file__).resolve().parents[1] / "src"
if SRC.is_dir() and str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


@pytest.fixture()
def workspace(tmp_path):
    """A temporary project layout: 02_metamodels/, 03_models/ (with nesting)."""
    (tmp_path / "02_metamodels").mkdir()
    models = tmp_path / "03_models"
    (models / "nested").mkdir(parents=True)
    return tmp_path
