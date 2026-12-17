from __future__ import annotations

from .ast_nodes import (
    Program,
    Repeat,
    SetBrightness,
    SetColor,
    Statement,
    Target,
    TurnOff,
    TurnOn,
    Wait,
)
from .errors import SemanticError, SemanticIssue

# Максимальная длительность команды wait - 1 час (3 600 000 мс)
MAX_WAIT_MS = 3_600_000


class SemanticAnalyzer:
    """Семантическая проверка AST программы Glow до её исполнения"""

    def __init__(self, max_wait_ms: int = MAX_WAIT_MS) -> None:
        self._max_wait_ms = max_wait_ms

    def analyze(self, program: Program) -> None:
        issues: list[SemanticIssue] = []

        if program.led_count <= 0:
            issues.append(
                SemanticIssue(
                    line=program.led_count_line,
                    col=program.led_count_col,
                    message=(
                        f"количество светодиодов должно быть положительным "
                        f"(получено {program.led_count})"
                    ),
                )
            )

        self._check_statements(program.statements, program.led_count, issues)

        if issues:
            raise SemanticError(issues)

    def _check_statements(
        self,
        statements: list[Statement],
        led_count: int,
        issues: list[SemanticIssue],
    ) -> None:
        for stmt in statements:
            if isinstance(stmt, SetColor):
                self._check_target(stmt.target, led_count, issues)
            elif isinstance(stmt, SetBrightness):
                self._check_target(stmt.target, led_count, issues)
                if not (0 <= stmt.brightness <= 100):
                    issues.append(
                        SemanticIssue(
                            line=stmt.value_line,
                            col=stmt.value_col,
                            message=f"яркость {stmt.brightness}% вне диапазона 0-100%",
                        )
                    )
            elif isinstance(stmt, (TurnOn, TurnOff)):
                self._check_target(stmt.target, led_count, issues)
            elif isinstance(stmt, Wait):
                if stmt.duration_ms > self._max_wait_ms:
                    issues.append(
                        SemanticIssue(
                            line=stmt.line,
                            col=stmt.col,
                            message=(
                                f"длительность ожидания {stmt.amount}{stmt.unit} "
                                f"превышает допустимый предел {self._max_wait_ms}ms"
                            ),
                        )
                    )
            else:
                # тело проверяется даже при count == 0
                self._check_statements(stmt.body, led_count, issues)

    def _check_target(
        self,
        target: Target,
        led_count: int,
        issues: list[SemanticIssue],
    ) -> None:
        if target.is_all or target.index is None or led_count <= 0:
            return
        if not (0 <= target.index < led_count):
            issues.append(
                SemanticIssue(
                    line=target.line,
                    col=target.col,
                    message=f"индекс светодиода {target.index} вне диапазона 0..{led_count - 1}",
                )
            )


def analyze(program: Program, max_wait_ms: int = MAX_WAIT_MS) -> None:
    """Выполнить семантическую проверку программы Glow"""
    SemanticAnalyzer(max_wait_ms=max_wait_ms).analyze(program)
