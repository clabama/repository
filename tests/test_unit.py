"""Deterministic unit tests for prompt building, JSON parsing, and pipeline flow."""

import json

import pytest
from pydantic import ValidationError

from req2model.pipeline import LLMClient, build_prompt, extract_component, parse_output


class FakeLLM(LLMClient):
    """Simple deterministic fake returning a fixed string for unit tests."""

    def __init__(self, response: str) -> None:
        self.response = response

    def generate(self, prompt: str) -> str:
        return self.response


def test_build_prompt_v1_and_v2() -> None:
    req = "The battery pack shall specify capacity and mass."
    p1 = build_prompt(req, version="v1")
    p2 = build_prompt(req, version="v2")

    assert req in p1
    assert "Allowed types:" in p1
    assert req in p2
    assert "Allowed types:" not in p2


def test_build_prompt_rejects_empty_input() -> None:
    with pytest.raises(ValueError):
        build_prompt("   ")


def test_build_prompt_rejects_unknown_version() -> None:
    with pytest.raises(ValueError):
        build_prompt("The sensor measures temperature.", version="v3")


def test_parse_output_clean_and_fenced_json() -> None:
    clean = '{"component_name": "BatteryPack", "attributes": [{"name": "mass", "type": "Mass"}]}'
    fenced = f"Sure! Here is the model:\n```json\n{clean}\n```\nDone."

    assert parse_output(clean).component_name == "BatteryPack"
    assert parse_output(fenced).attributes[0].type == "Mass"


def test_parse_output_rejects_missing_or_broken_json() -> None:
    with pytest.raises(ValueError):
        parse_output("Sorry, I could not find a component.")

    with pytest.raises(json.JSONDecodeError):
        parse_output('{"component_name": "BatteryPack", "attributes": [}')


def test_parse_output_rejects_invalid_schema() -> None:
    unknown_type = (
        '{"component_name": "BatteryPack", "attributes": [{"name": "v", "type": "Volts"}]}'
    )
    empty_attrs = '{"component_name": "BatteryPack", "attributes": []}'

    with pytest.raises(ValidationError):
        parse_output(unknown_type)

    with pytest.raises(ValidationError):
        parse_output(empty_attrs)


def test_extract_component_with_fake_llm() -> None:
    fake = FakeLLM(
        '{"component_name": "SignalGenerator", '
        '"attributes": [{"name": "frequency", "type": "Frequency"}]}'
    )
    component = extract_component("The signal generator defines a frequency.", llm=fake)

    assert component.component_name == "SignalGenerator"
    assert len(component.attributes) == 1
    assert component.attributes[0].name == "frequency"
    assert component.attributes[0].type == "Frequency"
