from abc import ABC, abstractmethod
from typing import Final

class Base(ABC):
    """Base documentation."""
    @abstractmethod
    def calculate(self) -> int:
        pass

class Repo:
    """Stores records."""
    MAX_RETRIES: Final[int] = 3
    @property
    def repository(self) -> str:
        """Property documentation."""
        return "repo"
    @staticmethod
    def ping(value: int) -> int:
        return value

class Client(Base):
    """Client documentation."""
    def __init__(self, repo: Repo):
        self.repo = repo
    def calculate(self) -> int:
        return 1
    def run(self, service: Repo):
        """Saves one record."""
        service.save()
        Repo.ping(1)
        Repo()

def handle(service: Repo):
    service.save()
