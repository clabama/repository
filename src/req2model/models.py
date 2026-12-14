"""Data model (contract) for structured engineering components."""

from typing import Literal

from pydantic import BaseModel, Field

AllowedType = Literal[
    "Voltage",
    "Mass",
    "Capacity",
    "Frequency",
    "Power",
    "Temperature",
    "Real",
    "Integer",
    "Boolean",
    "String",
]


class Attribute(BaseModel):
    name: str = Field(min_length=1)
    type: AllowedType


class Component(BaseModel):
    component_name: str = Field(min_length=1)
    attributes: list[Attribute] = Field(min_length=1)
