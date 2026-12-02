"""Root and scoped term definitions for JSON keys that mean different things in different classes."""

from collections.abc import Callable, Iterable
from copy import deepcopy
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from linkml_runtime.linkml_model.meta import SchemaDefinition

from ...errors import SchemaError
from .classes import is_attribute, node_ranges, with_descendants
from .terms import Definition, Term


@dataclass
class TermScopes:
    """Places the terms of the slots of a merged schema in the root context and in scoped contexts."""

    schema: SchemaDefinition
    # The term of each slot, by slot name.
    terms: dict[str, Term]
    # The names of the classes whose instances are nodes, in schema order.
    node_classes: list[str]
    # Returns the IRI of a compact IRI.
    expand: Callable[[str], str]
    # Returns whether the context leaves out the element with the given IRI.
    is_left_out: Callable[[str], bool]

    def root_terms(self, root_classes: list[str], map_key_terms: Iterable[Term]) -> dict[str, Definition]:
        """Return the terms that hold wherever no scoped context says otherwise.

        ``root_classes`` are the classes of the node that a document starts with; ``map_key_terms`` are the
        terms of no class that name the keys of a map.
        """
        by_key: dict[str, list[Term]] = {}
        for terms in self._terms_of_classes.values():
            for key, term in terms.items():
                by_key.setdefault(key, []).append(term)
        ambiguous = self._scope(with_descendants(self.schema, root_classes), own_only=True)
        for term in map_key_terms:
            by_key.setdefault(term.key, []).append(term)
        terms_by_key = {
            key: ambiguous.get(key, terms)
            for key, terms in by_key.items()
            if key not in self._ambiguous_keys or key in ambiguous
        } | {key: terms for key, terms in ambiguous.items() if key not in by_key}
        defined = {
            key: self._define(terms, {}, ())
            for key, terms in terms_by_key.items()
            if not self.is_left_out(terms[0].meaning)
        }
        named = _map_keys_named(defined)
        return defined | {
            term.key: self._define([term], {}, ())
            for term in map_key_terms
            if term.key in named and term.key not in defined
        }

    @cached_property
    def _terms_of_classes(self) -> dict[str, dict[str, Term]]:
        """The term per JSON key of each class whose instances are nodes; what a class states beats what it refines."""
        result: dict[str, dict[str, Term]] = {}
        for name in self.node_classes:
            terms = result.setdefault(name, {})
            for term in (self.terms[slot] for slot in self.schema.classes[name].slots if slot in self.terms):
                held = terms.get(term.key)
                if held is None or (held.refines and not term.refines):
                    terms[term.key] = term
                elif held.meaning != term.meaning and held.refines == term.refines:
                    raise SchemaError(
                        f"class {name!r} has the key {term.key!r} twice, as {held.meaning!r} and as {term.meaning!r}."
                    )
        return result

    @cached_property
    def _ambiguous_keys(self) -> frozenset[str]:
        """The JSON keys that mean one thing in one class and another thing in another class."""
        meanings: dict[str, set[str]] = {}
        for terms in self._terms_of_classes.values():
            for key, term in terms.items():
                meanings.setdefault(key, set()).add(term.meaning)
        return frozenset(key for key, found in meanings.items() if len(found) > 1)

    def _define(self, terms: list[Term], enclosing: dict[str, str], path: tuple[tuple[str, str], ...]) -> Definition:
        """Return the definition of the key that ``terms`` share, with a scoped context for the nodes it holds.

        ``enclosing`` gives the meaning of each ambiguous key in the scoped context that this definition goes
        into; a context that says nothing new is left out, because a scoped context also holds for nested nodes.
        """
        first = next((term for term in terms if not term.refines), terms[0])
        if isinstance(first.definition, str):
            return first.definition
        definition = deepcopy(first.definition)
        if "@index" in definition:
            definition["@index"] = self._map_key_term(first, str(definition["@index"])).key
        held = [name for term in terms for name in node_ranges(self.schema, term.slot)]
        scope = self._scope(with_descendants(self.schema, held))
        meanings = {key: scoped[0].meaning for key, scoped in scope.items()}
        if meanings.items() <= enclosing.items():
            return definition
        step = (first.key, first.meaning)
        if step in path:
            raise SchemaError(
                f"key {first.key!r} ({first.meaning}) holds nodes that hold it again with other meanings of "
                f"{sorted(meanings)}; no scoped context can state both."
            )
        nested = {key: self._define(scoped, meanings, (*path, step)) for key, scoped in scope.items()}
        nested |= _own_map_key_kept(first.key, definition, nested)
        definition["@context"] = {**dict(definition.get("@context", {})), **nested}  # type: ignore[call-overload]
        return definition

    def _scope(self, class_names: set[str], *, own_only: bool = False) -> dict[str, list[Term]]:
        """Return the terms per ambiguous key that nodes of ``class_names`` need; a key gets one meaning.

        ``own_only`` drops the terms that the context leaves out, which a context of own terms never states.

        Where a class states a key as its own attribute against a slot that the other classes share, the shared
        slot gets the key and the attribute gets no term.
        """
        scope: dict[str, list[Term]] = {}
        for name in sorted(class_names & self._terms_of_classes.keys()):
            for key, term in self._needs(name).items():
                if own_only and self.is_left_out(term.meaning):
                    continue
                held = scope.setdefault(key, [term])
                if held[0].meaning == term.meaning:
                    held.extend([term] if term not in held else [])
                elif is_attribute(self.schema, term.slot) != is_attribute(self.schema, held[0].slot):
                    if is_attribute(self.schema, held[0].slot):
                        scope[key] = [term]
                else:
                    raise SchemaError(
                        f"key {key!r} means {held[0].meaning!r} in class {held[0].slot.owner!r} and {term.meaning!r} "
                        f"in class {name!r}, and one slot can hold both classes; no scoped context can state both."
                    )
        return scope

    def _needs(self, class_name: str) -> dict[str, Term]:
        """Return the ambiguous keys of ``class_name``, and those that name the keys of the maps it holds."""
        terms = self._terms_of_classes[class_name]
        needs = {key: term for key, term in terms.items() if key in self._ambiguous_keys}
        for term in terms.values():
            if isinstance(term.definition, dict) and "@index" in term.definition:
                map_key = self._map_key_term(term, str(term.definition["@index"]))
                if map_key.key in self._ambiguous_keys:
                    if needs.setdefault(map_key.key, map_key).meaning != map_key.meaning:
                        raise SchemaError(
                            f"class {class_name!r}: the map {term.key!r} is keyed by {map_key.key!r} "
                            f"({map_key.meaning}), but the class has that key as {needs[map_key.key].meaning!r}."
                        )
        return needs

    def _map_key_term(self, term: Term, index: str) -> Term:
        """Return the term of the property ``index``, which coerces the keys of the map ``term``."""
        iri = self.expand(index)
        found = {
            candidate.key: candidate
            for candidate in self.terms.values()
            if candidate.meaning == iri and isinstance(candidate.definition, dict)
        }
        if len(found) != 1:
            raise SchemaError(
                f"term {term.key!r}: jsonld_index {index!r} must be the slot_uri of slots under one name that "
                f"hold the key of a map; found {sorted(found) or 'none'}."
            )
        return next(iter(found.values()))


def _map_keys_named(definitions: dict[str, Definition]) -> set[str]:
    """Return the keys that ``definitions`` name as map keys, at any depth; a context must define each of them."""
    named: set[str] = set()
    for definition in definitions.values():
        if isinstance(definition, dict):
            named |= {str(definition["@index"])} if "@index" in definition else set()
            named |= _map_keys_named(definition.get("@context", {}))  # type: ignore[arg-type]
    return named


def _own_map_key_kept(key: str, definition: dict[str, Any], nested: dict[str, Definition]) -> dict[str, Definition]:
    """Return the nested definition of ``key`` that keeps the map key of ``definition`` for its own map.

    A processor reads the map key of a term from the scoped context of that term, so a nested definition of
    the same key with another map key would name the entries of the outer map; it moves one context deeper.
    """
    inner = nested.get(key)
    if not isinstance(inner, dict) or "@index" not in definition or "@index" not in inner:
        return {}
    if inner["@index"] == definition["@index"]:
        return {}
    deeper = {**dict(inner.get("@context", {})), key: inner}  # type: ignore[call-overload]
    return {key: {**inner, "@index": definition["@index"], "@context": deeper}}
