"""Turtle serializer that writes the header of a shapes graph first."""

from rdflib.namespace import OWL, RDFS
from rdflib.plugins.serializers.turtle import TurtleSerializer


class WotShapesTurtleSerializer(TurtleSerializer):
    short_name = "wot-shapes-turtle"
    topClasses = [OWL.Ontology, RDFS.Class]
