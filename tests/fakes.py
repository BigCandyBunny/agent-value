"""Scripted fake of the Anthropic client for agent-loop tests.

Author: Leif Naess
"""

from types import SimpleNamespace
from typing import Any


def response(
    stop_reason: str,
    content: list[Any],
    input_tokens: int = 1000,
    output_tokens: int = 100,
) -> SimpleNamespace:
    """Build a fake API response.

    Author: Leif Naess
    """
    return SimpleNamespace(
        stop_reason=stop_reason,
        content=content,
        usage=SimpleNamespace(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_input_tokens=0,
        ),
    )


def tool_use(
    name: str, tool_input: dict[str, Any], block_id: str = "tu_1"
) -> SimpleNamespace:
    """Build a fake tool_use content block.

    Author: Leif Naess
    """
    return SimpleNamespace(type="tool_use", id=block_id, name=name, input=tool_input)


def text_block(text: str) -> SimpleNamespace:
    """Build a fake text content block.

    Author: Leif Naess
    """
    return SimpleNamespace(type="text", text=text)


class _FakeMessages:
    """The `messages.create` surface of the fake client.

    Author: Leif Naess
    """

    def __init__(self, owner: "FakeClient") -> None:
        self._owner = owner

    def create(self, **kwargs: Any) -> SimpleNamespace:
        """Record the request and return the next scripted response."""
        owner = self._owner
        owner.requests.append(kwargs)
        index = min(len(owner.requests) - 1, len(owner.responses) - 1)
        return owner.responses[index]


class FakeClient:
    """Returns scripted responses in order; records every request.

    Author: Leif Naess
    """

    def __init__(self, responses: list[SimpleNamespace]) -> None:
        """Store the script.

        Args:
            responses: Responses to return, in call order. The last response
                repeats if the loop calls more often than scripted.

        Author: Leif Naess
        """
        self.responses = responses
        self.requests: list[dict[str, Any]] = []

    @property
    def messages(self) -> _FakeMessages:
        """The messages API surface."""
        return _FakeMessages(self)
