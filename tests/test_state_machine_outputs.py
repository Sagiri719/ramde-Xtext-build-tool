from __future__ import annotations

from core import build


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
