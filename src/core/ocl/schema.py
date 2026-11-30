from __future__ import annotations

from textx import metamodel_for_language
from textx.const import (
    MULT_ONEORMORE, MULT_ZEROORMORE, RULE_ABSTRACT, RULE_COMMON,
)

_PRIMITIVES = {"FLOAT": "EDouble", "STRICTFLOAT": "EDouble", "NUMBER": "EDouble", "INT": "EInt", "BOOL": "EBoolean"}
_MANY = (MULT_ONEORMORE, MULT_ZEROORMORE)


def _classes(metamodel):
    """User rules of the grammar and, recursively, of the languages it references."""
    found = {
        name: cls
        for ns_name, namespace in metamodel.namespaces.items() if ns_name != "__base__"
        for name, cls in namespace.items()
        if getattr(cls, "_tx_type", None) in (RULE_COMMON, RULE_ABSTRACT)
    }
    for language in getattr(metamodel, "referenced_languages", {}).values():
        found.update(_classes(metamodel_for_language(language)))
    return found


def is_class(cls) -> bool:
    return getattr(cls, "_tx_type", None) in (RULE_COMMON, RULE_ABSTRACT)


def primitive_type(cls) -> str:
    """Ecore-like type name for a non-class attribute type (match rules map to strings)."""
    return _PRIMITIVES.get(cls.__name__, "EString")


def build_schema(metamodel, package: str) -> dict:
    classes = _classes(metamodel)
    supers = {name: [] for name in classes}
    for name, cls in classes.items():
        for sub in getattr(cls, "_tx_inh_by", None) or ():
            if sub.__name__ in supers:
                supers[sub.__name__].append(name)

    described = []
    for name, cls in classes.items():
        attrs, refs = [], []
        for attr_name, attr in cls._tx_attrs.items():
            many = attr.mult in _MANY
            if is_class(attr.cls):
                refs.append({
                    "name": attr_name, "target": attr.cls.__name__,
                    "many": many, "containment": bool(attr.cont),
                })
            else:
                attrs.append({"name": attr_name, "type": primitive_type(attr.cls), "many": many})
        described.append({
            "name": name,
            "abstract": cls._tx_type == RULE_ABSTRACT,
            "supers": supers[name],
            "attrs": attrs,
            "refs": refs,
        })
    return {"package": package, "classes": described}
