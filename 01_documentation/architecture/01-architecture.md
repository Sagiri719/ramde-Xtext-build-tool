# Architecture

## Layered view

```mermaid
flowchart LR
    subgraph L1["1 · Front ends"]
        A1["ramde CLI<br/>core/cli.py"]
        A2["textX CLI<br/>textx check / generate"]
    end
    subgraph L2["2 · Build orchestration"]
        B["core/build.py<br/>discover · load · write_diagram · watch"]
        P["core/paths.py<br/>project root · workspace scoping"]
    end
    subgraph L3["3 · DSL registry"]
        C1["dsl/spec.py<br/>DSLSpec"]
        C2["dsl/registry.py<br/>package discovery"]
    end
    subgraph L4["4 · Language semantics"]
        D1["data/projdsl.py<br/>defaults + validation"]
        D2["data/ucdsl.py<br/>scope providers + validation"]
        D3["data/cmdsl.py<br/>local connections + domain constraints"]
    end
    subgraph L5["5 · Presentation"]
        E1["data/presentation/requirements.py"]
        E2["data/presentation/usecases.py"]
        E4["data/presentation/coffeemachines.py"]
        E3["plantuml/common.py<br/>header, Links, sanitize"]
    end
    subgraph L6["6 · External rendering"]
        F["plantuml/render.py<br/>jar / java / dot discovery, subprocess"]
        G["ocl/bridge.py → tools/ocl-bridge<br/>OCL invariants and derived values (07-ocl-bridge.md)"]
    end
    A1 --> B
    A2 --> L4
    B --> P
    B --> C2
    C2 --> C1
    C1 --> D1 & D2 & D3
    C1 --> E1 & E2 & E4
    E1 & E2 & E4 --> E3
    B --> F
    B --> G
    A1 --> G
    style L1 fill:#D6EAF8,stroke:#2C3E50
    style L2 fill:#D4EFDF,stroke:#2C3E50
    style L3 fill:#FCF3CF,stroke:#2C3E50
    style L4 fill:#FADBD8,stroke:#2C3E50
    style L5 fill:#EAECEE,stroke:#2C3E50
    style L6 fill:#FDFEFE,stroke:#2C3E50
```