class Base:
    pass


class Sample(Base):
    LIMIT: int = 5

    def __init__(self):
        self.value = 1

    def read(self, value: int = 2, *, strict: bool = True) -> str:
        return str(value)

    @staticmethod
    def build(value: str) -> str:
        return value
