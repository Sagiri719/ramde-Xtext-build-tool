"""PlantUML composition and connection diagram for coffee-machine models."""
from __future__ import annotations

from ...plantuml.common import Links, escape, header, quote_text, sanitize
from ...plantuml.presentation import PumlRenderer


class CoffeeMachinesPumlRenderer(PumlRenderer):
    def render(self, model, links: Links | None = None, layout: str = "dot", omit_refines: bool = False) -> str:
        links = links or Links()
        out = header(layout)

        def label(obj, text):
            return links.label(obj, escape(quote_text(text)))

        out.append(f'title {label(model, model.name)}')
        for machine_index, machine in enumerate(model.machines):
            machine_id = f"machine_{machine_index}_{sanitize(machine.name)}"
            aliases = {
                id(part): f"{machine_id}_part_{index}_{sanitize(part.name)}"
                for index, part in enumerate(machine.components)
            }
            aliases.update({
                id(recipe): f"{machine_id}_recipe_{index}_{sanitize(recipe.name)}"
                for index, recipe in enumerate(machine.recipes)
            })
            for part in machine.components:
                kind = type(part).__name__
                color = "#D5F5E3" if kind in ("Sensor", "ThermalCutoff") else "#F4F6F7"
                out.append(f'  object "{label(part, part.name)}" as {aliases[id(part)]} <<{kind}>> {color} {{')
                for field in (
                    "capacityMl", "capacityG", "powerW", "maxTemperatureC", "flowMlPerSecond",
                    "tripTemperatureC", "kind",
                ):
                    value = getattr(part, field, None)
                    if value is not None:
                        out.append(f"    {field} = {value}")
                out.append("  }")
            for recipe in machine.recipes:
                alias = aliases[id(recipe)]
                out.append(f'  object "{label(recipe, recipe.name)}" as {alias} <<Recipe>> #FCF3CF {{')
                for field in ("kind", "waterMl", "beansG", "temperatureC"):
                    out.append(f"    {field} = {getattr(recipe, field)}")
                out.append("  }")
                out.append(f"  {alias} --> {aliases[id(recipe.chamber)]} : brewed by")
            policy = machine.maintenance
            alias = f"{machine_id}_maintenance"
            out.append(f'  object "{label(policy, "Maintenance")}" as {alias} <<MaintenancePolicy>> #FCF3CF {{')
            out.append(f"    maxCupsBeforeCleaning = {policy.maxCupsBeforeCleaning}")
            out.append(f"    rinseDurationSeconds = {policy.rinseDurationSeconds}")
            out.append("  }")
            out.append(f"  {alias} --> {aliases[id(policy.chamber)]} : cleans")
            for part in machine.components:
                for field, relation in (
                    ("source", "draws from"),
                    ("target", "dispenses through" if type(part).__name__ == "BrewingChamber" else "feeds"),
                    ("monitored", "monitors"), ("boiler", "protects"),
                    ("outlet", "collects from"), ("chamber", "accesses"), ("hopper", "covers"),
                ):
                    target = getattr(part, field, None)
                    if target is not None:
                        out.append(f"  {aliases[id(part)]} --> {aliases[id(target)]} : {relation}")
                for recipe in getattr(part, "recipes", ()):
                    out.append(f"  {aliases[id(part)]} --> {aliases[id(recipe)]} : offers")
        out.append("@enduml")
        return "\n".join(out)