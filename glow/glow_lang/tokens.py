from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class TokenType(Enum):
    """Типы токенов языка Glow"""

    # Ключевые слова
    LEDS = "LEDS"
    SET = "SET"
    COLOR = "COLOR"
    BRIGHTNESS = "BRIGHTNESS"
    ON = "ON"
    OFF = "OFF"
    WAIT = "WAIT"
    REPEAT = "REPEAT"
    ALL = "ALL"
    MS = "MS"
    S = "S"

    # Литералы
    INTEGER = "INTEGER"
    COLOR_LITERAL = "COLOR_LITERAL"

    # Разделители и символы
    SEMI = "SEMI"
    PERCENT = "PERCENT"
    LBRACE = "LBRACE"
    RBRACE = "RBRACE"

    # Конец файла
    EOF = "EOF"


KEYWORDS: dict[str, TokenType] = {
    "leds": TokenType.LEDS,
    "set": TokenType.SET,
    "color": TokenType.COLOR,
    "brightness": TokenType.BRIGHTNESS,
    "on": TokenType.ON,
    "off": TokenType.OFF,
    "wait": TokenType.WAIT,
    "repeat": TokenType.REPEAT,
    "all": TokenType.ALL,
    "ms": TokenType.MS,
    "s": TokenType.S,
}


@dataclass(frozen=True)
class Token:
    """Токен с типом, текстом, строкой, столбцом"""

    kind: TokenType
    value: str
    line: int
    col: int
