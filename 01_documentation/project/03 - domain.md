# Domain Model

## Metamodel

```mermaid
classDiagram
    class CoffeeMachineModel {
        name: String
    }
    class CoffeeMachine {
        name: String
    }
    class WaterTank {
        capacityMl: Real
    }
    class BeanHopper {
        capacityG: Real
    }
    class Grinder
    class Boiler {
        capacityMl: Real
        powerW: Real
        maxTemperatureC: Real
    }
    class Pump {
        flowMlPerSecond: Real
    }
    class BrewingChamber
    class Outlet
    class DripTray {
        capacityMl: Real
    }
    class ServiceDoor
    class BeanLid
    class ControlPanel
    class Sensor {
        kind: SensorKind
    }
    class ThermalCutoff {
        tripTemperatureC: Real
    }
    class Recipe {
        name: String
        kind: COFFEE or HOT_WATER
        waterMl: Real
        beansG: Real
        temperatureC: Real
    }
    class MaintenancePolicy {
        maxCupsBeforeCleaning: Integer
        rinseDurationSeconds: Real
    }
    CoffeeMachineModel "1" *-- "1..*" CoffeeMachine : machines
    Grinder "1" --> "1" BeanHopper : drawsFrom
    Grinder "1" --> "1" BrewingChamber : feeds
    Pump "1" --> "1" WaterTank : drawsFrom
    Pump "1" --> "1" Boiler : feeds
    Boiler "1" --> "1" BrewingChamber : feeds
    BrewingChamber "1" --> "1" Outlet : dispensesThrough
    DripTray "1" --> "1" Outlet : collectsFrom
    ServiceDoor "1" --> "1" BrewingChamber : accesses
    BeanLid "1" --> "1" BeanHopper : covers
    ControlPanel "1" --> "1..*" Recipe : offers
    Recipe "1..*" --> "1" BrewingChamber : brewedBy
    MaintenancePolicy "1" --> "1" BrewingChamber : cleans
    ThermalCutoff "1" --> "1" Boiler : protects
    Sensor "1..*" --> "1" WaterTank : WATER_LEVEL monitors
    Sensor "1..*" --> "1" BeanHopper : BEAN_LEVEL monitors
    Sensor "1..*" --> "1" DripTray : TRAY_LEVEL monitors
    Sensor "1..*" --> "1" Boiler : TEMPERATURE monitors
    Sensor "1..*" --> "1" ServiceDoor : DOOR_CLOSED monitors
    Sensor "1..*" --> "1" BeanLid : LID_CLOSED monitors
    Sensor "1..*" --> "1" Outlet : CUP_PRESENT monitors
```

### Sensors

Each sensor has exactly one monitored component. Every machine must include at least one sensor of each kind.

| Kind | Monitored component | Domain observation |
|------|---------------------|--------------------|
| `WATER_LEVEL` | `WaterTank` | Available water |
| `BEAN_LEVEL` | `BeanHopper` | Available coffee beans |
| `TRAY_LEVEL` | `DripTray` | Waste-water fill level |
| `TEMPERATURE` | `Boiler` | Water temperature |
| `DOOR_CLOSED` | `ServiceDoor` | Service access closed |
| `LID_CLOSED` | `BeanLid` | Hopper access closed |
| `CUP_PRESENT` | `Outlet` | Cup beneath the dispensing point |

## Static Validation

- A root contains at least one machine; each machine contains at least one recipe.
- Required component multiplicities and sensor coverage are checked.
- Capacities, power, flow, temperature limits, cleaning cup threshold, and rinse duration must be finite and positive. The cup threshold is an integer.
- All component connections must resolve locally to their prescribed types.
- Recipe water volume must be positive and fit the tank; it need not fit the boiler because brewing may heat a continuous flow.
- Coffee recipes require positive bean mass within hopper capacity and a target temperature in the inclusive 90-95 degree range from C-03.
- Hot Water recipes require exactly zero beans. Their temperature must be positive and below the configured cutoff; no additional Hot Water range is claimed while the requirement remains open.
- The cutoff trip temperature cannot exceed the boiler maximum. Every recipe target must be strictly below that trip temperature.

## Relationship to Requirements

| Domain elements | Related requirements | Related risks |
|-----------------|----------------------|---------------|
| Recipes and control panel | FR-01, FR-06, NFR-02 | R-08, R-09 |
| Tank, hopper, tray, level sensors | FR-02, FR-07, FR-08, C-04 | R-04, R-05 |
| Grinder, door/lid, closed sensors | FR-03, C-02 | R-03 |
| Boiler, temperature sensor, thermal cutoff | FR-04, C-01, C-03, C-06 | R-01, R-02, R-08 |
| Pump, chamber, outlet, cup sensor | FR-05, FR-14, C-07 | R-04, R-05 |
| Maintenance policy | FR-09, FR-10, C-05 | R-06 |
| Sensor coverage | FR-13 | R-07 |
