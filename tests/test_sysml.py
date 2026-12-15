"""Dimension 3: SysML v2 rendering and model validation tests."""

import json
from pathlib import Path

import pytest

from req2model.models import Attribute, Component
from req2model.sysml import to_sysml, validate_sysml


def test_golden_dataset_renders_valid_sysml() -> None:
    cases = json.loads(Path("tests/eval_dataset.json").read_text(encoding="utf-8"))
    for case in cases:
        component = Component.model_validate(case["expected"])
        expected_names = [a.name for a in component.attributes]
        sysml_text = to_sysml(component)
        validate_sysml(sysml_text, required_attributes=expected_names)


def test_to_sysml_normalizes_spaces_and_camel_case() -> None:
    component = Component(
        component_name="Battery Pack",
        attributes=[
            Attribute(name="Nominal Voltage", type="Voltage"),
            Attribute(name="maxTemp", type="Temperature"),
        ],
    )
    sysml_text = to_sysml(component)
    assert "part def BatteryPack {" in sysml_text
    assert "attribute nominal_voltage : Voltage;" in sysml_text
    assert "attribute max_temp : Temperature;" in sysml_text
    validate_sysml(sysml_text, required_attributes=["nominal_voltage", "max_temp"])


@pytest.mark.parametrize(
    "broken_sysml",
    [
        "BatteryPack { attribute mass : Mass; }",
        "part def Battery Pack {\n    attribute mass : Mass;\n}",
        "part def BatteryPack {\n    attribute mass : Mass\n}",
        "part def BatteryPack {\n    attribute mass : Mass;",
    ],
)
def test_validate_sysml_rejects_invalid_syntax(broken_sysml: str) -> None:
    with pytest.raises(ValueError, match="syntax"):
        validate_sysml(broken_sysml)


def test_validate_sysml_rejects_unknown_type() -> None:
    bad_type = "part def BatteryPack {\n    attribute voltage : Volts;\n}"
    with pytest.raises(ValueError, match="type library"):
        validate_sysml(bad_type)


def test_validate_sysml_rejects_missing_required_attribute() -> None:
    incomplete = "part def BatteryPack {\n    attribute capacity : Capacity;\n}"
    with pytest.raises(ValueError, match="Missing required attributes"):
        validate_sysml(incomplete, required_attributes=["capacity", "mass"])
