import { BaseService } from "./base-service";
import { OrderRepository } from "./order-repository";

// Core order service (primary --match target).
export class OrderService extends BaseService {
  private repo: OrderRepository;

  constructor(repo?: OrderRepository) {
    super();
    this.repo = repo ?? new OrderRepository();
  }

  public placeOrder(orderId: string): void {
    this.repo.save(orderId);
  }
}
