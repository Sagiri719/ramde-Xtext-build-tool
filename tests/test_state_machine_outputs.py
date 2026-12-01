from __future__ import annotations

from pathlib import Path

from core import build
from core.data import smdsl
from core.plantuml.common import Links


def test_extended_state_machine_diagram_renders_behaviors_and_traceability():
    source = Path(__file__).resolve().parents[1] / "03_models/CoffeeMachine.state"
    model = build.load_model(source)

    diagram = smdsl.SPEC.renderer.render(model, links=Links("none"))

    assert diagram.startswith("@startuml")
    assert 'state "Idle" as state_' in diagram
    assert "[*] -->" in diagram
    assert " --> " in diagram
    assert [state.name for state in model.finals] == ["Powered Off"]
    assert "entry / enable boiler" in diagram
    assert "temperature exceeds safety" in diagram
    assert "satisfies AutomaticCoffeeMachine.FR-08" in diagram


def test_legacy_state_machine_syntax_remains_valid(tmp_path):
    source = tmp_path / "Legacy.state"
    source.write_text(
        'StateMachineModel Legacy { initial Idle states { State Idle, State Brewing } '
        'transitions { Idle -> Brewing label "start" } }',
        encoding="utf-8",
    )

    model = build.load_model(source)

    assert model.initial.name == "Idle"
    assert model.transitions[0].label == "start"
    assert model.finals == []
