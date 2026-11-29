"""
Sample Python module for tree-sitter parsing.

# TODO: This todo test.
"""

# TODO: This todo test.
# FIXME: This fix test.
# REVIEW: This review test.
# HACK: This hack test.
# XXX: This xxx test.
# NOTE: This note test.
# Todo: Mixed case is supported with a colon.
# TODO : Space before the colon is supported.
# TODO Uppercase whitespace-only separator is supported.
# Todo Mixed case whitespace-only separator is ignored.

# @audit: Track emitted output.

legacy_client = 'legacy-service'

from abc import ABC, abstractmethod
from contextlib import contextmanager
from typing import Final, Iterator, NewType

Repository = NewType('Repository', str)
Logger = NewType('Logger', str)

def greet(name: str) -> None:
    """Print greeting message.

    @audit: track greeting output
    after formatting the recipient.
    """
    print(f"Hello, {name}!")

class Base(ABC):
    """Base class for demonstration purposes."""

    @abstractmethod
    def calculate(self) -> int:
        """Calculate a value in a concrete subclass."""
        raise NotImplementedError

    def __init__(self) -> None:
        self._value = 0

class Calculator:
    """Simple calculator class."""

    MAX_RETRIES: Final[int] = 3

    def __init__(self, repo: Repository, logger: Logger) -> None:
        self._repo = repo
        self._logger = logger

    @property
    def repository(self) -> Repository:
        """Return the configured repository."""
        return self._repo

    @staticmethod
    def add(a: int, b: int) -> int:
        """Add two numbers."""
        return a + b

    @classmethod
    def add2(cls, a: int, b: int) -> int:
            """Add two numbers."""
            return a + b

    def multiply(self, a: int, b: int) -> int:
        """Multiply two numbers."""
        # sample: Support float multiplication
        return a * b

    def _reset(self) -> None:
        """Reset internal state."""
        pass


if __name__ == "__main__":
    print(legacy_client)
    greet("World")
    calc = Calculator()
    result = calc.add(5, 3)
    print(f"5 + 3 = {result}")
