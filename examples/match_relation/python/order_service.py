"""Core order domain service (primary --match target)."""

from audit_logger import AuditLogger
from base_service import BaseService
from order_repository import OrderRepository


class OrderService(BaseService):
    """Coordinate order placement across repository and audit logger."""

    def __init__(self, repo: OrderRepository | None = None) -> None:
        self._repo = repo if repo is not None else OrderRepository()

    def place_order(self, order_id: str) -> None:
        self._repo.save(order_id)
        AuditLogger.record(f"order:{order_id}")
