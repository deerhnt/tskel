"""Shared base class for application services."""


class BaseService:
    """Provide common lifecycle hooks for services."""

    def health_check(self) -> bool:
        return True
