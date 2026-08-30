"""Validation boundary for agent output: schema-checked or rejected, never rendered raw.

Author: Leif Naess
"""

import json

from pydantic import BaseModel, ValidationError


class MalformedAgentOutput(Exception):
    """Raised when model output fails JSON parsing or schema validation."""


def validate_output[T: BaseModel](
    payload: str | dict[str, object], schema: type[T]
) -> T:
    """Parse and validate raw agent output against a Pydantic schema.

    Args:
        payload: Raw model output — a JSON string or an already-parsed dict.
        schema: The Pydantic model the output must conform to.

    Returns:
        The validated schema instance.

    Raises:
        MalformedAgentOutput: On invalid JSON or schema violation.

    Author: Leif Naess
    """
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise MalformedAgentOutput(
                f"agent output is not valid JSON: {exc}"
            ) from exc
    try:
        return schema.model_validate(payload)
    except ValidationError as exc:
        raise MalformedAgentOutput(
            f"agent output failed schema validation: {exc}"
        ) from exc
