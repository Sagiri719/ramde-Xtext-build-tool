"""State-machine DSL extension: state-name validation and diagram support."""
from __future__ import annotations

from textx import get_location
from textx.exceptions import TextXSemanticError

from ..codegen import StateMachineWebRenderer
from ..dsl.spec import DSLSpec
from ..plantuml.output import PlantUMLDiagramRenderer
from .presentation.statemachines import StateMachinesPumlRenderer
from .ucdsl import QualifiedRequirementScope


def configure(metamodel) -> None:
    metamodel.register_scope_providers({
        "State.satisfies": QualifiedRequirementScope(),
        "Transition.satisfies": QualifiedRequirementScope(),
    })
    metamodel.register_model_processor(check_model)


def check_model(model, metamodel) -> None:
    seen_states = set()
    for state in model.states:
        if state.name in seen_states:
            raise TextXSemanticError(
                f'Duplicate State name "{state.name}".',
                **get_location(state),
            )
        seen_states.add(state.name)

    state_ids = {id(state) for state in model.states}
    if id(model.initial) not in state_ids:
        raise TextXSemanticError("The initial state must be declared in states.")
    if id(model.initial) in {id(state) for state in model.finals}:
        raise TextXSemanticError("The initial state cannot also be final.", **get_location(model.initial))

    final_ids = {id(state) for state in model.finals}
    transitions_by_source = {}
    transition_keys = set()
    for transition in model.transitions:
        if id(transition.source) in final_ids:
            raise TextXSemanticError(
                f'Final state "{transition.source.name}" cannot have outgoing transitions.',
                **get_location(transition),
            )
        event = (transition.trigger or transition.label or "").strip().casefold()
        guard = (transition.guard or "").strip().casefold()
        key = (id(transition.source), event, guard)
        if key in transition_keys:
            raise TextXSemanticError(
                f'Non-deterministic transition from "{transition.source.name}" for '
                f'event "{event or "(unlabeled)"}" and guard "{guard or "(none)"}".',
                **get_location(transition),
            )
        transition_keys.add(key)
        transitions_by_source.setdefault(id(transition.source), []).append(transition.target)

    reachable = {id(model.initial)}
    pending = [model.initial]
    while pending:
        current = pending.pop()
        for target in transitions_by_source.get(id(current), []):
            if id(target) not in reachable:
                reachable.add(id(target))
                pending.append(target)
    unreachable = [state.name for state in model.states if id(state) not in reachable]
    if unreachable:
        raise TextXSemanticError(
            "Unreachable state(s): " + ", ".join(unreachable),
            **get_location(model),
        )


SPEC = DSLSpec(
    name="smdsl",
    pattern="*.state",
    grammar="state.tx",
    root_type="StateMachineModel",
    description="State-machine DSL (StateMachineModel / State / Transition).",
    configure=configure,
    renderer=StateMachinesPumlRenderer(),
    output_renderers={
        "diagram": PlantUMLDiagramRenderer(),
        "web": StateMachineWebRenderer(),
    },
    ocl="state.ocl",
)