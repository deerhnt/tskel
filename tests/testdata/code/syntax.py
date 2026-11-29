from abc import ABC, abstractmethod
from typing import Final

TOP_LEVEL: Final[int] = 901


class Base:
    pass


class Reader(ABC):
    pass


class Sample(Base, Reader):
    PUBLIC_LIMIT: Final[int] = 101
    _PROTECTED_LIMIT: Final[int] = 102
    __PRIVATE_LIMIT: Final[int] = 103
    mutable_field: int = 0

    def public_read(self, value: int = 1) -> int:
        return value

    def _protected_read(self) -> None:
        pass

    def __private_read(self) -> None:
        pass

    @staticmethod
    def public_static(value: int) -> int:
        return value

    @staticmethod
    def __private_static(value: int) -> int:
        return value

    @classmethod
    def create(cls, value: int) -> int:
        return value

    @abstractmethod
    def abstract_read(self) -> int:
        pass

    @property
    def value(self) -> int:
        return 1
