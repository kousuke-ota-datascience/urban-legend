"""Derive the Codex response shape from the canonical Review schemas."""

from __future__ import annotations

from typing import Any, Mapping

from src.reviewing.review_writer import RESERVED_FIELDS, SCHEMAS, SEMANTIC_GATE_CATEGORIES


def _object(properties: dict) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _response_shape(node: Mapping, schemas: Mapping, filename: str) -> dict:
    if "$ref" in node:
        ref_file, separator, pointer = node["$ref"].partition("#/$defs/")
        if not separator or not pointer or "/" in pointer:
            raise ValueError(f"Unsupported Review schema reference: {node['$ref']}")
        filename = ref_file or filename
        return _response_shape(schemas[filename]["$defs"][pointer], schemas, filename)

    kind = node["type"]
    if kind == "object":
        properties = {}
        for name, child in node["properties"].items():
            shape = _response_shape(child, schemas, filename)
            properties[name] = (
                shape if name in node.get("required", ()) else {"anyOf": [shape, {"type": "null"}]}
            )
        return _object(properties)
    if kind == "array":
        return {"type": kind, "items": _response_shape(node["items"], schemas, filename)}
    if kind not in {"string", "integer", "number", "boolean"}:
        raise ValueError(f"Unsupported Review schema type: {kind!r}")
    return {key: node[key] for key in ("type", "enum") if key in node}


def review_response_schema(schemas: Mapping) -> dict:
    """Constrain JSON structure while leaving the canonical writer to validate it."""
    reviews = {}
    for artifact, filename in SCHEMAS.items():
        source = schemas[filename]
        properties = {name: body for name, body in source["properties"].items() if name not in RESERVED_FIELDS}
        required = [name for name in source["required"] if name not in RESERVED_FIELDS]
        checks = properties["checks"]
        gate, _ = SEMANTIC_GATE_CATEGORIES[artifact]
        properties["checks"] = {**checks, "required": [*checks["required"], gate]}
        reviews[artifact] = _response_shape(
            {"type": "object", "properties": properties, "required": required}, schemas, filename,
        )
    return _object({"reviews": _object(reviews)})


def omit_optional_nulls(value: Any, schema: Mapping) -> Any:
    """Translate the transport representation of omitted fields for the writer."""
    if "anyOf" in schema and value is not None:
        return omit_optional_nulls(value, schema["anyOf"][0])
    if schema.get("type") == "object" and isinstance(value, dict):
        fields = schema["properties"]
        return {
            name: omit_optional_nulls(child, fields.get(name, {}))
            for name, child in value.items()
            if child is not None or "anyOf" not in fields.get(name, {})
        }
    if schema.get("type") == "array" and isinstance(value, list):
        return [omit_optional_nulls(item, schema["items"]) for item in value]
    return value



def reconciliation_response_schema(schemas: Mapping) -> dict:
    """Strict phase-2 transport: nullable changed bodies, explicit outcomes."""
    reviews = review_response_schema(schemas)["properties"]["reviews"]["properties"]
    string = {"type": "string"}
    nullable = lambda shape: {"anyOf": [shape, {"type": "null"}]}
    return _object({
        "review_changes": _object({a: nullable(shape) for a, shape in reviews.items()}),
        "history_assessment": _object({a: string for a in reviews}),
        "challenge_outcomes": {
            "type": "array",
            "items": _object({
                "artifact": {"type": "string", "enum": ["00", "10", "20"]},
                "finding_id": string,
                "outcome": {"type": "string", "enum": [
                    "UPHELD", "REVISED", "WITHDRAWN", "RESOLVED_BY_CHANGE", "UNRESOLVED"
                ]},
                "reason": string,
                "final_ref": nullable(string),
            }),
        },
    })


def omit_reconciliation_nulls(value: Mapping, schemas: Mapping) -> dict:
    """Only omit optional body fields; explicit final_ref=null is meaningful."""
    shapes = review_response_schema(schemas)["properties"]["reviews"]["properties"]
    return {
        **value,
        "review_changes": {
            a: omit_optional_nulls(body, shapes[a])
            for a, body in value["review_changes"].items() if body is not None
        },
    }
