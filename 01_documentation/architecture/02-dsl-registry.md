# DSL Registry and Language Semantics

## The DSLSpec contract

```mermaid
classDiagram
    class DSLSpec {
        <<frozen dataclass>>
        +str name
        +str pattern
        +str grammar
        +str root_type
        +str description
        +Callable configure
        +PumlRenderer renderer
        +Mapping output_renderers
        +tuple default_outputs
    }
    class projdsl_spec["data/projdsl.py SPEC"]
    class ucdsl_spec["data/ucdsl.py SPEC"]
    class cmdsl_spec["data/cmdsl.py SPEC"]
    DSLSpec <|.. projdsl_spec
    DSLSpec <|.. ucdsl_spec
    DSLSpec <|.. cmdsl_spec
```

A spec contains a language's file pattern, grammar file (resolved against
the selected metamodel directory), root model type, `configure(metamodel)` hook, PlantUML
renderer, and named build output renderers. `default_outputs` selects the
formats used by `ramde build` when the user does not pass `--output`.

## Discovery

`dsl/registry.py` scans the `core.data` package and imports every module, and keeps those exporting `SPEC`. Duplicate names are rejected; the registry then maps *model root type → spec* (`dsl_for_model`), which is how `to_plantuml()` picks a renderer without ever seeing a filename.

```mermaid
flowchart LR
    A["pkgutil.iter_modules(core.data)"] --> B["import module"]
    B --> C{"exports SPEC?"}
    C -- no --> X["skip"]
    C -- yes --> D{"name already registered?"}
    D -- yes --> ERR["ValueError: duplicate DSL"]
    D -- no --> REG["DSL_REGISTRY[name] = spec"]
    style REG fill:#D4EFDF,stroke:#2C3E50
    style ERR fill:#FADBD8,stroke:#C0392B
```

## projdsl semantics

- **Object processor `prepare_requirement`**: validates nonempty EARS clauses, combines them into the requirement `description` for reports, and fills missing `status`, `priority`, `verificationMethod`, `type`, and `risk` from `REQUIREMENT_DEFAULTS`.
- **Model processor `check_model`**: validates unique, stable requirement/risk IDs and rejects refinement cycles with located `TextXSemanticError`s.

## Referencing other grammars

`UseCase.refine` references a `Requirement` that lives in a *different file and a different language* (`reference projdsl as req` in the grammar). The scope provider `QualifiedRequirementScope` resolves it:

```mermaid
sequenceDiagram
    participant T as textX parser
    participant S as QualifiedRequirementScope
    participant W as paths.workspace_files
    participant L as _load_projdsl (cached)
    T->>S: resolve UseCase.refine "AutomaticCoffeeMachine.FR-04"
    S->>W: '*.requirements' files for this model
    loop each candidate file
        S->>L: metamodel_for_language('projdsl').model_from_file()
        L-->>S: ReqModel (mtime+size cache)
        S->>S: match qname "ModelName.ChildName"
    end
    alt exactly 1 match
        S-->>T: Requirement object
    else ambiguous
        S--xT: TextXSemanticError with both file names
    else unknown
        S--xT: error + hint (qualify as "Model.Requirement")<br/>+ difflib "Did you mean" suggestions
    end
```
