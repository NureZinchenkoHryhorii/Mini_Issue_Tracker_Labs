from collections import deque
from typing import Protocol


class TextProvider(Protocol):
    def generate(self, prompt: str) -> str: ...


class ProviderUnavailable(Exception):
    """The configured provider could not be reached."""


class MockLLM:
    """An offline provider with an explicit sequence of replies or errors."""

    def __init__(self, *responses: str | Exception) -> None:
        self.responses = deque(responses)
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if not self.responses:
            raise AssertionError("Unexpected provider call")
        response = self.responses.popleft()
        if isinstance(response, Exception):
            raise response
        return response
