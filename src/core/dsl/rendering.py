"""Contracts for model-specific build outputs."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class RenderRequest:
    source: Path
    target_base: Path
    links: str
    layout: str
    svg: bool
    png: bool
    omit_refines: bool
    related_models: tuple[tuple[Path, object], ...] = ()
    related_errors: tuple[tuple[Path, str], ...] = ()


class OutputRenderer(Protocol):
    def render(self, model: object, request: RenderRequest) -> tuple[Path, ...]:
        """Render a model and return the files created."""
