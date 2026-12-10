"""What the classes of a merged schema say about the JSON nodes and maps that slots hold."""

from linkml_runtime.linkml_model.meta import ClassDefinitionName, EnumDefinition, SchemaDefinition, SlotDefinition


def class_ranges(schema: SchemaDefinition, slot: SlotDefinition) -> list[str]:
    """Return the classes among the ranges of ``slot`` and of its alternatives."""
    expressions = [slot, *slot.any_of, *slot.exactly_one_of, *slot.all_of]
    return [expression.range for expression in expressions if expression.range in schema.classes]


def lineage(schema: SchemaDefinition, class_name: str) -> set[str]:
    """Return ``class_name`` and the classes it inherits from."""
    found: set[str] = set()
    pending: list[str | ClassDefinitionName] = [class_name]
    while pending:
        name = str(pending.pop())
        if name not in found:
            found.add(name)
            parent = schema.classes[name]
            pending.extend([*parent.mixins, *([parent.is_a] if parent.is_a else [])])
    return found


def with_descendants(schema: SchemaDefinition, class_names: list[str]) -> set[str]:
    """Return the classes a node declared as one of ``class_names`` can be.

    JSON nodes carry no class, so a node is any descendant of its declared class, and a class that
    mixes another one in is any descendant of that mixin too.
    """
    found: set[str] = set()
    pending = list(class_names)
    while pending:
        ancestor = pending.pop()
        for name in map(str, schema.classes):
            if name not in found and ancestor in lineage(schema, name):
                found.add(name)
                pending.extend(map(str, schema.classes[name].mixins))
    return found


def has_identifier(schema: SchemaDefinition, class_name: str) -> bool:
    """Return whether a slot of ``class_name`` is its identifier."""
    return any(schema.slots[name].identifier for name in schema.classes[class_name].slots)


def node_ranges(schema: SchemaDefinition, slot: SlotDefinition) -> list[str]:
    """Return the classes whose nodes ``slot`` holds itself; a node referred to by its name is held elsewhere."""
    holders = (slot, *slot.any_of, *slot.exactly_one_of)
    embeds = any(holder.inlined or holder.inlined_as_list for holder in holders)
    return [name for name in class_ranges(schema, slot) if embeds or not has_identifier(schema, name)]


def is_attribute(schema: SchemaDefinition, slot: SlotDefinition) -> bool:
    """Tell whether a class states ``slot`` itself, under the JSON key that the slot has."""
    owner = schema.classes.get(slot.owner)
    if owner is None or slot.usage_slot_name:
        return False
    key = slot.alias or slot.name
    return any((attribute.alias or name) == key for name, attribute in owner.attributes.items())


def declared_slot_uri(schema: SchemaDefinition, slot: SlotDefinition) -> str | None:
    """Return the ``slot_uri`` that the schema states for an attribute; LinkML fills in a default otherwise."""
    owner = schema.classes.get(slot.owner)
    attribute = owner.attributes.get(slot.alias or slot.name) if owner else None
    return attribute.slot_uri if attribute else None


def is_map_key(schema: SchemaDefinition, identifier: SlotDefinition) -> bool:
    """Return whether a slot holds the class of ``identifier`` as a map keyed by that identifier."""
    return any(
        slot.multivalued and slot.inlined and not slot.inlined_as_list and identifier.owner in lineage(schema, range_)
        for slot in schema.slots.values()
        for range_ in class_ranges(schema, slot)
    )


def holds_array(schema: SchemaDefinition, slot: SlotDefinition) -> bool:
    """Return whether ``slot`` holds a JSON array: on its own, as one of its alternatives, or as a class refines it."""
    name = slot.usage_slot_name or slot.name
    stated = [slot, *filter(None, [schema.slots.get(name)])]
    for cls in schema.classes.values():
        stated.extend(filter(None, [cls.slot_usage.get(name), cls.attributes.get(name)]))
    return any(
        expression.multivalued
        for statement in stated
        for expression in (statement, *statement.any_of, *statement.exactly_one_of)
    )


def value_aliases(enum: EnumDefinition) -> dict[str, str]:
    """Return the term per value of ``enum`` that names its ``meaning``, or nothing unless every value has one."""
    values = enum.permissible_values.values()
    return {str(value.text): str(value.meaning) for value in values} if all(v.meaning for v in values) else {}
