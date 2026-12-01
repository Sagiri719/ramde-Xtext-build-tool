"""Python descriptor for a built-in DSL extension."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Mapping

from ..plantuml.presentation import PumlRenderer 
from .rendering import OutputRenderer


@dataclass(frozen=True)
class DSLSpec:
    name: str
    pattern: str
    grammar: str
    root_type: str
    description: str
    configure: Callable
    renderer: PumlRenderer | None
    output_renderers: Mapping[str, OutputRenderer] = field(default_factory=dict)
    default_outputs: tuple[str, ...] = ("diagram",)
    ocl: str | None = None