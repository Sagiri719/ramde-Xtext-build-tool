# PlantUML Backend

## Rendering pipeline

```mermaid
sequenceDiagram
    participant B as build.py / generators.py
    participant R as render.py
    participant S as subprocess
    B->>R: render(plantuml_source, "svg", timeout=120)
    R->>R: find_plantuml_jar() → None? RenderError
    R->>R: find_java() → None? RenderError
    R->>R: find_dot() → set GRAPHVIZ_DOT in env copy
    R->>S: java -Djava.awt.headless=true -jar jar -pipe -tsvg -charset UTF-8
    S-->>R: bytes (stdout)
    alt exit != 0
        R--xB: RenderError with stderr
    else timeout
        R--xB: RenderError("timed out after 120s")
    else ok
        R-->>B: svg / png bytes
    end
```
