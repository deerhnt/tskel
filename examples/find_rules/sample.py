"""@audit: document greeting behavior."""

# @audit: review greeting output.
# SHARED_TOKEN identifies the audit example.
marker = "literal_marker"
shared_token = "SHARED_TOKEN"


def greet(name: str) -> str:
    print(f"Hello, {name}!")
    return f"Hello, {name}!"
