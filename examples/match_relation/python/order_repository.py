"""Order persistence layer."""

from db_client import DbClient


class OrderRepository:
    """Persist order records using DbClient."""

    def __init__(self) -> None:
        self._db = DbClient()

    def save(self, order_id: str) -> None:
        self._db.execute(f"INSERT INTO orders VALUES ('{order_id}')")
