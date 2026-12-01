from __future__ import annotations

import sys
from pathlib import Path

import click
from textx import TextXError, language_descriptions

from . import __version__
from . import build as build_mod
from . import paths
from . import ocl
from .codegen import generate_source
from .dsl import DSL_REGISTRY
from .dsl.registry import dsl_for_model
from .languages import configure_metamodels
from .plantuml import LAYOUTS, LINK_STYLES
from .plantuml import render

OUTPUT_NAMES = tuple(sorted({
    name for spec in DSL_REGISTRY.values() for name in spec.output_renderers
}))


def _common_options(fn):
    fn = click.option(
        "--layout", type=click.Choice(LAYOUTS), default="dot", show_default=True,
        help="'smetana' is PlantUML's built-in layout engine (no Graphviz needed).",
    )(fn)
    fn = click.option(
        "--links", type=click.Choice(LINK_STYLES), default="vscode", show_default=True,
        help="'vscode': clicking a node in the SVG opens the source line in VS Code.",
    )(fn)
    fn = click.option(
        "--svg/--no-svg", default=True, show_default=True,
        help="Also render SVG (needs tools/plantuml.jar and Java).",
    )(fn)
    fn = click.option(
        "--png/--no-png", default=False, show_default=True,
        help="Also render PNG (needs tools/plantuml.jar and Java).",
    )(fn)
    fn = click.option(
        "--ocl/--no-ocl", "ocl_check", default=True, show_default=True,
        help="Fail on OCL invariant violations (skipped if the Java bridge is not built).",
    )(fn)
    fn = click.option(
        "--omit-refines/--no-omit-refines", default=False, show_default=True,
        help="Omit use-case refinement links (ucdsl only).",
    )(fn)
    fn = click.option(
        "--output", "outputs", multiple=True, type=click.Choice(OUTPUT_NAMES),
        help="Select build output(s); repeat to combine formats. Defaults are DSL-specific.",
    )(fn)
    fn = click.option(
        "-o", "--out", "out_dir", type=click.Path(file_okay=False, path_type=Path),
        help="Output folder [default: 02_documentation/generated].",
    )(fn)
    fn = click.argument(
        "inputs", nargs=-1, type=click.Path(exists=True, path_type=Path),
    )(fn)
    return fn


def _run_build(inputs, out_dir, svg, png, links, layout, ocl_check, omit_refines, outputs) -> bool:
    inputs = inputs or (paths.models_dir(),)
    out_dir = out_dir or paths.generated_dir()
    files = build_mod.discover(inputs)
    selected_outputs = tuple(dict.fromkeys(outputs)) if outputs else None
    matching_specs = [
        next((spec for spec in DSL_REGISTRY.values() if path.match(spec.pattern)), None)
        for path in files
    ]
    available_outputs = {
        output for spec in matching_specs if spec for output in spec.output_renderers
    }
    if selected_outputs and not set(selected_outputs).intersection(available_outputs):
        raise click.ClickException(
            "None of the selected output formats are supported by the selected models."
        )
    effective_outputs = [
        selected_outputs or spec.default_outputs
        for spec in matching_specs if spec is not None
    ]
    needs_pdf = any("pdf" in output_set for output_set in effective_outputs)
    needs_diagram = any("diagram" in output_set for output_set in effective_outputs)
    if (needs_pdf or (needs_diagram and (svg or png))) and render.find_plantuml_jar() is None:
        if needs_pdf:
            click.echo("warning: The full report includes requirements diagrams and requires PlantUML and Java")
        if needs_diagram and (svg or png):
            click.echo("warning: PlantUML jar not found, writing .puml only")
            svg = png = False
    if ocl_check and not ocl.available():
        click.echo("warning: OCL bridge not built, skipping OCL checks (see tools/ocl-bridge)")
    results = build_mod.build_all(
        inputs, out_dir, links=links, layout=layout, svg=svg, png=png, ocl_check=ocl_check,
        omit_refines=omit_refines, outputs=selected_outputs,
    )
    for r in results:
        if r.skipped:
            click.echo(
                f"SKIP  {r.source.name}: selected output(s) unavailable "
                f"({', '.join(r.skipped_outputs)})"
            )
            continue
        for path in r.output_paths:
            click.echo(f"OK    {r.source.name:<28} -> {path}")
        if not r.ok:
            click.echo(f"FAIL  {r.source.name}: {r.error}", err=True)
    failed = sum(not r.ok for r in results)
    skipped = sum(r.skipped for r in results)
    built = len(results) - failed - skipped
    click.echo(f"{built} built, {skipped} skipped, {failed} failed.")
    return failed == 0 and built > 0


@click.group()
@click.version_option(__version__)
@click.option(
    "--metamodel-dir", type=click.Path(exists=True, file_okay=False, path_type=Path),
    envvar=paths.ENV_METAMODELS_DIR,
    help="Directory containing the DSL .tx and .ocl files.",
)
def main(metamodel_dir):
    """RAMDE DSL tooling (textX + PlantUML)."""
    configure_metamodels(metamodel_dir)


