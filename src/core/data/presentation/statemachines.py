"""PlantUML state diagram renderer for ``StateMachineModel`` models."""
from __future__ import annotations

import textwrap

from textx import get_model

from ...plantuml.common import Links, escape, header, quote_text, sanitize
from ...plantuml.presentation import PumlRenderer


def _qualified_requirement_name(requirement) -> str:
    owner = get_model(requirement)
    return f"{owner.name}.{requirement.name}" if owner else requirement.name


class StateMachinesPumlRenderer(PumlRenderer):
    LABEL_WRAP = 30

    def render(self, model, links: Links | None = None, layout: str = "dot", omit_refines: bool = False) -> str:
        links = links or Links()
        out = header(layout, direction="top to bottom")
        out.extend([
            "skinparam ArrowColor #527A75",
            "skinparam ArrowThickness 1.25",
            "skinparam state {",
            "  BackgroundColor #EDF4F1",
            "  BorderColor #527A75",
            "  FontColor #25423D",
            "  FontStyle bold",
            "}",
        ])
        out.append(f'title {links.label(model, escape(quote_text(model.name)))}')
        aliases = {
            id(state): f"state_{index}_{sanitize(state.name)}"
            for index, state in enumerate(model.states)
        }
        final_ids = {id(state) for state in model.finals}

        for state in model.states:
            label = links.label(state, escape(quote_text(state.name)))
            fill = "#D5EBE2" if state is model.initial else "#EDF4F1"
            if state.name.casefold() in {"error", "fault", "failure"}:
                fill = "#F5DEDA"
            details = []
            for name, value in (
                ("entry", state.entry),
                ("do", state.doActivity),
                ("exit", state.exit),
            ):
                if value:
                    details.append(f"{name} / {value}")
            if state.satisfies:
                details.append(
                    "satisfies " + ", ".join(_qualified_requirement_name(item) for item in state.satisfies)
                )
            if details:
                label += "\\n" + escape(quote_text("\n".join(details)))
            final_tag = " <<end>>" if id(state) in final_ids else ""
            out.append(f'state "{label}" as {aliases[id(state)]}{final_tag} {fill}')

        out.append(f"[*] --> {aliases[id(model.initial)]}")
        for transition in model.transitions:
            parts = [
                transition.trigger or transition.label,
                f"[{transition.guard}]" if transition.guard else None,
                f"/ {transition.effect}" if transition.effect else None,
                "satisfies " + ", ".join(
                    _qualified_requirement_name(item) for item in transition.satisfies
                )
                if transition.satisfies else None,
            ]
            label = "\n".join(part for part in parts if part)
            if label:
                lines = [
                    wrapped
                    for part in label.splitlines()
                    for wrapped in textwrap.wrap(quote_text(part), width=self.LABEL_WRAP)
                ]
                label = escape("\n".join(lines))
                out.append(
                    f'{aliases[id(transition.source)]} --> '
                    f'{aliases[id(transition.target)]} : {label}'
                )
            else:
                out.append(
                    f'{aliases[id(transition.source)]} --> {aliases[id(transition.target)]}'
                )

        out.append("@enduml")
        return "\n".join(out)