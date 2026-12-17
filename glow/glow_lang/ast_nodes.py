from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Target:
    """Конкретный индекс светодиода либо все сразу"""

    is_all: bool
    index: int | None
    line: int
    col: int


@dataclass(frozen=True)
class SetColor:
    """Команда установки цвета: set <target> color #RRGGBB;"""

    target: Target
    rgb: tuple[int, int, int]
    line: int
    col: int


@dataclass(frozen=True)
class SetBrightness:
    """Команда установки яркости: set <target> brightness <int>%;"""

    target: Target
    brightness: int
    line: int
    col: int
    value_line: int
    value_col: int


@dataclass(frozen=True)
class TurnOn:
    """Команда включения: on <target>;"""

    target: Target
    line: int
    col: int


@dataclass(frozen=True)
class TurnOff:
    """Команда выключения: off <target>;"""

    target: Target
    line: int
    col: int


@dataclass(frozen=True)
class Wait:
    """Команда паузы: wait <int> (ms or s);"""

    amount: int
    unit: str
    line: int
    col: int

    @property
    def duration_ms(self) -> int:
        return self.amount * 1000 if self.unit == "s" else self.amount


@dataclass(frozen=True)
class Repeat:
    """Блок повторения: repeat <int> { ... }"""

    count: int
    body: list[Statement]
    line: int
    col: int


Statement = SetColor | SetBrightness | TurnOn | TurnOff | Wait | Repeat


@dataclass(frozen=True)
class Program:
    """Корневой узел AST программы Glow"""

    led_count: int
    led_count_line: int
    led_count_col: int
    statements: list[Statement]
