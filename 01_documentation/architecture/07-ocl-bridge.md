# OCL Constraints and the Java Bridge

Invariants and derived values are written in OCL and evaluated by Eclipse OCL through a small Java program.

## Data flow

```mermaid
flowchart LR
    TX["selected metamodel directory/domain.tx"] -->|"ocl/schema.py"| S["schema.json<br/>classes, attributes, references"]
    M["03_models/*.domain"] -->|"textX"| PM["Python model"]
    PM -->|"ocl/export.py"| I["instance.json<br/>objects, links, source locations"]
    S --> J
    I --> J
    O["selected metamodel directory/domain.ocl"] --> J["tools/ocl-bridge<br/>Eclipse OCL"]
    J -->|"JSON: violations, derived"| B["ocl/bridge.py"]
    B --> C["ramde check / ramde build"]
```

1. `ocl/schema.py` walks the textX metamodel (including referenced languages such as `projdsl` for `ucdsl`). Rules become classes, `Component`-style abstract rules become supertypes, cross-references and nested rules become references (containment or not), and match rules (enumerations such as `SensorKind`) become strings.
2. `ocl/export.py` serialises the parsed model: every object gets an id, its attribute values and its links. It follows references into other files so cross-file links resolve. Only objects of the checked file get a source location.
3. The Java bridge builds the metamodel in memory with dynamic EMF, creates the objects, parses the `.ocl` file and evaluates it. It prints one JSON document: `{"violations": [...], "derived": [...]}`, or `{"error": "..."}` with exit code 2.
4. `ocl/bridge.py` maps object ids back to `line:col` and reports `file:line:col: Class violates OCL invariant Name`.

## Writing constraints

Each DSL opts in by setting `ocl="<name>.ocl"` in its `DSLSpec`. The file is a Complete OCL document whose package name equals the DSL name:

```ocl
package cmdsl

context ThermalCutoff
inv TripBelowBoilerMax: self.tripTemperatureC <= self.boiler.maxTemperatureC

context Boiler
def: heatUpSeconds : Real = self.capacityMl * 4.186 * (self.maxTemperatureC - 20.0) / self.powerW

endpackage
```

- `inv Name: expr` is checked against every instance of the context class and its subclasses.
- `def: name : Type = expr` is a derived value, shown by `ramde check --derived`.

## Building and running

Requirements: 
- JDK
- Maven

```sh
cd tools/ocl-bridge
mvn -q package
```

```sh
ramde check                       # all models, invariants only
ramde check --derived             # plus derived values
ramde check 03_models/Example.requirements
ramde build --no-ocl              # skip the OCL stage
ramde health                      # reports whether the bridge jar is found
```

`ramde build` runs OCL before rendering a model and records violations as a failed build for that file. If the jar is missing it prints a warning and skips OCL. `ramde check` reports an error instead.

Example of a violation (cutoff set above the boiler maximum):

```text
03_models/Bad.domain:27:13: ThermalCutoff violates OCL invariant TripBelowBoilerMax
```