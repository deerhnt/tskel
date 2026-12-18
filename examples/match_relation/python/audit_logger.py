"""Static audit logging helper."""


class AuditLogger:
    """Record domain events without per-instance state."""

    @staticmethod
    def record(event: str) -> None:
        _ = event
