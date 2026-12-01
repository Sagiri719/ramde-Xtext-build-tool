"""textX language entry points generated from the DSL registry."""
from __future__ import annotations

from pathlib import Path

from textx import TextXError, language, language_descriptions, metamodel_from_file
from textx.registration import clear_language_registrations, register_language

from . import paths
from .dsl import DSL_REGISTRY

_loaded_metamodels_dir: Path | None = None


def configure_metamodels(directory: Path | None) -> None:
    global _loaded_metamodels_dir
    paths.set_metamodels_dir(directory)
    if _loaded_metamodels_dir is not None and paths.metamodels_dir() != _loaded_metamodels_dir:
        registered = list(language_descriptions().values())
        clear_language_registrations()
        descriptions = language_descriptions()
        for description in registered:
            if description.name.lower() not in descriptions:
                register_language(description)
        from .data.ucdsl import clear_cache
        clear_cache()
        _loaded_metamodels_dir = None


def _language_entry_point(spec):
    def metamodel_factory():
        global _loaded_metamodels_dir
        directory = paths.metamodels_dir()
        grammar = directory / spec.grammar
        if not grammar.is_file():
            raise TextXError(
                f"Grammar not found: {grammar}. Pass --metamodel-dir or set "
                f"{paths.ENV_METAMODELS_DIR}."
            )
        # Match keywords as whole words, so enum literal LOW cannot match LOWER.
        metamodel = metamodel_from_file(
            str(grammar), autokwd=True
        )
        spec.configure(metamodel)
        _loaded_metamodels_dir = directory
        return metamodel

    metamodel_factory.__doc__ = spec.description
    return language(spec.name, spec.pattern)(metamodel_factory)


for _spec in DSL_REGISTRY.values():
    globals()[_spec.name] = _language_entry_point(_spec)

