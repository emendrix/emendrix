"""The tool schemas as published: pydantic's generated `title` keywords left out.

Pydantic names every property and every model in a schema with a `title` that repeats the name
it sits under, and `tools/list` carries sixteen tools' input and output schemas, so the titles
are bytes a client reads for nothing. Only the published copy is slimmed: arguments and results
are validated against the pydantic models, never against this copy, so no answer changes.

Only the schema keyword is removed. A property that is itself named `title` keeps its name in
its `properties` map, and values that are data rather than schemas (`default`, `const`, `enum`,
`examples`) are left as written.
"""

from __future__ import annotations

from typing import Any, Final

from mcp.types import Tool

__all__ = ["slim_schema", "slim_tool"]

_NAMED: Final = frozenset(
    {"properties", "patternProperties", "$defs", "definitions", "dependentSchemas"}
)
"""Keywords whose value maps a name to a schema."""

_ONE: Final = frozenset(
    {
        "items",
        "additionalProperties",
        "additionalItems",
        "not",
        "if",
        "then",
        "else",
        "contains",
        "propertyNames",
        "unevaluatedItems",
        "unevaluatedProperties",
    }
)
"""Keywords whose value is one schema."""

_MANY: Final = frozenset({"anyOf", "allOf", "oneOf", "prefixItems"})
"""Keywords whose value is a list of schemas."""


def slim_schema(schema: Any) -> Any:
    """`schema` without the `title` keyword at any depth; anything that is not a schema object,
    such as `true`, is returned as it is."""
    if not isinstance(schema, dict):
        return schema
    slimmed: dict[str, Any] = {}
    for keyword, value in schema.items():
        if keyword == "title" and isinstance(value, str):
            continue
        if keyword in _NAMED and isinstance(value, dict):
            slimmed[keyword] = {name: slim_schema(each) for name, each in value.items()}
        elif keyword in _ONE:
            slimmed[keyword] = slim_schema(value)
        elif keyword in _MANY and isinstance(value, list):
            slimmed[keyword] = [slim_schema(each) for each in value]
        else:
            slimmed[keyword] = value
    return slimmed


def slim_tool(tool: Tool) -> Tool:
    """`tool` with both its schemas slimmed; its name, title and description untouched."""
    output = None if tool.output_schema is None else slim_schema(tool.output_schema)
    return tool.model_copy(
        update={"input_schema": slim_schema(tool.input_schema), "output_schema": output}
    )
