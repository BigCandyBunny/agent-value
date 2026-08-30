"""Validation boundary for agent output: schema-checked or rejected, never rendered raw.

One deterministic repair is attempted before rejection: unwrapping
double-encoded submissions (live 004 regression — the model sometimes
JSON-encodes a field, or the entire object, into a string). The unwrap is
lossless, logged, and the result must still pass the schema; anything else
is rejected as before.

Author: Leif Naess
"""

import json
import logging

from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)


class MalformedAgentOutput(Exception):
    """Raised when model output fails JSON parsing or schema validation."""


def _unwrap_double_encoded(
    payload: dict[str, object],
) -> dict[str, object] | None:
    """Decode string fields that are themselves JSON, or None if nothing to do.

    Two observed shapes: a field whose value is the JSON encoding of that
    field's content, and the entire object JSON-encoded into a single field.
    """
    out = dict(payload)
    changed = False
    for key, value in payload.items():
        if not isinstance(value, str) or not value.strip().startswith(("{", "[")):
            continue
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            continue
        if len(payload) == 1 and isinstance(parsed, dict) and key in parsed:
            return parsed
        out[key] = parsed
        changed = True
    return out if changed else None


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
        unwrapped = (
            _unwrap_double_encoded(payload) if isinstance(payload, dict) else None
        )
        if unwrapped is not None:
            try:
                result = schema.model_validate(unwrapped)
            except ValidationError:
                pass  # report the original error below
            else:
                logger.warning(
                    "repaired double-encoded agent submission for %s",
                    schema.__name__,
                )
                return result
        raise MalformedAgentOutput(
            f"agent output failed schema validation: {exc}"
        ) from exc
