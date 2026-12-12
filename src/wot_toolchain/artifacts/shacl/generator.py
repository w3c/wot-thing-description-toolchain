"""SHACL shapes generated from the RDF view of a schema."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from linkml.generators.shaclgen import ShaclGenerator
from linkml_runtime.linkml_model import ClassDefinition, SchemaDefinition, SlotDefinition
from linkml_runtime.linkml_model.meta import AnonymousClassExpression, AnonymousSlotExpression
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import OWL, RDF, SH, XSD
from rdflib.term import Node

from .rdf_view import rdf_view, with_flattened_subclasses
from ..jsonschema.annotations import ENUM_SUBSET_PARTITION, FORM_SUBSET
from ..owl.header import add_schema_metadata
from ...schema_utils import annotation_str_value, annotation_tag_value

JSON_ARRAY = r"^\s*\["
NON_EMPTY_JSON_ARRAY = r"^\s*\[\s*[^\]\s]"
WHOLE_VALUES = "SELECT $this ?value WHERE { $this $PATH ?value . FILTER (floor(?value) != ?value) }"
SLOT_CONDITION_CONNECTIVES = {"exactly_one_of": SH.xone, "any_of": SH["or"], "all_of": SH["and"]}


@dataclass
class WotShaclGenerator(ShaclGenerator):
    """LinkML's SHACL generator, emitting open shapes named after the classes they describe."""

    declared: SchemaView | None = None
    """The schema as written, where a class still has the identifier that tells a reference from a nested node."""

    @classmethod
    def from_schema(cls, schema: SchemaDefinition) -> WotShaclGenerator:
        """Build the generator for ``schema``."""
        generator = cls(rdf_view(schema), mergeimports=False, closed=False, suffix="Shape")
        generator.declared = SchemaView(with_flattened_subclasses(schema))
        return generator

    def as_graph(self) -> Graph:
        """Return the shapes, without one for ``linkml:Any``: "any value" constrains nothing."""
        graph = super().as_graph()
        for unconstrained in self.schemaview.all_classes().values():
            if unconstrained.class_uri == "linkml:Any":
                graph.remove((URIRef(self.schemaview.get_uri(unconstrained, expand=True) + self.suffix), None, None))
        self._target_document_roots_that_state_no_type(graph)
        self._check_each_node_against_the_class_its_value_names(graph)
        self._count_the_values_of_an_optional_property_only_when_stated(graph)
        self._hold_the_literal_of_free_json_values_to_an_array(graph)
        self._state_the_conditions_between_the_slots_of_a_class(graph)
        self._rule_out_the_values_a_slot_excludes(graph)
        self._admit_exactly_one_alternative_of_a_slot(graph)
        self._narrow_the_values_to_the_subset_a_slot_names(graph)
        self._hold_the_values_to_the_conditions_a_slot_puts_on_its_range(graph)
        self._hold_the_nodes_of_a_map_to_their_key(graph)
        self._name_the_nodes_a_slot_refers_to(graph)
        self._hold_a_number_to_the_whole_values_its_class_narrows_it_to(graph)
        # The header has no name: the schema names no shapes graph.
        add_schema_metadata(graph, self.schema, BNode())
        return graph

    def _schema_as_written(self) -> SchemaView:
        if self.declared is None:
            raise ValueError("the generator has no schema as written: build it with from_schema")
        return self.declared

    def _hold_a_number_to_the_whole_values_its_class_narrows_it_to(self, graph: Graph) -> None:
        """Reject a value with a fraction where a class narrows a slot to integers.

        The context gives the literal the datatype of the slot, whichever class uses it, so its datatype cannot tell.
        """
        written = self._schema_as_written()
        for _, slot, constraint in self._property_constraints(graph):
            declared = written.induced_slot(slot.name, slot.owner).range
            if declared == slot.range or not _is_integer(written, declared):
                continue
            check = BNode()
            graph.add((constraint, SH.sparql, check))
            graph.add((check, SH.message, Literal(f"The value of {slot.name} is a whole number in {slot.owner}.")))
            graph.add((check, SH.select, Literal(WHOLE_VALUES)))

    def _check_each_node_against_the_class_its_value_names(self, graph: Graph) -> None:
        """Check each node with a property whose value names a class against the shape of that class.

        A class that admits only its own name as the value of a property is told apart by that value. Its
        ``sh:targetClass`` finds no node, as the value is stated with that property and not with ``rdf:type``.
        """
        for shape, named_class in sorted(graph.subject_objects(SH.targetClass)):
            for constraint in graph.objects(shape, SH.property):
                path = graph.value(constraint, SH.path)
                if path is None or _admitted_values(graph, constraint) != [named_class]:
                    continue
                dispatch, other_value, unless = BNode(), BNode(), BNode()
                graph.add((dispatch, RDF.type, SH.NodeShape))
                graph.add((dispatch, SH.targetSubjectsOf, path))
                graph.add((other_value, SH.path, path))
                graph.add((other_value, SH.hasValue, named_class))
                graph.add((unless, SH["not"], other_value))
                alternatives = BNode()
                Collection(graph, alternatives, [unless, shape])
                graph.add((dispatch, SH["or"], alternatives))

    def _count_the_values_of_an_optional_property_only_when_stated(self, graph: Graph) -> None:
        """Let a node omit an optional property that has a least number of values.

        ``sh:minCount`` alone would make the property required.
        """
        for shape, slot, constraint in self._property_constraints(graph):
            stated = graph.value(constraint, SH.minCount)
            if slot.required or stated is None:
                continue
            graph.remove((constraint, SH.minCount, None))
            prop = URIRef(self.schemaview.get_uri(slot, expand=True))
            if _is_list(slot):
                # A list is one value however many members it has, so an empty one is stated and too short.
                enough = _property_shape(graph, self._path_to_member(graph, slot, slot.minimum_cardinality), SH.minCount, Literal(1))
            elif int(str(stated)) > 1:
                enough = _property_shape(graph, prop, SH.minCount, stated)
            else:
                continue
            absent = _property_shape(graph, prop, SH.maxCount, Literal(0))
            graph.add((shape, SH["or"], _shape_list(graph, [absent, enough])))

    def _hold_the_literal_of_free_json_values_to_an_array(self, graph: Graph) -> None:
        """Require a JSON array of the literal that holds the values of a multivalued slot ranging over any JSON value.

        The context reads such a slot as one ``rdf:JSON`` literal, so only the text of that literal tells its values.
        """
        view = self.schemaview
        for _, slot, constraint in self._property_constraints(graph):
            range_class = view.get_class(slot.range) if slot.range in view.all_classes() else None
            if not slot.multivalued or range_class is None or range_class.class_uri != "linkml:Any":
                continue
            least = slot.minimum_cardinality or 0
            if least > 1:
                raise ValueError(f"no SHACL for at least {least} values in the JSON literal of slot {slot.name!r}")
            graph.add((constraint, SH.datatype, RDF.JSON))
            graph.add((constraint, SH.pattern, Literal(NON_EMPTY_JSON_ARRAY if least else JSON_ARRAY)))

    def _rule_out_the_values_a_slot_excludes(self, graph: Graph) -> None:
        """Write the ``none_of`` of each slot into the constraint on its property."""
        for _, slot, constraint in self._property_constraints(graph):
            for excluded in slot.none_of:
                graph.add((constraint, *self._exclusion(graph, constraint, excluded)))

    def _exclusion(self, graph: Graph, constraint: Node, excluded: AnonymousSlotExpression) -> tuple[URIRef, Node]:
        """Return what rules out the value ``excluded`` names, in the form the constrained property gives it."""
        if excluded.equals_number is not None:
            # Below or above: a number is compared by value, where ``sh:hasValue`` compares its spelling.
            datatype = graph.value(constraint, SH.datatype)
            number = Literal(excluded.equals_number, datatype=str(datatype) if datatype else None)
            below, above = BNode(), BNode()
            graph.add((below, SH.maxExclusive, number))
            graph.add((above, SH.minExclusive, number))
            return SH["or"], _shape_list(graph, [below, above])
        if excluded.equals_string is None:
            raise ValueError("no SHACL for a none_of that states neither equals_string nor equals_number")
        names_a_node = graph.value(constraint, SH.nodeKind) == SH.IRI
        word = excluded.equals_string
        negated = BNode()
        graph.add((negated, SH.hasValue, URIRef(self.schemaview.expand_curie(word)) if names_a_node else Literal(word)))
        return SH["not"], negated

    def _admit_exactly_one_alternative_of_a_slot(self, graph: Graph) -> None:
        """Write the ``exactly_one_of`` of each slot into the constraint on its property."""
        for _, slot, constraint in self._property_constraints(graph):
            if slot.exactly_one_of:
                alternatives = [self._alternative(graph, alternative) for alternative in slot.exactly_one_of]
                graph.add((constraint, SH.xone, _shape_list(graph, alternatives)))

    def _narrow_the_values_to_the_subset_a_slot_names(self, graph: Graph) -> None:
        """Hold the nodes of a slot that names a subset to the enum values in that subset."""
        view = self.schemaview
        for _, slot, constraint in self._property_constraints(graph):
            subset = annotation_tag_value(slot, FORM_SUBSET)
            partition = annotation_tag_value(view.get_class(slot.range), ENUM_SUBSET_PARTITION) if subset else None
            if not partition:
                continue
            values = view.get_enum(partition["enum"]).permissible_values.values()
            terms = [URIRef(view.expand_curie(value.meaning)) for value in values if subset in value.in_subset]
            narrowed = view.induced_slot(partition["slot"], slot.range)
            graph.add((constraint, SH.property, _property_shape(graph, self._path_to_values(graph, narrowed), SH["in"], _shape_list(graph, terms))))

    def _hold_the_values_to_the_conditions_a_slot_puts_on_its_range(self, graph: Graph) -> None:
        """Hold the nodes of a slot with a ``range_expression`` to the slot conditions it states."""
        for _, slot, constraint in self._property_constraints(graph):
            if slot.range_expression:
                conditions = self._slot_conditions(graph, slot.range, slot.range_expression)
                for condition in graph.objects(conditions, SH.property):
                    graph.add((constraint, SH.property, condition))
                graph.remove((conditions, None, None))

    def _hold_the_nodes_of_a_map_to_their_key(self, graph: Graph) -> None:
        """Require of each node of a map the key JSON-LD gives it: an index property, or its identifier.

        A map nested in a map of the same term is keyed as the outer one, so any index property may hold the key.
        """
        view = self.schemaview
        constraints = self._property_constraints(graph)
        indexes = sorted({index for _, slot, _ in constraints if (index := self._map_annotation(slot, "jsonld_index"))})
        for _, slot, constraint in constraints:
            if self._map_annotation(slot, "jsonld_index"):
                keys = [_property_shape(graph, URIRef(view.expand_curie(index)), SH.minCount, Literal(1)) for index in indexes]
                graph.add((constraint, SH["or"], _shape_list(graph, keys)))
            if self._map_annotation(slot, "jsonld_container") == "@id":
                graph.set((constraint, SH.nodeKind, SH.IRI))

    def _name_the_nodes_a_slot_refers_to(self, graph: Graph) -> None:
        """Require an IRI of each node a slot refers to by the identifier of its class, not nests."""
        declared = self._schema_as_written()
        for shape, slot, constraint in self._property_constraints(graph):
            owner = next(name for name in self.schemaview.all_classes() if self._shape_of(name) == shape)
            written = declared.induced_slot(slot.name, owner)
            nests = any(e.inlined or e.inlined_as_list for e in (written, *written.any_of, *written.exactly_one_of))
            if written.range in declared.all_classes() and declared.get_identifier_slot(written.range) and not nests:
                graph.set((constraint, SH.nodeKind, SH.IRI))

    def _map_annotation(self, slot: SlotDefinition, key: str) -> str | None:
        """Return the annotation ``key`` of ``slot``, from its definition when the usage in a class states others."""
        return annotation_str_value(slot, key) or annotation_str_value(self.schemaview.get_slot(slot.name), key)

    def _alternative(self, graph: Graph, alternative: AnonymousSlotExpression) -> Node:
        """Return a shape for the range ``alternative`` names."""
        shape = BNode()

        def state(predicate: URIRef, value: Node | None) -> None:
            if value is not None:
                graph.add((shape, predicate, value))

        if alternative.range in self.schemaview.all_types():
            self._add_type(state, alternative.range)
        elif alternative.range in self.schemaview.all_classes():
            self._add_class(state, alternative.range)
        else:
            raise ValueError(f"no SHACL for an alternative of range {alternative.range!r}")
        return shape

    def _property_constraints(self, graph: Graph) -> list[tuple[URIRef, SlotDefinition, Node]]:
        """Return each class shape with a slot of the class and the constraint the shape puts on its property."""
        view = self.schemaview
        found = []
        for name in view.all_classes():
            shape = self._shape_of(name)
            constraints = {_walked(graph, path): c for c in graph.objects(shape, SH.property) for path in graph.objects(c, SH.path)}
            for slot in view.class_induced_slots(name):
                if (constraint := constraints.get(URIRef(view.get_uri(slot, expand=True)))) is not None:
                    found.append((shape, slot, constraint))
        return found

    def _state_the_conditions_between_the_slots_of_a_class(self, graph: Graph) -> None:
        """Write the ``exactly_one_of``, ``any_of``, ``all_of``, ``none_of`` and ``rules`` of each class into its shape."""
        view = self.schemaview
        for name, cls in view.all_classes().items():
            shape = self._shape_of(name)
            for connective, predicate in SLOT_CONDITION_CONNECTIVES.items():
                branches = [self._slot_conditions(graph, name, branch) for branch in getattr(cls, connective)]
                if branches:
                    graph.add((shape, predicate, _shape_list(graph, branches)))
            for branch in cls.none_of:
                graph.add((shape, SH["not"], self._slot_conditions(graph, name, branch)))
            for rule in cls.rules:
                unmet = BNode()
                graph.add((unmet, SH["not"], self._slot_conditions(graph, name, rule.preconditions)))
                met = self._slot_conditions(graph, name, rule.postconditions)
                graph.add((shape, SH["or"], _shape_list(graph, [unmet, met])))

    def _slot_conditions(self, graph: Graph, class_name: str, expression: AnonymousClassExpression) -> BNode:
        view = self.schemaview
        node = BNode()
        for slot_name, condition in expression.slot_conditions.items():
            slot = view.induced_slot(slot_name, class_name)
            stated = {key for key, value in vars(condition).items() if value not in (None, [], {}, False)} - {"name"}
            if not stated or stated - {"required", "equals_string"}:
                raise ValueError(f"{class_name}: no SHACL for the condition {sorted(stated)} on slot {slot_name!r}")
            if condition.required:
                graph.add((node, SH.property, _property_shape(graph, URIRef(view.get_uri(slot, expand=True)), SH.minCount, Literal(1))))
            if condition.equals_string is not None:
                values = self._path_to_values(graph, slot)
                graph.add((node, SH.property, _property_shape(graph, values, SH.hasValue, Literal(condition.equals_string))))
        return node

    def _path_to_member(self, graph: Graph, slot: SlotDefinition, position: int) -> Node:
        """Return the path from a node to the member at ``position`` of the list ``slot`` holds, counted from one.

        A list has that many members when the path arrives: the members a path finds are a set, not a length.
        """
        prop = URIRef(self.schemaview.get_uri(slot, expand=True))
        return _shape_list(graph, [prop, *[RDF.rest] * (position - 1), RDF.first])

    def _path_to_values(self, graph: Graph, slot: SlotDefinition) -> Node:
        """Return the path from a node to the values of ``slot``: its property, or through the list that holds them."""
        prop = URIRef(self.schemaview.get_uri(slot, expand=True))
        if not _is_list(slot):
            return prop
        rest = BNode()
        graph.add((rest, SH.zeroOrMorePath, RDF.rest))
        return _shape_list(graph, [prop, rest, RDF.first])

    def _shape_of(self, class_name: str) -> URIRef:
        return URIRef(self.schemaview.get_uri(class_name, expand=True) + self.suffix)

    def _target_document_roots_that_state_no_type(self, graph: Graph) -> None:
        """Let the shape of a root class also target each node with a property that only this class has.

        Only a property of the schema's own vocabulary counts: a borrowed one, such as ``dct:license``,
        describes other things too in a graph that holds more than the document.
        """
        view = self.schemaview
        own_vocabulary = view.schema.prefixes[view.schema.default_prefix].prefix_reference
        properties = {
            name: {URIRef(view.get_uri(slot, expand=True)) for slot in view.class_induced_slots(name)}
            for name in view.all_classes()
        }
        for name, cls in view.all_classes().items():
            if not cls.tree_root:
                continue
            of_other_classes = set().union(*(found for other, found in properties.items() if other != name))
            shape = URIRef(view.get_uri(cls, expand=True) + self.suffix)
            for only_here in sorted(properties[name] - of_other_classes):
                if only_here.startswith(own_vocabulary):
                    graph.add((shape, SH.targetSubjectsOf, only_here))

    def _add_class(self, func: Callable[..., None], r: str) -> None:
        """Point at the shape of class ``r``; ``sh:class`` would demand an ``rdf:type`` nested nodes do not state."""
        range_class = self.schemaview.get_class(r)
        if range_class.class_uri != "linkml:Any":
            func(SH.node, URIRef(self.schemaview.get_uri(range_class, expand=True) + self.suffix))

    def _add_type(self, func: Callable[..., None], r: str) -> None:
        """State the type ``r`` with the bounds it declares, which LinkML leaves out."""
        super()._add_type(func, r)
        bounded = self.schemaview.induced_type(r)
        for bound, declared in ((SH.minInclusive, bounded.minimum_value), (SH.maxInclusive, bounded.maximum_value)):
            if declared is not None:
                func(bound, Literal(declared))

    def _build_ignored_properties(self, g: Graph, c: ClassDefinition) -> None:
        """Emit no ``sh:ignoredProperties``: it only has meaning on a closed shape."""


