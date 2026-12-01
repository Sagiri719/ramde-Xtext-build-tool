# Code Generation: Coffee-Machine Simulators

## Approach

```mermaid
flowchart LR
    SM[CoffeeMachine.state] --> TX[textX model loading]
    CM[CoffeeMachine.domain] --> TX
    TX --> V[Python validation and optional OCL]
    V --> DATA[Serializable model projection]
    DATA --> J[Jinja simulator.py.j2]
    J --> PY[generated/coffee_machine.py]
    PY --> CLI[Standalone CLI]
    DATA --> H[Jinja visualizer.html.j2]
    H --> HTML[generated/coffee_machine.html]
    HTML --> WEB[Interactive browser visualization]
```

## Source Models

The [state model](../../03_models/CoffeeMachine.state) defines self-test,
beverage selection, resource checks, grinding, heating, brewing, dispensing,
cleaning, cancellation, and fault recovery

![Coffee-machine state model](../generated/codegen/CoffeeMachine.state.svg)

The [domain model](../../03_models/CoffeeMachine.domain) supplies the machine name,
component names and types, recipes, and settings.

![Coffee-machine domain model](../generated/codegen/CoffeeMachine.domain.svg)

## Metamodel

The following diagram is a focused projection of the
[state grammar](../../02_metamodels/state.tx) and
[domain grammar](../../02_metamodels/domain.tx), with representative invariants from
[the domain OCL file](../../02_metamodels/domain.ocl)

![Generation metamodel and constraint examples](../generated/codegen/metamodel.svg)

Before generating with a domain model, `ramde generate` invokes the existing OCL

## Run and Regenerate

```sh
ramde generate 03_models/CoffeeMachine.state --domain 03_models/CoffeeMachine.domain
python3 generated/coffee_machine.py
```

Example commands inside the simulator:

```text
recipes
recipe Espresso
1
1
1
1
1
1
1
1
domain
reset
quit
```

```sh
ramde generate 03_models/CoffeeMachine.state --out generated/state_only.py
```
