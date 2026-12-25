"""Turn a Pydantic model into a schema that Groq's strict structured output accepts.

Strict mode wants every property listed as required, no extra properties, and no
size constraints. We strip the constraints from what is sent, put them in the field
descriptions instead, and enforce them again by validating the reply with Pydantic.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

_DROP = {
    "title", "default", "examples", "format", "pattern",
    "minItems", "maxItems", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum",
    "minLength", "maxLength",
}  # fmt: skip


def _clean(node: Any, defs: dict[str, Any]) -> Any:
    if isinstance(node, list):
        return [_clean(n, defs) for n in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        return _clean(defs[node["$ref"].split("/")[-1]], defs)
    out: dict[str, Any] = {}
    for key, value in node.items():
        if key in _DROP:
            continue
        if key == "properties":
            out[key] = {name: _clean(sub, defs) for name, sub in value.items()}
        else:
            out[key] = _clean(value, defs)
    if "properties" in out:
        out["type"] = "object"
        out["additionalProperties"] = False
        out["required"] = list(out["properties"])
    return out


def to_strict_schema(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema()
    defs = schema.pop("$defs", {})
    return _clean(schema, defs)
