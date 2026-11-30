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

## End-to-end data flow

```mermaid
flowchart LR
    M["ReqModel / UCModel object"] --> R["renderer.render(model, Links, layout)"]
    R --> H["header(layout) + skinparams"]
    R --> L["labels with optional [[vscode links]]"]
    R --> S["alias-safe identifiers via sanitize()"]
    H & L & S --> P["single .puml string"]
    P -->|write_diagram| F1["<base>.puml"]
    P -->|render_svg / render png| F2["<base>.svg / .png"]
```
