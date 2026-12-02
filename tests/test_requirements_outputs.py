from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from textx.exceptions import TextXError, TextXSemanticError

from core import build
from core.data import projdsl
from core.data.presentation.requirements import RequirementsPumlRenderer
from core.plantuml.common import Links


def test_requirement_ids_reject_unstable_names(monkeypatch):
    monkeypatch.setattr(projdsl, "get_location", lambda child: {"line": 1, "col": 1})

    with pytest.raises(TextXSemanticError, match="must start with a letter"):
        projdsl._check_stable_ids([SimpleNamespace(name="1FR-01")], "Requirement")


def test_refinement_cycle_is_rejected(monkeypatch):
    monkeypatch.setattr(projdsl, "get_location", lambda child: {"line": 1, "col": 1})
    parent = SimpleNamespace(name="FR-01", requirement=[])
    child = SimpleNamespace(name="FR-02", requirement=[parent])
    parent.requirement.append(child)

    with pytest.raises(TextXSemanticError, match="Refinement cycle"):
        projdsl._check_refinement_cycles([parent, child])


def test_legacy_requirement_enums_are_normalized():
    requirement = SimpleNamespace(
        status="DRAFT", priority="LOW", verificationMethod="ANALISYS",
        type="SUPORTABILITY", risk="LOW",
    )

    projdsl.apply_requirement_defaults(requirement)

    assert requirement.verificationMethod == "ANALYSIS"
    assert requirement.type == "SUPPORTABILITY"


def test_legacy_requirement_enum_spellings_still_parse(tmp_path):
    source = tmp_path / "Legacy.requirements"
    source.write_text(
        'ReqModel Legacy { has { Requirement "FR-01" { THE SYSTEM SHALL "respond"; '
        'verificationMethod ANALISYS type SUPORTABILITY } } }',
        encoding="utf-8",
    )

    requirement = build.load_model(source).has[0]

    assert requirement.verificationMethod == "ANALYSIS"
    assert requirement.type == "SUPPORTABILITY"


@pytest.mark.parametrize(
    "statement, expected",
    [
        ('THE SYSTEM SHALL "save the record";', "THE SYSTEM SHALL save the record"),
        (
            'WHEN "a card identifier is submitted", THE SYSTEM SHALL "authenticate the user";',
            "WHEN a card identifier is submitted, THE SYSTEM SHALL authenticate the user",
        ),
        ('WHILE "the door is open", THE SYSTEM SHALL "stop the motor";',
         "WHILE the door is open, THE SYSTEM SHALL stop the motor"),
        ('WHERE "remote access is enabled", THE SYSTEM SHALL "accept remote requests";',
         "WHERE remote access is enabled, THE SYSTEM SHALL accept remote requests"),
        ('IF "the sensor fails" THEN THE SYSTEM SHALL "report an error";',
         "IF the sensor fails THEN THE SYSTEM SHALL report an error"),
        (
            'WHERE "the feature is enabled", WHILE "the door is open", '
            'WHEN "a request arrives", THE SYSTEM SHALL "reject it";',
            "WHERE the feature is enabled, WHILE the door is open, "
            "WHEN a request arrives, THE SYSTEM SHALL reject it",
        ),
    ],
)
def test_ears_statements_parse_and_preserve_requirement_fields(tmp_path, statement, expected):
    source = tmp_path / "example.requirements"
    source.write_text(
        'ReqModel Example { has { Requirement "REQ_LOGIN_VALID" { '
        f'title "Login" {statement} status APPROVED priority HIGH '
        'verificationMethod TEST type FUNCTIONALITY author "Author" risk MEDIUM '
        '} } }',
        encoding="utf-8",
    )

    model = build.load_model(source)
    requirement = model.has[0]
    assert requirement.description == expected
    assert (requirement.title, requirement.status, requirement.priority) == ("Login", "APPROVED", "HIGH")
    assert (requirement.verificationMethod, requirement.type, requirement.author, requirement.risk) == (
        "TEST", "FUNCTIONALITY", "Author", "MEDIUM"
    )
    diagram = RequirementsPumlRenderer().render(model, links=Links("none"))
    assert expected in diagram.replace("\\n", " ")


@pytest.mark.parametrize(
    "statement",
    [
        "",
        'description "free-form text"',
        'WHEN "an event" THE SYSTEM SHALL "respond";',
        'WHEN "an event", THE SYSTEM SHOULD "respond";',
        'IF "a fault" THE SYSTEM SHALL "respond";',
        'THE SYSTEM SHALL "respond"',
        'WHEN "", THE SYSTEM SHALL "respond";',
        'THE SYSTEM SHALL "   ";',
    ],
)
def test_invalid_ears_statements_are_rejected(tmp_path, statement):
    source = tmp_path / "invalid.requirements"
    source.write_text(f'ReqModel Example {{ has {{ Requirement "REQ-1" {{ {statement} }} }} }}')

    with pytest.raises(TextXError):
        build.load_model(source)


def test_requirements_diagram_handles_title_without_description():
    requirement = SimpleNamespace(
        name="FR-01", title="Beverage selection", description=None,
        status="DRAFT", priority="LOW", mitigates=[], requirement=[],
    )
    model = SimpleNamespace(name="Coffee Machine", has=[requirement], risks=[])

    source = RequirementsPumlRenderer().render(model, links=Links("none"))

    assert "Beverage selection" in source


