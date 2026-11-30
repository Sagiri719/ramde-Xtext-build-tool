# Use-Case Metamodel

## Metamodel

```mermaid
classDiagram
    class UCModel {
        name: String
    }
    class UseCase {
        name: String
        description: String
        trigger: String
        preconditions: String[*]
        mainScenario: String[*]
        extensions: String[*]
        minimalGuarantee: String[*]
        successGuarantee: String[*]
    }
    class Actor {
        name: String
    }
    class Requirement
    UCModel "1" o-- "0..*" UseCase : contains
    UCModel "1" o-- "0..*" Actor : actor
    Actor "0..*" --> "0..*" UseCase : acts
    UseCase "0..*" --> "0..1" Requirement : refine
```

## Constraints

- Use-case names are unique within a `UCModel`; actor names are independently unique within that model.
- Every use case must have a non-empty description and at least one main-scenario step.
- Main-scenario steps must be unique within their use case.
- Every actor must act in at least one use case, and an actor cannot list the same use case more than once.