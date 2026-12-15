"""Minimal SysML v2 renderer and model validator (syntax, type library, completeness)."""

import re
from typing import get_args

from req2model.models import AllowedType, Component

# Single source of truth: pulls ("Voltage", "Mass", ...) directly from AllowedType
VALID_TYPES: set[str] = set(get_args(AllowedType))

_HEADER_RE = re.compile(r"^part\s+def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{$")
_ATTR_RE = re.compile(r"^attribute\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*([A-Za-z_][A-Za-z0-9_]*)\s*;$")


def _to_snake_id(name: str) -> str:
    """Turn 'Nominal Voltage' or 'nominalVoltage' into a valid SysML snake_case identifier."""
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name.strip())
    return re.sub(r"[^a-z0-9_]+", "_", s.lower()).strip("_")


def to_sysml(component: Component) -> str:
    """Render a validated Component as a SysML v2 'part def' text block."""
    part_name = re.sub(r"\W+", "", component.component_name)
    if not part_name or part_name[0].isdigit():
        part_name = f"Part_{part_name}"

    lines = [f"part def {part_name} {{"]
    for attr in component.attributes:
        lines.append(f"    attribute {_to_snake_id(attr.name)} : {attr.type};")
    lines.append("}")
    return "\n".join(lines)


def validate_sysml(
    sysml_text: str,
    required_attributes: list[str] | None = None,
) -> None:
    """Check SysML v2 syntax, engineering type library membership, and required attributes."""
    lines = [line.strip() for line in sysml_text.strip().splitlines() if line.strip()]
    if len(lines) < 3:
        raise ValueError("Invalid SysML syntax: expected 'part def Name { ... }' with attributes.")

    if not _HEADER_RE.match(lines[0]) or lines[-1] != "}":
        raise ValueError("Invalid SysML syntax: malformed 'part def' header or closing brace.")

    found_attrs: set[str] = set()
    for line in lines[1:-1]:
        match = _ATTR_RE.match(line)
        if not match:
            raise ValueError(f"Invalid SysML attribute syntax: '{line}'")

        attr_name, type_name = match.group(1), match.group(2)
        if type_name not in VALID_TYPES:
            raise ValueError(f"Type '{type_name}' is not in the engineering type library.")
        found_attrs.add(_to_snake_id(attr_name))

    if required_attributes is not None:
        missing = [req for req in required_attributes if _to_snake_id(req) not in found_attrs]
        if missing:
            raise ValueError(f"Missing required attributes in SysML model: {missing}")
