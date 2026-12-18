import { OrderService } from "./order-service";

// Entry controller delegating order creation requests.
export class OrderController {
  constructor(private service: OrderService) {}

  public handleCreate(orderId: string): void {
    this.service.placeOrder(orderId);
  }
}