@main.command("build")
@_common_options
def build_cmd(inputs, out_dir, svg, png, links, layout, ocl_check, omit_refines, outputs):
    """Build INPUTS with each DSL's registered output (PDF for requirements)."""
    sys.exit(
        0 if _run_build(inputs, out_dir, svg, png, links, layout, ocl_check, omit_refines, outputs)
        else 1
    )


@main.command("generate")
@click.argument("state_model", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option(
    "--domain", type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Coffee-machine domain model supplying recipes and components.",
)
@click.option(
    "-o", "--out", "output", type=click.Path(dir_okay=False, path_type=Path),
    default="generated/coffee_machine.py", show_default=True,
    help="Output basename; generates sibling .py and .html files.",
)
@click.option(
    "--ocl/--no-ocl", "ocl_check", default=True, show_default=True,
    help="Validate domain OCL invariants when the Java bridge is available.",
)
def generate_cmd(state_model, domain, output, ocl_check):
    """Generate both CLI and interactive web simulators from a state-machine model."""
    try:
        state = build_mod.load_model(state_model)
        domain_model = build_mod.load_model(domain) if domain is not None else None
        if domain_model is not None and ocl_check:
            if ocl.available():
                violations = ocl.validate(
                    domain_model, domain_model._tx_metamodel, dsl_for_model(domain_model),
                )
                if violations:
                    raise click.ClickException("\n".join(v.format(str(domain)) for v in violations))
            else:
                click.echo("warning: OCL bridge not built, skipping OCL checks")
        outputs = [
            (output.with_suffix(suffix), generate_source(state, domain_model, target=target))
            for target, suffix in [("cli", ".py"), ("web", ".html")]
        ]
        output.parent.mkdir(parents=True, exist_ok=True)
        for destination, source in outputs:
            destination.write_text(source, encoding="utf-8")
            click.echo(f"Generated {destination}")
    except (TextXError, ValueError, OSError, ocl.OclError) as exc:
        raise click.ClickException(str(exc)) from exc


@main.command("watch")
@_common_options
def watch_cmd(inputs, out_dir, svg, png, links, layout, ocl_check, omit_refines, outputs):
    """Rebuild diagrams whenever a model file changes (Ctrl-C to stop).

    Grammar changes need a restart: textX loads them once per process.
    """
    inputs = inputs or (paths.models_dir(),)

    def rebuild():
        click.echo("rebuilding...")
        _run_build(inputs, out_dir, svg, png, links, layout, ocl_check, omit_refines, outputs)

    click.echo(f"Watching {', '.join(str(i) for i in inputs)} ...")
    try:
        build_mod.watch(inputs, rebuild)
    except KeyboardInterrupt:
        click.echo("stopped.")


@main.command("check")
@click.argument("inputs", nargs=-1, type=click.Path(exists=True, path_type=Path))
@click.option("--derived", is_flag=True, help="Also print OCL-derived values.")
def check_cmd(inputs, derived):
    """Validate INPUTS against their OCL constraints (default: 03_models)."""
    failed = 0
    for source in build_mod.discover(inputs or (paths.models_dir(),)):
        try:
            model = build_mod.load_model(source)
            spec = dsl_for_model(model)
            if not spec.ocl:
                continue
            report = ocl.analyze(model, model._tx_metamodel, spec)
        except (TextXError, OSError, ValueError, ocl.OclError) as exc:
            click.echo(f"ERROR {source.name}: {exc}", err=True)
            failed += 1
            continue
        for v in report.violations:
            click.echo(v.format(str(source)), err=True)
        failed += bool(report.violations)
        if not report.violations:
            click.echo(f"OK    {source.name}")
        if derived:
            for d in report.derived:
                click.echo(f"  {source.name}:{d.line}: {d.cls}.{d.name} = {d.value}")
    sys.exit(1 if failed else 0)


@main.command("clean")
def clean_cmd():
    """Clean up generated files"""
    out_dir = paths.generated_dir()
    if out_dir.exists():
        for f in out_dir.iterdir():
            f.unlink()
        click.echo(f"Cleaned up {out_dir}")
    else:
        click.echo(f"No generated files found in {out_dir}")


@main.command("health")
def health_cmd():
    """Report registered languages and the external tools PlantUML needs."""
    ok = True

    def line(label, value, required=True):
        nonlocal ok
        found = bool(value)
        if required and not found:
            ok = False
        click.echo(f"{label:<14}{value if found else 'NOT FOUND'}")

    click.echo(f"project root  {paths.project_root()}")
    langs = [name for name in DSL_REGISTRY if name in language_descriptions()]
    line("languages", ", ".join(langs) if len(langs) == len(DSL_REGISTRY) else "", required=True)
    if len(langs) != len(DSL_REGISTRY):
        click.echo("              -> run: pip install -e .")
    line("plantuml jar", render.find_plantuml_jar())
    line("java", render.find_java())
    line("ocl bridge", ocl.bridge.find_bridge_jar(), required=False)
    if not ocl.bridge.find_bridge_jar():
        click.echo("              (optional: run 'mvn package' in tools/ocl-bridge to enable OCL checks)")
    line("graphviz dot", render.find_dot(), required=False)
    if not render.find_dot():
        click.echo("              (only needed for --layout dot; use --layout smetana without it)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    try:
        main()
    except TextXError as exc:
        click.echo(f"ERROR: {exc}", err=True)
        sys.exit(1)
