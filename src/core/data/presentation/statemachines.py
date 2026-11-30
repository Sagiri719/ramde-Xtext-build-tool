"""PlantUML state diagram renderer for ``StateMachineModel`` models."""
from __future__ import annotations

import textwrap

from ...plantuml.common import Links, escape, header, quote_text, sanitize
from ...plantuml.presentation import PumlRenderer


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

        for state in model.states:
            label = links.label(state, escape(quote_text(state.name)))
            fill = "#D5EBE2" if state is model.initial else "#EDF4F1"
            if state.name.casefold() in {"error", "fault", "failure"}:
                fill = "#F5DEDA"
            out.append(f'state "{label}" as {aliases[id(state)]} {fill}')

        out.append(f"[*] --> {aliases[id(model.initial)]}")
        for transition in model.transitions:
            label = getattr(transition, "label", None)
            if label:
                lines = textwrap.wrap(quote_text(label), width=self.LABEL_WRAP)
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