@pytest.mark.parametrize("node_count, expected_parts", [(4, 1), (17, 2), (36, 4), (43, 5), (72, 8)])
def test_split_diagrams_preserve_nodes_and_cross_view_relations(node_count, expected_parts):
    import re

    requirements = [
        SimpleNamespace(
            name=f"FR-{index}", title=f"Requirement {index}", description="Full description",
            status="DRAFT", priority="LOW", mitigates=[], requirement=[],
        )
        for index in range(node_count - 2)
    ]
    for parent, child in zip(requirements, requirements[1:]):
        parent.requirement.append(child)
    risks = [
        SimpleNamespace(name="R-1", description="Shared risk"),
        SimpleNamespace(name="R-2", description="Unmitigated risk"),
    ]
    requirements[0].mitigates.append(risks[0])
    requirements[-1].mitigates.append(risks[0])
    model = SimpleNamespace(name="Example", has=requirements, risks=risks)

    parts = RequirementsPumlRenderer().render_parts(model, Links("none"))

    assert len(parts) == expected_parts
    sources = [source for _, source in parts]
    requirement_aliases = {
        id(node): f"requirement_{index}_FR_{index}" for index, node in enumerate(requirements)
    }
    expected_edges = {
        (requirement_aliases[id(child)], requirement_aliases[id(parent)])
        for parent in requirements for child in parent.requirement
    } | {
        (requirement_aliases[id(parent)], "risk_0_R_1")
        for parent in requirements if parent.mitigates
    }
    actual_edges = set()
    view_sizes = []
    for node in [*requirements, *risks]:
        assert sum(f'class "{node.name}" as ' in source for source in sources) == 1
    for index, source in enumerate(sources, start=1):
        requirement_count = len(re.findall(r'^class "FR-', source, re.MULTILINE))
        risk_count = len(re.findall(r'^class "R-', source, re.MULTILINE))
        view_sizes.append(requirement_count * 9 + risk_count * 6)
        declarations = set(re.findall(r" as (\w+)", source))
        for left, right in re.findall(r"^(\w+) (?:\.\.>|-\[.*?\](?:down)?->) (\w+) :", source, re.MULTILINE):
            assert left in declarations and right in declarations
            actual_edges.add((left, right))
        if expected_parts > 1:
            for name, destination in re.findall(r'label "([^"]+) \.\.\. \(diagram (\d+)\)"', source):
                assert int(destination) != index
                assert f'class "{name}" as ' in sources[int(destination) - 1]
    combined = "\n".join(sources)
    assert actual_edges == expected_edges
    assert max(view_sizes) - min(view_sizes) <= 9
    assert combined.count('text = "Full description"') == len(requirements)
    assert combined.count('status = "DRAFT"') == len(requirements)
    assert combined.count('priority = "LOW"') == len(requirements)
    if expected_parts > 1:
        assert 'label "' in combined
        assert "<<continuation>>" not in combined


def test_diagram_count_scales_with_description_size():
    requirements = [
        SimpleNamespace(
            name=f"FR-{index}", title=f"Requirement {index}", description="Short text",
            status="DRAFT", priority="LOW", mitigates=[], requirement=[],
        )
        for index in range(8)
    ]
    model = SimpleNamespace(name="Example", has=requirements, risks=[])
    renderer = RequirementsPumlRenderer()
    short_parts = renderer.render_parts(model, Links("none"))
    for requirement in requirements:
        requirement.description = "Expanded requirement text. " * 25 + "END_DESCRIPTION"

    long_parts = renderer.render_parts(model, Links("none"))

    assert len(long_parts) > len(short_parts)
    assert "\n".join(source for _, source in long_parts).count("END_DESCRIPTION") == len(requirements)


def test_diagram_split_at_detail_line_target():
    requirements = [
        SimpleNamespace(
            name=f"FR-{index}", title=f"Requirement {index}", description="Short text",
            status="DRAFT", priority="LOW", mitigates=[], requirement=[],
        )
        for index in range(11)
    ]
    model = SimpleNamespace(name="Example", has=requirements[:10], risks=[])
    renderer = RequirementsPumlRenderer()

    assert len(renderer.render_parts(model, Links("none"))) == 1
    model.has = requirements
    assert len(renderer.render_parts(model, Links("none"))) == 2


def test_rebuilding_fewer_views_removes_only_obsolete_diagram_parts(tmp_path):
    from core.data.presentation.requirements import RequirementsDiagramRenderer
    from core.dsl.rendering import RenderRequest

    requirements = [
        SimpleNamespace(
            name=f"FR-{index}", title=f"Requirement {index}", description="Full description",
            status="DRAFT", priority="LOW", mitigates=[], requirement=[],
        )
        for index in range(50)
    ]
    model = SimpleNamespace(name="Example", has=requirements, risks=[])
    request = RenderRequest(
        source=Path("Example.requirements"), target_base=tmp_path / "Example.requirements",
        links="none", layout="dot", svg=False, png=False, omit_refines=False,
    )
    renderer = RequirementsDiagramRenderer()
    assert len(renderer.render(model, request)) == 5
    (tmp_path / "Example.requirements.part-2.svg").write_text("<svg/>")
    (tmp_path / "Example.requirements.part-3.png").write_bytes(b"old image")
    unrelated = [
        tmp_path / "Other.requirements.part-3.puml",
        tmp_path / "Example.requirements.part-notes.puml",
        tmp_path / "Example.requirements.part-3.txt",
    ]
    for path in unrelated:
        path.write_text("Keep this file")
    model.has = requirements[:2]

    paths = renderer.render(model, request)

    assert paths == (tmp_path / "Example.requirements.puml",)
    assert not list(tmp_path.glob("Example.requirements.part-[2-5].puml"))
    assert not (tmp_path / "Example.requirements.part-2.svg").exists()
    assert not (tmp_path / "Example.requirements.part-3.png").exists()
    assert all(path.read_text() == "Keep this file" for path in unrelated)
