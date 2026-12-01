"""File outputs for the registered PlantUML model renderers."""
from __future__ import annotations

from pathlib import Path

from ..dsl.rendering import RenderRequest
from . import to_plantuml
from .common import Links
from .render import render, render_svg


def write_diagram(
    model,
    target_base: Path,
    *,
    links: str = "none",
    layout: str = "dot",
    puml: bool = True,
    svg: bool = False,
    png: bool = False,
    omit_refines: bool = False,
) -> tuple[Path | None, Path | None, Path | None]:
    """Write requested PlantUML source and image outputs for a model."""
    source = to_plantuml(model, Links(links), layout, omit_refines=omit_refines)
    return write_plantuml(source, target_base, puml=puml, svg=svg, png=png)


def write_plantuml(
    source: str, target_base: Path, *,
    puml: bool = True, svg: bool = False, png: bool = False,
) -> tuple[Path | None, Path | None, Path | None]:
    """Write an already prepared diagram in the requested formats."""
    target_base.parent.mkdir(parents=True, exist_ok=True)
    puml_path = Path(f"{target_base}.puml") if puml else None
    if puml_path:
        puml_path.write_text(source, encoding="utf-8")
    svg_path = Path(f"{target_base}.svg") if svg else None
    if svg_path:
        svg_path.write_text(render_svg(source), encoding="utf-8")
    png_path = Path(f"{target_base}.png") if png else None
    if png_path:
        png_path.write_bytes(render(source, "png"))
    return puml_path, svg_path, png_path


class PlantUMLDiagramRenderer:
    def render(self, model: object, request: RenderRequest) -> tuple[Path, ...]:
        paths = write_diagram(
            model,
            request.target_base,
            links=request.links,
            layout=request.layout,
            svg=request.svg,
            png=request.png,
            omit_refines=request.omit_refines,
        )
        return tuple(path for path in paths if path is not None)
