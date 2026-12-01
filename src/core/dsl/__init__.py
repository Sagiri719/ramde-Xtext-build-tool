"""Built-in DSL extensions and their registry."""
from importlib import import_module

__all__ = ["DSL_REGISTRY", "dsl_for_model"]


def __getattr__(name):
    if name in __all__:
        registry = import_module(".registry", __name__)
        return getattr(registry, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")