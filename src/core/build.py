"""Build models using their registered outputs: PDFs for requirements, diagrams otherwise."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from textx import TextXError, metamodel_for_file

from . import ocl
from .documents import DocumentBuildError
from .dsl import DSL_REGISTRY
from .dsl.rendering import RenderRequest
from .dsl.spec import DSLSpec
from .plantuml import RenderError
from .plantuml.output import write_diagram

MODEL_PATTERNS = tuple(spec.pattern for spec in DSL_REGISTRY.values())


@dataclass
class Result:
    source: Path
    puml: Path | None = None
    svg: Path | None = None
    png: Path | None = None
    pdf: Path | None = None
    error: str | None = None
    skipped: bool = False
    output_paths: list[Path] = field(default_factory=list)
    skipped_outputs: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.error is None


def load_model(path: str | Path):
    """Parse a model with whichever registered language matches its extension."""
    return metamodel_for_file(str(path)).model_from_file(str(path))


def discover(inputs: Iterable[str | Path]) -> list[Path]:
    """Expand files and folders (recursively) into a sorted list of model files."""
    found: set[Path] = set()
    for item in inputs:
        item = Path(item)
        if item.is_dir():
            for pattern in MODEL_PATTERNS:
                found.update(p.resolve() for p in item.rglob(pattern))
        elif item.is_file():
            found.add(item.resolve())
        else:
            raise FileNotFoundError(item)
    return sorted(found)


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return path


def build_file(
    path: Path, out_dir: Path, base_dir: Path, *,
    links: str, layout: str, svg: bool, png: bool = False, ocl_check: bool = True,
    omit_refines: bool = False, outputs: tuple[str, ...] | None = None,
    model=None, related_models=(), related_errors=(),
) -> Result:
    """Build one model. Errors are captured in the result so one bad file doesn't stop the rest."""
    result = Result(source=path)
    try:
        try:
            rel_parent = path.parent.relative_to(base_dir)
        except ValueError:
            rel_parent = Path()
        base = out_dir / rel_parent / path.name  # e.g. smarthome.usecase -> smarthome.usecase.svg
        if model is None:
            model = load_model(path)
        spec: DSLSpec | None = next(
            (s for s in DSL_REGISTRY.values() if s.root_type == type(model).__name__), None
        )
        if spec is None:
            raise ValueError(f"No registered DSL for model type {type(model).__name__!r}")
        if ocl_check and spec and spec.ocl and ocl.available():
            violations = ocl.validate(model, model._tx_metamodel, spec)
            if violations:
                result.error = "\n".join(v.format(str(path)) for v in violations)
                return result
        selected = outputs or spec.default_outputs
        supported = [name for name in selected if name in spec.output_renderers]
        result.skipped_outputs = [name for name in selected if name not in spec.output_renderers]
        if not supported:
            result.skipped = True
            result.output_paths = []
            return result

        related = tuple(related_models) or ((path, model),)
        request = RenderRequest(
            source=path,
            target_base=base,
            links=links,
            layout=layout,
            svg=svg,
            png=png,
            omit_refines=omit_refines,
            related_models=related,
            related_errors=tuple(related_errors),
        )
        result.output_paths = []
        failures = []
        for name in supported:
            try:
                written = spec.output_renderers[name].render(model, request)
            except (TextXError, RenderError, DocumentBuildError, ocl.OclError, OSError, ValueError) as exc:
                failures.append(f"{name}: {exc}")
                continue
            result.output_paths.extend(written)
        result.puml = next((p for p in result.output_paths if p.suffix == ".puml"), None)
        result.svg = next((p for p in result.output_paths if p.suffix == ".svg"), None)
        result.png = next((p for p in result.output_paths if p.suffix == ".png"), None)
        result.pdf = next((p for p in result.output_paths if p.suffix == ".pdf"), None)
        if failures:
            result.error = "\n".join(failures)
    except (TextXError, RenderError, ocl.OclError, OSError, ValueError) as exc:
        result.error = str(exc)
    return result


def build_all(
    inputs: Iterable[str | Path],
    out_dir: Path,
    *,
    links: str = "vscode",
    layout: str = "dot",
    svg: bool = True,
    png: bool = False,
    ocl_check: bool = True,
    omit_refines: bool = False,
    outputs: Iterable[str] | None = None,
) -> list[Result]:
    inputs = [Path(i) for i in inputs]
    files = discover(inputs)
    dirs = [i.resolve() for i in inputs if i.is_dir()]
    selected_outputs = tuple(dict.fromkeys(outputs)) if outputs else None

    related_files = set(files)
    if selected_outputs is None or {"pdf", "srs"}.intersection(selected_outputs):
        pdf_specs = [
            spec for spec in DSL_REGISTRY.values()
            if {"pdf", "srs"}.intersection(spec.output_renderers)
        ]
        for source in files:
            if not any(source.match(spec.pattern) for spec in pdf_specs):
                continue
            for spec in DSL_REGISTRY.values():
                extension = Path(spec.pattern.replace("*", "x")).suffix
                sibling = source.with_suffix(extension)
                if sibling.is_file():
                    related_files.add(sibling.resolve())

    loaded_models = {}
    load_errors = {}
    for source in sorted(related_files):
        try:
            loaded_models[source] = load_model(source)
        except (TextXError, OSError, ValueError) as exc:
            load_errors[source] = str(exc)

    results = []
    for file in files:
        base_dir = next((d for d in dirs if d in file.parents), file.parent)
        model = loaded_models.get(file)
        if model is None:
            results.append(Result(source=file, error=load_errors.get(file, "Unable to load model")))
            continue
        siblings = tuple(
            (path, related_model)
            for path, related_model in loaded_models.items()
            if path.parent == file.parent and path.stem == file.stem
        )
        sibling_errors = tuple(
            (path, error)
            for path, error in load_errors.items()
            if path.parent == file.parent and path.stem == file.stem
        )
        results.append(build_file(
            file, out_dir, base_dir, links=links, layout=layout, svg=svg, png=png,
            ocl_check=ocl_check, omit_refines=omit_refines, outputs=selected_outputs,
            model=model, related_models=siblings, related_errors=sibling_errors,
        ))
    return results


def watch(inputs: Iterable[str | Path], rebuild: Callable[[], None], *, interval: float = 1.0) -> None:
    """Poll the model files and call ``rebuild`` once at start and again after every change."""
    inputs = list(inputs)

    def snapshot() -> dict[Path, int]:
        return {f: f.stat().st_mtime_ns for f in discover(inputs) if f.exists()}

    last = snapshot()
    rebuild()
    while True:
        time.sleep(interval)
        current = snapshot()
        if current != last:
            last = current
            rebuild()
