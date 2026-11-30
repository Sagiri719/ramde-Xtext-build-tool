"""Built-in DSL extensions and their registry."""

__all__ = ["DSL_REGISTRY", "dsl_for_model"]


def __getattr__(name):
	if name in __all__:
		from ....project.src.core.dsl import registry

		return getattr(registry, name)
	raise AttributeError(f"module {__name__!r} has no attribute {name!r}")