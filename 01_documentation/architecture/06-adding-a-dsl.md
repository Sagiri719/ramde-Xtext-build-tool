# How to Add a DSL

## 1. Grammar: `state.tx` in the selected metamodel directory

Follow the existing style: root rule with name, optional keyword-led sections, `EString: STRING | ID;`, and the same two comment rules. Keep references to other languages qualified (`reference projdsl as req`) exactly like `usecase.tx` does.

## 2. Spec module: `src/core/data/smdsl.py`

Export one `SPEC = DSLSpec(...)`. Everything optional except the fields:

```python
SPEC = DSLSpec(
    name="smdsl",
    pattern="*.state",
    grammar="state.tx",
    root_type="StateMachineModel",
    description="State machine DSL.",
    configure=configure,          # may be a no-op
    renderer=StateMachinesPumlRenderer(),
    output_renderers={"diagram": PlantUMLDiagramRenderer()},
    default_outputs=("diagram",),
    ocl="state.ocl",              # optional, see 07-ocl-bridge.md
)
```

`renderer` supplies PlantUML source to textX generators. `output_renderers`
registers outputs for `ramde build`; `default_outputs` controls what runs when
`--output` is omitted. Add a renderer such as `RequirementsPDFRenderer` when a
DSL has a document-specific output.

Put semantics in `configure(metamodel)` following the established patterns.

For value and cross-object rules, prefer OCL: add `state.ocl` alongside the grammar (package `smdsl`) and set `ocl="state.ocl"`. Keep name uniqueness and reference scoping in Python. See `07-ocl-bridge.md`.

## 3. Renderer: `src/core/data/presentation/statemachines.py`

Subclass `PumlRenderer` for the textX PlantUML generator. Contract and conventions:

- `render(model, links=None, layout="dot") -> str` returning full PlantUML source including `@enduml`.
- Start from `header(layout)`; keep the shared palette (see `04-renderers.md`) so all diagrams look like one family.
- Use `links.label(obj, text)` for every user-visible label so `--links vscode` works for free.
- Sanitize aliases with `common.sanitize()`; never interpolate raw model text without `escape()` / `quote_text()`.
- Flag domain-level completeness violations on the diagram itself (the `<<no actor>>` / `<<no requirement>>` pattern) instead of only in validators.

## 4. Entry points: `pyproject.toml`

The registry loop manufactures the Python functions, but textX discovers
them via packaging metadata, so add (then `pip install -e .` again):

```toml
[project.entry-points.textx_languages]
smdsl = "core.languages:smdsl"

[project.entry-points.textx_generators]
smdsl_plantuml = "core.generators:smdsl_plantuml"
smdsl_svg = "core.generators:smdsl_svg"
```

## 5. Model and verify

Add `03_models/CoffeeMachine.state`, then:

```sh
textx check 03_models/CoffeeMachine.state
ramde build      # Writes the registered default output(s)
```

If a diagram looks wrong, regenerate just the `.puml` with `ramde build --no-svg` and iterate on the renderer
