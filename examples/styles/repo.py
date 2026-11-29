"""Python style example without executing application code."""


class Repo:
    """Store a value."""

    LIMIT: int = 3

    def __init__(self, value: int):
        self.value = value

    @staticmethod
    def label(value: int) -> str:
        return str(value)
