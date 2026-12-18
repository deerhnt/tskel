"""HTTP/CLI entry controller."""

from order_service import OrderService


class OrderController:
    """Delegate incoming order creation requests."""

    def __init__(self, service: OrderService) -> None:
        self._service = service

    def handle_create(self, order_id: str) -> None:
        self._service.place_order(order_id)


def run_once(service: OrderService, order_id: str) -> None:
    """Standalone caller exercising the order workflow."""
    service.place_order(order_id)
