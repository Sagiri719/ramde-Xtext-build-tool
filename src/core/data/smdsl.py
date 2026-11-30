"""State-machine DSL extension: state-name validation and diagram support."""
from __future__ import annotations

from ..dsl.spec import DSLSpec
from .presentation.statemachines import StateMachinesPumlRenderer


def configure(metamodel) -> None:
    pass


SPEC = DSLSpec(
    name="smdsl",
    pattern="*.smdsl",
    grammar="smdsl.tx",
    root_type="StateMachineModel",
    description="State-machine DSL (StateMachineModel / State / Transition).",
    configure=configure,
    renderer=StateMachinesPumlRenderer(),
    ocl="smdsl.ocl",
)