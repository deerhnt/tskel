"""Low-level database client (2-hop downstream dependency)."""


class DbClient:
    """Execute queries against the backing database."""

    def execute(self, sql: str) -> None:
        _ = sql
