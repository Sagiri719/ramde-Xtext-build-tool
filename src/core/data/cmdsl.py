"""Concrete coffee-machine structure, configuration, and static checks."""
from __future__ import annotations

from textx import get_location, get_model, textx_isinstance
from textx.exceptions import TextXSemanticError

from ..dsl.spec import DSLSpec
from ..plantuml.output import PlantUMLDiagramRenderer
from .presentation.coffeemachines import CoffeeMachinesPumlRenderer


def _error(obj, message):
    raise TextXSemanticError(message, **get_location(obj))


def _unique(objects, kind):
    names = set()
    for obj in objects:
        if obj.name in names:
            _error(obj, f'Duplicate {kind} name "{obj.name}".')
        names.add(obj.name)


class MachineComponentScope:
    def __call__(self, obj, attr, obj_ref):
        machine = obj.parent
        for component in (*machine.components, *machine.recipes):
            if component.name == obj_ref.obj_name and textx_isinstance(component, obj_ref.cls):
                return component
        model = get_model(obj)
        line, col = model._tx_parser.pos_to_linecol(obj_ref.position)
        raise TextXSemanticError(
            f'Unknown {obj_ref.cls.__name__} "{obj_ref.obj_name}" in machine "{machine.name}".',
            line=line, col=col, filename=model._tx_filename,
        )


def check_model(model, metamodel):
    _unique(model.machines, "machine")
    for machine in model.machines:
        _unique(machine.components, "component")
        _unique(machine.recipes, "recipe")

def configure(metamodel):
    metamodel.register_scope_providers({"*.*": MachineComponentScope()})
    metamodel.register_model_processor(check_model)


SPEC = DSLSpec(
    name="cmdsl",
    pattern="*.domain",
    grammar="domain.tx",
    root_type="CoffeeMachineModel",
    description="Coffee-machine domain DSL (parts, sensors, connections, and recipes).",
    configure=configure,
    renderer=CoffeeMachinesPumlRenderer(),
    output_renderers={"diagram": PlantUMLDiagramRenderer()},
    ocl="domain.ocl",
)