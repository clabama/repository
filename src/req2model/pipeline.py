"""Core pipeline: build prompt -> call LLM -> parse JSON output."""

import json

from req2model.models import Component


class LLMClient:
    """Simple interface for any LLM backend (fake, simulated, or real)."""

    def generate(self, prompt: str) -> str:
        raise NotImplementedError


def build_prompt(requirement: str, version: str = "v1") -> str:
    """Turn a requirement string into an LLM prompt."""
    cleaned = requirement.strip()
    if not cleaned:
        raise ValueError("Requirement must not be empty.")

    if version == "v1":
        return (
            "Extract the engineering component and its attributes from the requirement.\n"
            "Return ONLY valid JSON with fields 'component_name' and 'attributes' "
            "(a list of {'name': ..., 'type': ...}).\n"
            "Allowed types: Voltage, Mass, Capacity, Frequency, Power, Temperature, "
            "Real, Integer, Boolean, String.\n"
            "Include every stated attribute and do not invent extra ones.\n"
            f"Requirement: {cleaned}"
        )

    if version == "v2":
        # Shorter, vaguer prompt used later to demonstrate regression detection
        return (
            "Convert this requirement into JSON with component_name and attributes (name, type).\n"
            f"Requirement: {cleaned}"
        )

    raise ValueError(f"Unknown prompt version: {version}")


def parse_output(raw_text: str) -> Component:
    """Extract the JSON object from raw LLM text and validate it against Component."""
    start = raw_text.find("{")
    end = raw_text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("No JSON object found in LLM output.")

    data = json.loads(raw_text[start : end + 1])
    return Component.model_validate(data)


def extract_component(
    requirement: str,
    llm: LLMClient,
    prompt_version: str = "v1",
) -> Component:
    """Run the full pipeline: build prompt -> query LLM -> parse structured output."""
    prompt = build_prompt(requirement, version=prompt_version)
    raw_output = llm.generate(prompt)
    return parse_output(raw_output)


if __name__ == "__main__":
    import sys

    from req2model.llms import OllamaLLM
    from req2model.sysml import to_sysml, validate_sysml

    args = [a for a in sys.argv[1:] if a != "--sysml"]
    req_text = " ".join(args) or (
        "The battery pack shall be characterized by its capacity, its nominal voltage and its mass."
    )
    component = extract_component(req_text, llm=OllamaLLM())
    if "--sysml" in sys.argv[1:]:
        sysml_output = to_sysml(component)
        validate_sysml(sysml_output)
        print(sysml_output)
    else:
        print(component.model_dump_json(indent=2))
