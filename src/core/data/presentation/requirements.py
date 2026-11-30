"""PlantUML object diagram for a ``ReqModel`` (port of ``EMFToPlantUMLConverter``)."""
from __future__ import annotations

import re
import textwrap

from ...plantuml.common import Links, escape, header, quote_text, sanitize
from ...plantuml.presentation import PumlRenderer

class RequirementsPumlRenderer(PumlRenderer):
    #: Node colour per requirement status (same palette as the Eclipse generator).
    STATUS_COLORS = {
        "APPROVED": "#D4EFDF",  # soft green
        "REVIEW": "#FCF3CF",  # soft yellow
        "DRAFT": "#D6EAF8",  # soft blue
        "REJECTED": "#FADBD8",  # soft red
    }
    DEFAULT_COLOR = "#EAECEE"
    RISK_COLOR = "#FADBD8"
    #: Priorities that get a bold coloured border so they stand out.
    PRIORITY_BORDERS = {"CRITICAL": "#C0392B", "HIGH": "#E67E22"}

    @staticmethod
    def status_color(status: str | None) -> str:
        return RequirementsPumlRenderer.STATUS_COLORS.get(status or "", RequirementsPumlRenderer.DEFAULT_COLOR)

    def render(self, model, links: Links | None = None, layout: str = "dot", omit_refines: bool = False) -> str:
        links = links or Links()
        out = [line for line in header(layout) if line != "left to right direction"]
        # Containers render their whole label bold unless the default font style is plain.
        out[-1:-1] = ["skinparam RectangleFontStyle plain"]
        # Inline line colours are rejected on elements; stereotype skinparams give the borders.
        borders = dict(RequirementsPumlRenderer.PRIORITY_BORDERS, **{"Unmitigated Risk": "#C0392B"})
        for stereotype, border in borders.items():
            out[-1:-1] = [f"skinparam rectangle<<{stereotype}>> {{", f"  BorderColor {border}", "  BorderThickness 3", "}"]

        reqs = list(model.has)
        in_model = {id(r) for r in reqs}
        # A requirement is nested in the first requirement that lists it; later parents get an arrow.
        parent_of: dict[int, object] = {}
        extra_parents: list[tuple[object, object]] = []
        for req in reqs:
            for child in req.requirement:
                if id(child) not in in_model or child is req:
                    continue
                if id(child) in parent_of:
                    extra_parents.append((req, child))
                else:
                    parent_of[id(child)] = req
        children: dict[int, list] = {}
        for req in reqs:
            if id(req) in parent_of:
                children.setdefault(id(parent_of[id(req)]), []).append(req)
        # Members of a refinement cycle have a parent but no root above them; promote the first one.
        reachable: set[int] = set()

        def mark(req) -> None:
            if id(req) not in reachable:
                reachable.add(id(req))
                for kid in children.get(id(req), []):
                    mark(kid)

        roots = [r for r in reqs if id(r) not in parent_of]
        for root in roots:
            mark(root)
        for req in reqs:
            if id(req) not in reachable:
                roots.append(req)
                mark(req)

        def ident(req) -> str:
            return ("g_" if id(req) in children else "") + sanitize(req.name)

        def label(req) -> str:
            text = links.label(req, quote_text(req.name))
            title = req.title or self.short_title(req.description)
            if title:
                text += "\\n<b>" + escape(quote_text(title)) + "</b>"
            if req.title and req.description.strip():
                short = textwrap.shorten(req.description, 90, placeholder="...")
                text += "\\n--\\n" + "\\n".join(escape(quote_text(line)) for line in textwrap.wrap(short, 36))
            details = [d for d in (req.status, req.priority) if d]
            if details:
                text += "\\n\\n" + " | ".join(details)
            if req.mitigates:
                text += "\\nrisks: " + ", ".join(quote_text(r.name) for r in req.mitigates)
            return text

        def emit(req, depth: int, seen: set[int]) -> None:
            pad = "  " * depth
            stereo = f" <<{req.priority}>>" if req.priority in borders else ""
            color = RequirementsPumlRenderer.status_color(req.status)
            kids = [c for c in children.get(id(req), []) if id(c) not in seen]
            if kids:
                out.append(f'{pad}rectangle "{label(req)}" as {ident(req)}{stereo} {color} {{')
                for kid in kids:
                    emit(kid, depth + 1, seen | {id(req)})
                out.append(f"{pad}}}")
            else:
                out.append(f'{pad}rectangle "{label(req)}" as {ident(req)}{stereo} {color}')

        for root in roots:
            emit(root, 0, set())
        out.append("")

        # Risks are drawn even if unreferenced: an unmitigated risk is what a reader wants to see.
        risks = dict.fromkeys(model.risks)
        for req in reqs:
            risks.update(dict.fromkeys(req.mitigates))
        mitigated = {risk for req in reqs for risk in req.mitigates}
        if risks:
            out.append('rectangle "Risks" as risks #FDFEFE {')
            for risk in risks:
                tag = "" if risk in mitigated else " <<Unmitigated Risk>>"
                text = links.label(risk, quote_text(risk.name))
                title = self.short_title(risk.description)
                if title:
                    text += "\\n" + escape(quote_text(title))
                out.append(f'  rectangle "{text}" as risk_{sanitize(risk.name)}{tag} {RequirementsPumlRenderer.RISK_COLOR}')
            out.append("}")
            out.append("")

        # Nesting shows the primary requirement hierarchy; only the extra links need arrows.
        for parent, child in extra_parents:
            out.append(f"{ident(parent)} ..> {ident(child)}")
        # One arrow per top-level group and risk; the exact requirements are listed inside the nodes.
        links_drawn: set[tuple[str, str]] = set()
        for req in reqs:
            top = req
            for _ in reqs:
                if id(top) not in parent_of or top in roots:
                    break
                top = parent_of[id(top)]
            for risk in req.mitigates:
                edge = (ident(top), f"risk_{sanitize(risk.name)}")
                if edge not in links_drawn:
                    links_drawn.add(edge)
                    out.append(f"{edge[0]} -[#C0392B,dotted]down-> {edge[1]}")

        # Hidden edges from every leaf keep the whole Risks box below all requirement groups.
        if risks:
            for req in reqs:
                if id(req) not in children:
                    out.append(f"{ident(req)} -[hidden]down-> risks")
        out.append("")
        out.append("legend right")
        out.append("  Fill = status (green approved, yellow review, blue draft, red rejected)")
        out.append("  Bold border = HIGH (orange) / CRITICAL (red) priority")
        out.append("  Nested = refined by; dotted arrow = also refined by; red arrow = group mitigates risk")
        out.append("  Red border = risk with no mitigating requirement")
        out.append("endlegend")
        out.append("@enduml")
        return "\n".join(out)

    @staticmethod
    def short_title(description: str | None, limit: int = 40) -> str:
        """'[Title] text' or 'Title: text' -> 'Title'; otherwise the description truncated."""
        text = (description or "").strip()
        match = re.match(r"\[(.+?)\]", text) or re.match(r"([^:.]{3,%d}):" % limit, text)
        return textwrap.shorten(match.group(1) if match else text, limit, placeholder="...")
