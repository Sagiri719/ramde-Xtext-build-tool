"""Serialise a parsed textX model into the JSON instance format read by the OCL bridge."""
from __future__ import annotations

from textx import get_location, get_model

from .schema import is_class


def _walk(obj, seen: dict):
    """Collect obj, everything it points to (also in other files), and its container."""
    if id(obj) in seen:
        return
    seen[id(obj)] = obj
    parent = getattr(obj, "parent", None)
    if parent is not None and hasattr(parent, "_tx_attrs"):
        _walk(parent, seen)
    for attr_name, attr in obj._tx_attrs.items():
        if not is_class(attr.cls):
            continue
        value = getattr(obj, attr_name)
        for child in value if isinstance(value, list) else [value]:
            if child is not None:
                _walk(child, seen)


def export_instance(model) -> dict:
    seen: dict = {}
    _walk(model, seen)
    ids = {key: f"o{i}" for i, key in enumerate(seen)}
    objects, locations = [], {}
    for key, obj in seen.items():
        attrs, refs = {}, {}
        for attr_name, attr in obj._tx_attrs.items():
            value = getattr(obj, attr_name)
            if is_class(attr.cls):
                refs[attr_name] = (
                    [ids[id(v)] for v in value] if isinstance(value, list)
                    else (ids[id(value)] if value is not None else None)
                )
            elif value is not None:
                attrs[attr_name] = value
        objects.append({"id": ids[key], "class": type(obj).__name__, "attrs": attrs, "refs": refs})
        if get_model(obj) is model:
            loc = get_location(obj)
            locations[ids[key]] = {"line": loc["line"], "col": loc["col"]}
    return {"root": ids[id(model)], "objects": objects, "locations": locations}
