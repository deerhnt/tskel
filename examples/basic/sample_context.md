## sample.py [entry]
[annotations]
  L18: TODO: Support float multiplication
def greet(name: str) -> None
  """Print greeting message."""
class Calculator:
  [public]  def add(self, a: int, b: int) -> int
    """Add two numbers."""
  [public]  def multiply(self, a: int, b: int) -> int
    """Multiply two numbers."""
  [private] def _reset(self) -> None
    """Reset internal state."""

## service.py [entry]
[imports]
  os
  pathlib.Path
  repository.UserRepository
[annotations]
  L45: TODO: Add error handling
  L82: FIXME: Handle zero division
class UserService(BaseService):
  """Manages user business logic."""
  [public]  def get_user(self, id: int) -> User
    """Fetch user by ID."""
  [private] def _validate(self, data: dict) -> bool
def main() -> None
  """Application entry point."""

## controller.py
[imports]
  service.UserService
class UserController:
  """HTTP controller for user endpoints."""
  [public]  @app.route('/api/users') @login_required
            def get_users(self) -> list[User]
    """Return all users."""
  [public]  @app.route('/api/users', methods=['POST'])
            def create_user(self, data: dict) -> User
  [private] def _build_response(self, data: dict) -> dict

[dependency_graph]
  controller.py -> service.py
  service.py    -> repository.py
  repository.py -> (none)
