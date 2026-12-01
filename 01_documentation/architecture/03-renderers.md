# PlantUML presentation

## Shared aesthetics

`plantuml/common.py` defines the house style every renderer reuses, ported
from the original Eclipse generator:

| Element | Value |
|---------|-------|
| Shadows | off (`skinparam shadowing false`) |
| Font | Segoe UI / Arial, rounded corners (8) |
| Arrows | `#2C3E50`, thickness 1.5, `left to right direction` |
| No Graphviz | `!pragma layout smetana` when `--layout smetana` |
| Status fills | APPROVED `#D4EFDF` · REVIEW `#FCF3CF` · DRAFT `#D6EAF8` · REJECTED `#FADBD8` |
| Priority borders | HIGH `#E67E22` · CRITICAL `#C0392B` (3px, via stereotype skinparams) |
| Risk fill / unmitigated | `#FADBD8` + red border stereotype `<<Unmitigated Risk>>` |

## Node links back to source

```mermaid
flowchart LR
    subgraph Links["class Links"]
        N["style 'none'<br/>plain labels"]
        V["style 'vscode'<br/>[[vscode://file/abs/path:line:col label]]"]
    end
    M["get_location(obj)<br/>from textX"] --> V
    V --> S["clicking an SVG node<br/>opens the source line in VS Code"]
    style Links fill:#F4F6F7,stroke:#2C3E50
```

`Links.url()` returns `None` for models parsed from a string (nothing to jump to), which is why `--links none` is the default for `textx generate` output but `vscode` for `ramde build`.

## Build output dispatch

`ramde build` selects output renderers through each `DSLSpec`. Requirements
models default to the report PDF, a standalone SRS PDF, and the requirements
diagram. The SRS uses a cover and contents page, requirement and risk tables,
and coverage summaries. Requirements diagrams use class-style
nodes and refinement links. State machines can also select the `web` renderer
for an interactive HTML view.

Both PDFs use ReportLab. The standalone SRS has no diagrams or PlantUML
dependency; the full report lists and embeds the requirements and related
use-case and domain-model diagrams (but not state-machine diagrams).
Same-named sibling models provide textual traceability and coverage information.
Large requirement/risk graphs are partitioned by their expanded content size
(a target of 180 wrapped detail lines per view). Once the number of views is
known, content is balanced between them instead of filling each view to a hard
limit and leaving a small last view. Individual nodes stay intact, and there is
no cap on the number of views. Each local node retains
its full description and properties; cross-view edges end at plain
`ID ... (diagram N)` labels, not additional boxes. Every refinement and
mitigation relation is preserved. Standalone diagram output
writes the same views as PlantUML source and optional SVG/PNG, using the original
basename for view 1 and `.part-N` suffixes for additional views.
Requirements refinement ranks run top-to-bottom, spreading sibling nodes
horizontally rather than stacking them into a tall column.
Obsolete numbered diagram files are removed after a successful rebuild when
fewer views are needed.

## End-to-end data flow

```mermaid
flowchart LR
    M["ReqModel / UCModel object"] --> R["renderer.render(model, Links, layout)"]
    R --> H["header(layout) + skinparams"]
    R --> L["labels with optional [[vscode links]]"]
    R --> S["alias-safe identifiers via sanitize()"]
    H & L & S --> P["single .puml string"]
    P -->|diagram output| F1["<base>.puml / .svg / .png"]
    M -->|full report| F2["<base>.pdf with requirements views"]
    M -->|standalone SRS| F3["<base>.srs.pdf without diagrams"]
```
