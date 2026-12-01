from __future__ import annotations

import json
from pathlib import Path

from jinja2 import Environment, PackageLoader, StrictUndefined
from textx import get_model

from .dsl.rendering import RenderRequest


def _qualified_requirement_name(requirement) -> str:
    owner = get_model(requirement)
    return f"{owner.name}.{requirement.name}" if owner else requirement.name


def generate_source(state_model, domain_model=None, *, target="cli") -> str:
    templates = {"cli": "simulator.py.j2", "web": "visualizer.html.j2"}
    if target not in templates:
        raise ValueError(f"Unknown generation target: {target}")
    if type(state_model).__name__ != "StateMachineModel":
        raise ValueError("Expected a StateMachineModel")
    states = [state.name for state in state_model.states]
    if len(states) != len(set(states)):
        raise ValueError("State names must be unique")
    transitions = [{
        "source": item.source.name,
        "target": item.target.name,
        "event": item.trigger or item.label or "",
        "trigger": item.trigger or "",
        "guard": item.guard or "",
        "effect": item.effect or "",
        "satisfies": [_qualified_requirement_name(requirement) for requirement in item.satisfies],
    } for item in state_model.transitions]
    state_details = {
        state.name: {
            "entry": state.entry or "",
            "do": state.doActivity or "",
            "exit": state.exit or "",
            "satisfies": [_qualified_requirement_name(requirement) for requirement in state.satisfies],
            "final": state in state_model.finals,
        }
        for state in state_model.states
    }
    machines = []
    if domain_model is not None:
        if type(domain_model).__name__ != "CoffeeMachineModel":
            raise ValueError("Expected a CoffeeMachineModel")
        for machine in domain_model.machines:
            machines.append({
                "name": machine.name,
                "components": [
                    {"name": component.name, "type": type(component).__name__}
                    for component in machine.components
                ],
                "recipes": [
                    {"name": recipe.name, "kind": recipe.kind,
                     "waterMl": recipe.waterMl, "beansG": recipe.beansG,
                     "temperatureC": recipe.temperatureC}
                    for recipe in machine.recipes
                ],
                "maintenance": {
                    "maxCupsBeforeCleaning": machine.maintenance.maxCupsBeforeCleaning,
                    "rinseDurationSeconds": machine.maintenance.rinseDurationSeconds,
                },
            })
    data = {
        "name": state_model.name,
        "initial": state_model.initial.name,
        "states": states,
        "finals": [state.name for state in state_model.finals],
        "state_details": state_details,
        "transitions": transitions,
        "machines": machines,
    }
    environment = Environment(
        loader=PackageLoader("core", "templates"), undefined=StrictUndefined,
        autoescape=False, keep_trailing_newline=True,
    )
    return environment.get_template(templates[target]).render(
        model_literal=repr(json.dumps(data, ensure_ascii=True, sort_keys=True)),
        model_json=json.dumps(data, ensure_ascii=True, sort_keys=True).replace("<", "\\u003c"),
    )


def generate_python(state_model, domain_model=None) -> str:
    return generate_source(state_model, domain_model)


class StateMachineWebRenderer:
    def render(self, model: object, request: RenderRequest) -> tuple[Path, ...]:
        destination = request.target_base.with_suffix(".html")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(generate_source(model, target="web"), encoding="utf-8")
        return (destination,)