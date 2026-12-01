"""Expanded requirements diagrams with cross-referenced views for large models."""
from __future__ import annotations

import re
import textwrap
from math import ceil
from pathlib import Path

from ...dsl.rendering import RenderRequest
from ...plantuml.common import Links, escape, header, quote_text, sanitize
from ...plantuml.output import write_plantuml
from ...plantuml.presentation import PumlRenderer

class RequirementsPumlRenderer(PumlRenderer):
    _TARGET_DETAIL_LINES_PER_VIEW = 180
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
        return self._render(model, links, layout)

    def render_parts(self, model, links: Links | None = None, layout: str = "dot") -> list[tuple[str, str]]:
        """Split by expanded content size, keeping refinement branches together where possible."""
        ordered = []
        seen: set[int] = set()

        def visit(requirement) -> None:
            if id(requirement) in seen:
                return
            seen.add(id(requirement))
            ordered.append(requirement)
            for child in requirement.requirement:
                visit(child)
            for risk in requirement.mitigates:
                if id(risk) not in seen:
                    seen.add(id(risk))
                    ordered.append(risk)

        children = {id(child) for req in model.has for child in req.requirement}
        for requirement in model.has:
            if id(requirement) not in children:
                visit(requirement)
        for requirement in model.has:
            visit(requirement)
        for risk in model.risks:
            if id(risk) not in seen:
                seen.add(id(risk))
                ordered.append(risk)

        sizes = [
            4 + sum(len(self._attribute_lines(name, value)) for name, value in self._attributes(node))
            for node in ordered
        ]
        remaining_lines = sum(sizes)
        count = min(len(ordered), ceil(remaining_lines / self._TARGET_DETAIL_LINES_PER_VIEW))
        if count <= 1:
            return [("Requirements diagram", self.render(model, links, layout))]
        groups = []
        offset = 0
        for remaining_views in range(count, 0, -1):
            target = remaining_lines / remaining_views
            group = []
            lines = 0
            while offset < len(ordered) - remaining_views + 1:
                size = sizes[offset]
                if group and abs(lines - target) <= abs(lines + size - target):
                    break
                group.append(ordered[offset])
                lines += size
                offset += 1
            groups.append(group)
            remaining_lines -= lines
        locations = {
            id(node): part for part, group in enumerate(groups, start=1) for node in group
        }
        return [
            (
                f"Requirements diagram {part} of {count}",
                self._render(model, links, layout, locations=locations, part=part),
            )
            for part in range(1, count + 1)
        ]

    @staticmethod
    def _attributes(node) -> list[tuple[str, object]]:
        attributes = [("id", node.name)]
        for label, attribute in (
            ("title", "title"), ("text", "description"),
            *((name, name) for name in ("status", "priority", "risk", "verificationMethod", "type", "author")),
        ):
            value = getattr(node, attribute, None)
            if value:
                attributes.append((label, value))
        return attributes

    @staticmethod
    def _attribute_lines(name: str, value) -> list[str]:
        text = f'{name} = "{quote_text(str(value or ""))}"'
        return [
            wrapped
            for paragraph in text.splitlines()
            for wrapped in (textwrap.wrap(paragraph, width=48) or [""])
        ]

    def _render(self, model, links, layout, *, locations=None, part=None) -> str:
        links = links or Links()
        out = header(layout, direction="top to bottom")
        out.append("skinparam classAttributeIconSize 0")
        if locations is not None:
            out.extend(["allowmixing", "skinparam nodesep 15", "skinparam ranksep 25"])
        borders = dict(RequirementsPumlRenderer.PRIORITY_BORDERS, **{"Unmitigated Risk": "#C0392B"})
        for stereotype, border in borders.items():
            out.extend([
                f"skinparam class<<{stereotype}>> {{",
                f"  BorderColor {border}",
                "  BorderThickness 3",
                "}",
            ])

        reqs = list(model.has)
        req_aliases = {
            id(requirement): f"requirement_{index}_{sanitize(requirement.name)}"
            for index, requirement in enumerate(reqs)
        }
        risks = list({
            id(risk): risk for risk in [*model.risks, *(risk for req in reqs for risk in req.mitigates)]
        }.values())
        risk_aliases = {
            id(risk): f"risk_{index}_{sanitize(risk.name)}"
            for index, risk in enumerate(risks)
        }
        mitigated = {id(risk) for req in reqs for risk in req.mitigates}

        def wrap_attribute(name: str, value) -> str:
            return "  " + "\\n".join(self._attribute_lines(name, value))

        frame_title = f"projdsl [Model] {model.name}"
        if part is not None:
            frame_title += f" - diagram {part}"
        out.append(f'frame "{escape(quote_text(frame_title))}" as model_diagram {{')
        for requirement in reqs:
            if locations is not None and locations[id(requirement)] != part:
                continue
            alias = req_aliases[id(requirement)]
            label = links.label(requirement, quote_text(requirement.name))
            stereotype = "<<requirement>>"
            if requirement.priority in borders:
                stereotype += f" <<{requirement.priority}>>"
            color = self.status_color(requirement.status)
            out.append(f'class "{label}" as {alias} {stereotype} {color} {{')
            for name, value in self._attributes(requirement):
                out.append(wrap_attribute(name, value))
            out.append("}")

        for risk in risks:
            if locations is not None and locations[id(risk)] != part:
                continue
            alias = risk_aliases[id(risk)]
            label = links.label(risk, quote_text(risk.name))
            stereotype = "<<risk>>"
            if id(risk) not in mitigated:
                stereotype += " <<Unmitigated Risk>>"
            out.append(
                f'class "{label}" as {alias} {stereotype} {RequirementsPumlRenderer.RISK_COLOR} {{'
            )
            for name, value in self._attributes(risk):
                out.append(wrap_attribute(name, value))
            out.append("}")

        continuations: set[int] = set()

        def endpoint(node, aliases) -> str:
            alias = aliases[id(node)]
            if locations is not None and locations[id(node)] != part and id(node) not in continuations:
                continuations.add(id(node))
                label = f"{node.name} ... (diagram {locations[id(node)]})"
                out.append(f'label "{escape(quote_text(label))}" as {alias}')
            return alias

        for parent in reqs:
            for child in parent.requirement:
                if locations is not None and part not in (locations[id(child)], locations[id(parent)]):
                    continue
                child_alias = endpoint(child, req_aliases)
                parent_alias = endpoint(parent, req_aliases)
                out.append(
                    f"{child_alias} ..> {parent_alias} : <<refine>>"
                )
            for risk in parent.mitigates:
                if locations is not None and part not in (locations[id(parent)], locations[id(risk)]):
                    continue
                parent_alias = endpoint(parent, req_aliases)
                risk_alias = endpoint(risk, risk_aliases)
                direction = "down" if locations is None else ""
                out.append(
                    f"{parent_alias} -[#C0392B,dotted]{direction}-> "
                    f"{risk_alias} : <<mitigates>>"
                )
        out.append("}")
        if locations is not None:
            out.append("legend bottom")
            out.append("  Status: green approved | yellow review | blue draft | red rejected")
            out.append("  Priority border: orange HIGH | red CRITICAL")
            out.append("  Dashed = refinement | red dotted = mitigation")
            out.append("  Red risk border = unmitigated | ... = see numbered diagram")
        else:
            out.append("legend right")
            out.append("  Fill = requirement status (green approved, yellow review, blue draft, red rejected)")
            out.append("  Bold border = HIGH (orange) / CRITICAL (red) priority")
            out.append("  Dashed arrow = requirement refinement; red dotted arrow = risk mitigation")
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


class RequirementsDiagramRenderer:
    def render(self, model: object, request: RenderRequest) -> tuple[Path, ...]:
        diagrams = RequirementsPumlRenderer().render_parts(model, Links(request.links), request.layout)
        paths = []
        for index, (_, source) in enumerate(diagrams, start=1):
            base = request.target_base
            if index > 1:
                base = Path(f"{base}.part-{index}")
            paths.extend(
                path for path in write_plantuml(source, base, svg=request.svg, png=request.png)
                if path is not None
            )
        stale_part = re.compile(
            rf"{re.escape(request.target_base.name)}\.part-(\d+)\.(?:puml|svg|png)"
        )
        for path in request.target_base.parent.iterdir():
            match = stale_part.fullmatch(path.name)
            if match and int(match.group(1)) > len(diagrams):
                path.unlink()
        return tuple(paths)
