from __future__ import annotations

from dataclasses import dataclass


class GlowError(Exception):
    """Базовое исключение интерпретатора Glow с позицией в исходном коде"""

    def __init__(self, category: str, message: str, line: int = 0, col: int = 0) -> None:
        super().__init__(message)
        self.category = category
        self.message = message
        self.line = line
        self.col = col

    def format_message(self, filepath: str | None = None) -> str:
        prefix = f"{filepath}:" if filepath else ""
        if self.line > 0:
            return f"{prefix}Строка {self.line}, столбец {self.col}: [{self.category}] {self.message}"
        return f"{prefix}[{self.category}] {self.message}"


class LexicalError(GlowError):
    """Ошибка лексического анализа"""

    def __init__(self, message: str, line: int, col: int) -> None:
        super().__init__("lexical", message, line, col)


class ParseError(GlowError):
    """Ошибка синтаксического анализа"""

    def __init__(self, message: str, line: int, col: int) -> None:
        super().__init__("syntax", message, line, col)


@dataclass(frozen=True)
class SemanticIssue:
    """Отдельное нарушение семантики программы"""

    line: int
    col: int
    message: str

    def format_issue(self) -> str:
        return f"Строка {self.line}: {self.message}"


class SemanticError(GlowError):
    """Совокупность семантических ошибок программы"""

    def __init__(self, issues: list[SemanticIssue]) -> None:
        first = issues[0]
        combined = "\n".join(issue.format_issue() for issue in issues)
        super().__init__("semantic", combined, first.line, first.col)
        self.issues = issues

    def format_message(self, filepath: str | None = None) -> str:
        prefix = f"{filepath}: " if filepath else ""
        return "\n".join(f"{prefix}{issue.format_issue()}" for issue in self.issues)


class DeviceError(GlowError):
    """Ошибка взаимодействия с устройством или последовательным портом"""

    def __init__(self, message: str) -> None:
        super().__init__("device", message, 0, 0)
