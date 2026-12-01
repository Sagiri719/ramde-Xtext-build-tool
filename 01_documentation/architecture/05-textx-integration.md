# textX Integration

textX discovers languages and generators through `importlib` entry points declared in `pyproject.toml`, which is why the project must be installed with `pip install -e .` before `textx check` / `ramde health` see anything.

## Registration topology

```mermaid
flowchart TD
    subgraph toml["pyproject.toml entry points"]
        L["textx_languages<br/>projdsl = core.languages:projdsl<br/>ucdsl = core.languages:ucdsl"]
        G["textx_generators<br/>projdsl_plantuml / ucdsl_plantuml<br/>projdsl_svg / ucdsl_svg"]
    end
    subgraph langs["core/languages.py"]
        LF["_language_entry_point(spec)<br/>@language(name, pattern)"]
    end
    subgraph gens["core/generators.py"]
        GF["_generator_entry_point(spec, target)<br/>@generator(name, target)"]
        GP["GeneratorParam links / layout"]
    end
    subgraph reg["DSL_REGISTRY"]
        S1["projdsl DSLSpec"]
        S2["ucdsl DSLSpec"]
    end
    L --> LF
    G --> GF
    LF --> reg
    GF --> reg
    GF --> B["core/build.py write_diagram"]
    LF --> MM["metamodel_from_file(..., autokwd=True)<br/>+ spec.configure(metamodel)"]
    style toml fill:#FCF3CF,stroke:#2C3E50
    style reg fill:#D4EFDF,stroke:#2C3E50
```

## Language factory

```mermaid
flowchart LR
    A["textx check model.usecase"] --> B["textX resolves language by file pattern"]
    B --> C["metamodel_factory()"]
    C --> D["metamodel_from_file(selected directory/usecase.tx, autokwd=True)"]
    D --> E["spec.configure(metamodel)<br/>scope providers + processors"]
    E --> F["model_from_file → semantic validation runs"]
    style C fill:#D6EAF8,stroke:#2C3E50
```

`autokwd=True` makes keyword matching whole-word, so the enum literal `LOW`
cannot match `LOWER`. Set `RAMDE_METAMODELS_DIR` for `textx` commands, or pass
`--metamodel-dir` before the `ramde` subcommand.

## Generator targets

`textx generate model.usecase --target plantuml` (or `svg`):

```mermaid
sequenceDiagram
    participant U
    participant T as textX
    participant G as generators._run
    participant B as build.write_diagram
    U->>T: textx generate 03_models/x.usecase --target svg --links vscode -o out/
    T->>G: generate(metamodel, model, output_path, overwrite, links, layout)
    G->>G: out_dir = output_path or paths.generated_dir()
    G->>G: target exists and not overwrite? → "Not overwriting", return
    G->>B: write_diagram(model, base, links, layout, puml/svg)
    B-->>G: paths
    G-->>U: "-- Generated <target>"
```

Behavioural differences from `ramde build`: output defaults to `01_documentation/generated/` (not next to the model), refuses to overwrite unless `--overwrite`, wraps renderer failures into `TextXError`, and emits only the requested format.
