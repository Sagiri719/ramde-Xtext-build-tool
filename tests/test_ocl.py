"""OCL bridge: schema/instance export and (when the jar is built) invariant checking."""
from __future__ import annotations

import pytest
from textx import metamodel_from_file

from core import paths
from core.data.cmdsl import SPEC, MachineComponentScope
from core.ocl import bridge, validate
from core.ocl.export import export_instance
from core.ocl.schema import build_schema


@pytest.fixture(scope="module")
def metamodel():
    mm = metamodel_from_file(str(paths.metamodels_dir() / SPEC.grammar), autokwd=True)
    mm.register_scope_providers({"*.*": MachineComponentScope()})
    return mm


@pytest.fixture(scope="module")
def sample(metamodel):
    return metamodel.model_from_file(str(paths.models_dir() / "CoffeeMachine.domain"))


def test_schema_describes_inheritance_and_references(metamodel):
    classes = {c["name"]: c for c in build_schema(metamodel, "cmdsl")["classes"]}
    assert "Component" in classes["Boiler"]["supers"]
    assert {"name": "capacityMl", "type": "EDouble", "many": False} in classes["Boiler"]["attrs"]
    target = next(r for r in classes["Boiler"]["refs"] if r["name"] == "target")
    assert target == {"name": "target", "target": "BrewingChamber", "many": False, "containment": False}
    components = next(r for r in classes["CoffeeMachine"]["refs"] if r["name"] == "components")
    assert components["containment"] and components["many"]


def test_instance_export_links_objects_by_id(sample):
    instance = export_instance(sample)
    by_id = {o["id"]: o for o in instance["objects"]}
    boiler = next(o for o in instance["objects"] if o["class"] == "Boiler")
    assert by_id[boiler["refs"]["target"]]["class"] == "BrewingChamber"
    assert instance["locations"][boiler["id"]]["line"] > 0


needs_bridge = pytest.mark.skipif(
    bridge.find_bridge_jar() is None or bridge.render.find_java() is None,
    reason="OCL bridge jar or Java not available",
)


@needs_bridge
def test_valid_model_has_no_violations(metamodel, sample):
    assert validate(sample, metamodel, SPEC) == []


@needs_bridge
def test_invalid_cutoff_is_reported(metamodel, tmp_path):
    text = (paths.models_dir() / "CoffeeMachine.domain").read_text().replace(
        "tripTemperatureC 105", "tripTemperatureC 120")
    path = tmp_path / "Bad.domain"
    path.write_text(text)
    violations = validate(metamodel.model_from_file(str(path)), metamodel, SPEC)
    assert [v.constraint for v in violations] == ["TripBelowBoilerMax"]


@needs_bridge
@pytest.mark.parametrize(
    "old, new, constraint",
    [
        ("waterMl 200", "waterMl 5000", "RecipesFitWaterTank"),
        ("kind TEMPERATURE monitors boiler", "kind TEMPERATURE monitors tank", "SensorKindMatchesTarget"),
        ("beansG 0", "beansG 5", "HotWaterUsesNoBeans"),
        ("capacityMl 500", "capacityMl 100", "TrayHoldsLargestRecipe"),
    ],
)
def test_cmdsl_invariants(metamodel, tmp_path, old, new, constraint):
    text = (paths.models_dir() / "CoffeeMachine.domain").read_text().replace(old, new, 1)
    path = tmp_path / "Bad.domain"
    path.write_text(text)
    violations = validate(metamodel.model_from_file(str(path)), metamodel, SPEC)
    assert constraint in {v.constraint for v in violations}


@needs_bridge
def test_derived_values_are_computed(metamodel, sample):
    derived = {(d.cls, d.name): d.value for d in bridge.analyze(sample, metamodel, SPEC).derived}
    assert derived[("Boiler", "heatUpSeconds")] == pytest.approx(300 * 4.186 * 90 / 1200)
    assert derived[("CoffeeMachine", "totalRecipeWaterMl")] == pytest.approx(390)


@needs_bridge
@pytest.mark.parametrize("name", ["CoffeeMachine.usecase", "CoffeeMachine.requirements", "CoffeeMachine.state"])
def test_other_dsl_samples_satisfy_their_constraints(name):
    from core.build import load_model
    from core.dsl.registry import dsl_for_model

    model = load_model(paths.models_dir() / name)
    assert validate(model, model._tx_metamodel, dsl_for_model(model)) == []
