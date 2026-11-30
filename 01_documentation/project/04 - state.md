# State-Machine DSL

The `smdsl` language describes a finite set of named states, one initial state, and directed transitions between states. A transition can carry a text label for an event, condition, or requirement reference. Models use the `.smdsl` extension and `ramde build` renders them as PlantUML state diagrams.

## Metamodel

```mermaid
classDiagram
    class StateMachineModel {
        name: String
        initial: State
    }
    class State {
        name: String
    }
    class Transition {
        source: State
        target: State
        label: String [0..1]
    }
    StateMachineModel "1" o-- "1..*" State : states
    StateMachineModel "1" o-- "0..*" Transition : transitions
    StateMachineModel "1" --> "1" State : initial
    Transition "0..*" --> "1" State : source
    Transition "0..*" --> "1" State : target
```

## Validation and Scope

- The initial state and both ends of each transition must resolve to declared states.
- State names must be distinct so references resolve unambiguously.
- A model must declare at least one state and exactly one initial state.
- The transition list is optional, and transition labels are optional.
- The language does not currently enforce reachability, terminal states, guards, actions, or transition-specific semantics. Conditions and requirement IDs can be recorded in labels as plain text.
