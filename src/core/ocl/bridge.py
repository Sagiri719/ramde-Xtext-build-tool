"""OCL validation of textX models through the thin Java bridge (tools/ocl-bridge)."""
from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .. import paths
from ..plantuml import render
from .export import export_instance
from .schema import build_schema


class OclError(RuntimeError):
    pass


@dataclass(frozen=True)
class Violation:
    constraint: str
    cls: str
    line: int
    col: int

    def format(self, filename: str) -> str:
        return f"{filename}:{self.line}:{self.col}: {self.cls} violates OCL invariant {self.constraint}"


@dataclass(frozen=True)
class Derived:
    cls: str
    name: str
    value: object
    line: int
    col: int


@dataclass(frozen=True)
class Report:
    violations: list[Violation]
    derived: list[Derived]


def find_bridge_jar() -> Path | None:
    jars = sorted(paths.tools_dir().glob("ocl-bridge/target/ocl-bridge-*.jar"))
    jars += sorted(paths.tools_dir().glob("ocl-bridge*.jar"))
    return jars[0] if jars else None


def available() -> bool:
    return find_bridge_jar() is not None and render.find_java() is not None


def ocl_file(spec) -> Path | None:
    return paths.metamodels_dir() / spec.ocl if spec.ocl else None


def validate(model, metamodel, spec) -> list[Violation]:
    return analyze(model, metamodel, spec).violations


def analyze(model, metamodel, spec) -> Report:
    if not available():
        raise OclError("OCL bridge unavailable: need Java and tools/ocl-bridge (run 'mvn package' there).")
    constraint_file = ocl_file(spec)
    if constraint_file is None or not constraint_file.is_file():
        raise OclError(f"OCL file not found: {constraint_file}")
    jar, java = find_bridge_jar(), render.find_java()
    instance = export_instance(model)
    with tempfile.TemporaryDirectory() as tmp:
        schema_path, instance_path = Path(tmp, "schema.json"), Path(tmp, "instance.json")
        schema_path.write_text(json.dumps(build_schema(metamodel, spec.name)), encoding="utf-8")
        instance_path.write_text(json.dumps(instance), encoding="utf-8")
        proc = subprocess.run(
            [java, "-jar", str(jar), "--schema", str(schema_path),
             "--instance", str(instance_path), "--ocl", str(constraint_file)],
            capture_output=True, text=True, check=False,
        )
    try:
        result = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise OclError(f"OCL bridge failed: {proc.stderr.strip() or proc.stdout.strip()}") from None
    if "error" in result:
        raise OclError(result["error"])
    locations = instance["locations"]
    return Report(
        [Violation(v["constraint"], v["class"], **locations[v["object"]])
         for v in result["violations"] if v["object"] in locations],
        [Derived(d["class"], d["name"], d["value"], **locations[d["object"]])
         for d in result["derived"] if d["object"] in locations],
    )
