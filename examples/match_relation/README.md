# `--match-relation` Examples

Run from the `tskel` project directory.

## Python example (`examples/match_relation/python/`)

Files in the sample:

- `order_service.py`: Defines `OrderService` (inherits `BaseService`, instantiates/stores `OrderRepository`, calls `AuditLogger.record`).
- `controller.py`: Calls and holds `OrderService` (caller).
- `base_service.py`: Base class of `OrderService` (callee via inheritance).
- `order_repository.py`: Instantiated by `OrderService` (callee); itself instantiates `DbClient`.
- `audit_logger.py`: Static call target of `OrderService` (callee).
- `db_client.py`: 2-hop dependency (`OrderService -> OrderRepository -> DbClient`), excluded by 1-hop expansion.
- `unrelated.py`: No relation to `OrderService`, always excluded.

### 1. Match only (no relation expansion)

```sh
tskel examples/match_relation/python --match="OrderService"
```

Retained: `order_service.py`.

### 2. Expand callees (`--match-relation=callee`)

```sh
tskel examples/match_relation/python --match="OrderService" --match-relation=callee
```

Retained: `audit_logger.py`, `base_service.py`, `order_repository.py`, `order_service.py`.

### 3. Expand callers (`--match-relation=caller`)

```sh
tskel examples/match_relation/python --match="OrderService" --match-relation=caller
```

Retained: `controller.py`, `order_service.py`.

### 4. Expand both directions (bare `--match-relation` or `--match-relation=all`)

```sh
tskel examples/match_relation/python --match="OrderService" --match-relation
tskel examples/match_relation/python --match="OrderService" --match-relation=all
tskel examples/match_relation/python --match="OrderService" --match-relation=callee,caller
```

Retained: `audit_logger.py`, `base_service.py`, `controller.py`, `order_repository.py`, `order_service.py`.

`db_client.py` (2-hop) and `unrelated.py` are omitted.

### 5. YAML configuration and other formats

```sh
tskel --config examples/match_relation/settings.yaml
tskel examples/match_relation/python --match="OrderService" --match-relation --format json
tskel examples/match_relation/python --match="OrderService" --match-relation --format mermaid
```

## TypeScript example (`examples/match_relation/typescript/`)

```sh
tskel examples/match_relation/typescript --match="OrderService" --match-relation=callee
tskel examples/match_relation/typescript --match="OrderService" --match-relation=caller
tskel examples/match_relation/typescript --match="OrderService" --match-relation
```

- `callee`: `base-service.ts`, `order-repository.ts`, `order-service.ts`.
- `caller`: `controller.ts`, `order-service.ts`.
- bare / `all`: `base-service.ts`, `controller.ts`, `order-repository.ts`, `order-service.ts` (`unrelated.ts` omitted).