def _is_list(slot: SlotDefinition) -> bool:
    """Return whether the values of ``slot`` are the members of one RDF list."""
    return bool(slot.multivalued and slot.list_elements_ordered)


def _walked(graph: Graph, path: Node) -> Node:
    """Return the property ``path`` starts with: the path itself, or the one whose list it walks."""
    return graph.value(path, RDF.first) or path


def _admitted_values(graph: Graph, constraint: Node) -> list[Node]:
    """Return the values ``sh:in`` admits, stated on ``constraint`` or as the only branch of its ``sh:or``."""
    holder = constraint
    if branches := graph.value(constraint, SH["or"]):
        only = list(Collection(graph, branches))
        if len(only) != 1:
            return []
        holder = only[0]
    members = graph.value(holder, SH["in"])
    return list(Collection(graph, members)) if members else []


def _property_shape(graph: Graph, path: Node, constraint: URIRef, value: Node) -> BNode:
    node = BNode()
    graph.add((node, SH.path, path))
    graph.add((node, constraint, value))
    return node


def _shape_list(graph: Graph, shapes: Sequence[Node]) -> BNode:
    head = BNode()
    Collection(graph, head, list(shapes))
    return head


def _is_integer(view: SchemaView, range_name: str | None) -> bool:
    """Return whether ``range_name`` is a type whose values are ``xsd:integer`` numbers."""
    return range_name in view.all_types() and URIRef(view.expand_curie(view.induced_type(range_name).uri)) == XSD.integer
