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
    }
    class projdsl_spec["data/projdsl.py SPEC"]
    class ucdsl_spec["data/ucdsl.py SPEC"]
    class cmdsl_spec["data/cmdsl.py SPEC"]
    DSLSpec <|.. projdsl_spec
    DSLSpec <|.. ucdsl_spec
    DSLSpec <|.. cmdsl_spec
```

A spec is everything textX needs to know about a language, in one object: file pattern, grammar file (resolved against `02_metamodels/`), root model type, a `configure(metamodel)` hook for semantics, and the renderer used by both front ends.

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

- **Object processor `apply_requirement_defaults`**: fills `status`, `priority`, `verificationMethod`, `type`, `risk` with `REQUIREMENT_DEFAULTS` when the attribute is absent the model means "default", not `None`.
- **Model processor `check_model`**: rejects duplicate requirement and risk names inside one `ReqModel` with a located `TextXSemanticError`.

## Referencing other grammars

`UseCase.refine` references a `Requirement` that lives in a *different file and a different language* (`reference projdsl as req` in the grammar). The scope provider `QualifiedRequirementScope` resolves it:

```mermaid
sequenceDiagram
    participant T as textX parser
    participant S as QualifiedRequirementScope
    participant W as paths.workspace_files
    participant L as _load_projdsl (cached)
    T->>S: resolve UseCase.refine "AutomaticCoffeeMachine.FR-04"
    S->>W: '*.projdsl' files for this model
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
