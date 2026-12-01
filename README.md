# RAMDE in python!

Current models available:

- `projdsl` for requirements, risks, and requirement relationships (`.projdsl`)
- `ucdsl` for use cases and actors, including use-case refinements (`.ucdsl`)
- `smdsl` for state-machine states and labeled transitions (`.smdsl`)
- `cmdsl` for coffee-machine parts and their direct relationships: flow, monitoring, protection, access, recipe selection, brewing, and cleaning (`.cmdsl`)

The [coffee-machine domain model](01_documentation/project/04%20-%20domain.md)
documents the concrete concepts and associations. Machines scope their parts;
diagrams connect those parts to each other rather than linking every element
to a single machine node.

## Requirements

- Python
- ReportLab (installed with the project; used to generate requirements PDFs)
- Java
- PlantUML, jar should be included in `tools/plantuml*.jar` (only needed for diagrams)
- Graphviz `dot` for the default `dot` layout; alternatively, use the built-in `smetana` layout without Graphviz
- Optional, for OCL checks: a JDK and Maven to build `tools/ocl-bridge` (see [OCL Constraints](#ocl-constraints))

PlantUML source (`.puml`) can be generated without Java or Graphviz by disabling SVG output.

## Install

From the project root, create and activate a virtual environment, then install the project in editable mode:

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
```

```sh
ramde health
```

The `health` command reports registered languages and the Java, PlantUML, and Graphviz tools it can find. Graphviz is optional if you select `smetana`.

## Generate Diagrams

Build every model found recursively under `03_models/`:

```sh
ramde build
```

By default, generated files go to `01_documentation/generated/`. For example, a model named `sample_smarthome.ucdsl` produces `sample_smarthome.ucdsl.puml` and `sample_smarthome.ucdsl.svg`. You can also pass model files or folders and choose another output folder:

```sh
ramde build 03_models/sample_smarthome.projdsl 03_models/sample_smarthome.ucdsl
ramde build 03_models --out build/diagrams
```

For `.projdsl`, `ramde build` defaults to the current requirements report, a
standalone SRS PDF, and a requirements diagram. Select outputs independently
with repeatable `--output` options:

```sh
ramde build 03_models/CoffeeMachine.projdsl --output pdf
ramde build 03_models/CoffeeMachine.projdsl --output srs
ramde build 03_models/CoffeeMachine.projdsl --output srs --output diagram
```


Useful options:

```sh
ramde build --help
ramde build --layout smetana
ramde build --no-svg
ramde build --png
ramde build --links none
```

To rebuild after model edits, run:

```sh
ramde watch
```

Watch accepts the same input and output options as `build`. Press Ctrl+C to stop it. Grammar changes in `03_metamodels/` require restarting the watcher.

## Code Generation

Code generation uses Jinja templates to transform the coffee-machine state and domain models into both a standalone Python CLI simulator and an interactive HTML visualization. See [Code generation](01_documentation/architecture/08-code-generation.md).

```sh
ramde generate 03_models/CoffeeMachine.smdsl --domain 03_models/CoffeeMachine.cmdsl
python3 generated/coffee_machine.py
```

Browser interface: [generated/coffee_machine.html](generated/coffee_machine.html).

## textX Commands

The grammars and generators are registered when the project is installed.
Use `ramde build` for each DSL's configured output (PDF for requirements).
textX can validate models and generate explicit PlantUML output for diagram
models:

```sh
textx check 03_models/sample_smarthome.projdsl
textx check 03_models/sample_smarthome.ucdsl
textx check 03_models/CoffeeMachine.cmdsl
ramde build 03_models/CoffeeMachine.cmdsl
textx generate 03_models/sample_smarthome.ucdsl --target plantuml
textx generate 03_models/sample_smarthome.ucdsl --target svg --links vscode -o out/
```

After pulling changes that add a language, rerun `python3 -m pip install -e .`
inside the virtual environment to refresh textX's language and generator metadata.

`textx check` only validates syntax, references and the Python checks. OCL invariants are enforced by `ramde check` and `ramde build`.

## Adding a DSL

The registry automatically discovers Python modules in `src/core/data/` that export a `SPEC`. To add a built-in DSL:

1. Add its grammar under `02_metamodels/`.
2. Add `src/core/data/<name>.py` with its `DSLSpec`, metamodel configuration, validation, and any reference scoping.
3. Add its PlantUML renderer under `src/core/data/presentation/` and register build outputs in `output_renderers`; set `default_outputs` to choose what `ramde build` emits by default.
4. Optionally add `02_metamodels/<name>.ocl` and set `ocl="<name>.ocl"` in the spec to enforce OCL invariants and derived values.
5. Add the language and generator entry points in `pyproject.toml`. textX requires these packaging entries so its CLI can discover each language and target.

## OCL Constraints

Each DSL can have an OCL file next to its grammar (`02_metamodels/<name>.ocl`, referenced by `DSLSpec.ocl`). It holds invariants (`inv`) and derived values (`def`). The metamodel is derived from the textX grammar and handed to a small Java bridge (Eclipse OCL) at run time, so no `.ecore` is needed.

Build the bridge once (needs a JDK and Maven):

```sh
(cd tools/ocl-bridge && mvn -q package)
```

```sh
ramde check                 # validate every model against its OCL invariants
ramde check --derived       # also print derived values
ramde build --no-ocl        # build outputs without the OCL stage
```

`ramde build` runs the OCL stage automatically when the bridge jar exists, and reports violations as `file:line:col`.

See [OCL bridge documentation](01_documentation/architecture/07-ocl-bridge.md) for the design, constraint catalogue and limitations.

## Tests

Run tests with the development dependency installed:

```sh
python3 -m pytest
```