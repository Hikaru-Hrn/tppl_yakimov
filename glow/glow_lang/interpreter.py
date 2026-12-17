from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Callable, Protocol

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

DEFAULT_DEVICE_LEDS = 8


class FrameSender(Protocol):
    """Интерфейс устройства, принимающего кадры состояния светодиодов."""

    def send_frame(self, frame: str) -> str: ...


def effective_channel(component: int, brightness: int) -> int:
    """Эффективная интенсивность цветовой компоненты: round(C * B / 100) с округлением половины вверх."""
    return (component * brightness + 50) // 100


@dataclass
class LedState:
    """Текущее состояние одного светодиода."""

    is_on: bool = False
    rgb: tuple[int, int, int] = (0, 0, 0)
    brightness: int = 100

    @property
    def color_hex(self) -> str:
        r, g, b = self.rgb
        return f"#{r:02X}{g:02X}{b:02X}"

    @property
    def effective_rgb(self) -> tuple[int, int, int]:
        if not self.is_on:
            return (0, 0, 0)
        r, g, b = self.rgb
        return (
            effective_channel(r, self.brightness),
            effective_channel(g, self.brightness),
            effective_channel(b, self.brightness),
        )

    @property
    def effective_hex(self) -> str:
        r, g, b = self.effective_rgb
        return f"{r:02X}{g:02X}{b:02X}"

    def format_trace(self, time_ms: int, index: int) -> str:
        status = "on" if self.is_on else "off"
        return (
            f"{time_ms}ms: LED {index} {status}, "
            f"color {self.color_hex}, brightness {self.brightness}%"
        )


def format_frame(leds: list[LedState], min_leds: int = DEFAULT_DEVICE_LEDS) -> str:
    """Сформировать кадр протокола Frrggbb... длиной не меньше min_leds светодиодов."""
    total_slots = max(min_leds, len(leds))
    parts = [led.effective_hex for led in leds]
    if len(parts) < total_slots:
        parts.extend(["000000"] * (total_slots - len(parts)))
    return "F" + "".join(parts)


@dataclass(frozen=True)
class FrameEvent:
    """Кадр состояния светодиодов с временной меткой."""

    time_ms: int
    frame: str


@dataclass(frozen=True)
class ExecutionResult:
    """Результат исполнения программы Glow."""

    trace: list[str]
    frames: list[FrameEvent]
    total_time_ms: int
    leds: list[LedState]


class Interpreter:
    """Интерпретатор AST языка Glow (режим симуляции и режим реального устройства)."""

    def __init__(
        self,
        device: FrameSender | None = None,
        device_leds: int = DEFAULT_DEVICE_LEDS,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._device = device
        self._device_leds = device_leds
        self._sleep_fn = sleep_fn
        self._leds: list[LedState] = []
        self._time_ms = 0
        self._trace: list[str] = []
        self._frames: list[FrameEvent] = []

    def run(self, program: Program) -> ExecutionResult:
        self._leds = [LedState() for _ in range(program.led_count)]
        self._time_ms = 0
        self._trace = []
        self._frames = []

        # Начальное состояние всех светодиодов в момент 0ms
        for idx, led in enumerate(self._leds):
            self._trace.append(led.format_trace(self._time_ms, idx))
        self._emit_frame()

        self._execute_block(program.statements)

        return ExecutionResult(
            trace=list(self._trace),
            frames=list(self._frames),
            total_time_ms=self._time_ms,
            leds=list(self._leds),
        )

    def _execute_block(self, statements: list[Statement]) -> None:
        for stmt in statements:
            self._execute_statement(stmt)

    def _resolve_indices(self, target: Target) -> list[int]:
        if target.is_all:
            return list(range(len(self._leds)))
        assert target.index is not None
        return [target.index]

    def _emit_frame(self) -> None:
        frame = format_frame(self._leds, min_leds=self._device_leds)
        self._frames.append(FrameEvent(time_ms=self._time_ms, frame=frame))
        if self._device is not None:
            self._device.send_frame(frame)

    def _execute_statement(self, stmt: Statement) -> None:
        if isinstance(stmt, SetColor):
            indices = self._resolve_indices(stmt.target)
            for idx in indices:
                self._leds[idx].rgb = stmt.rgb
                self._trace.append(self._leds[idx].format_trace(self._time_ms, idx))
            self._emit_frame()
        elif isinstance(stmt, SetBrightness):
            indices = self._resolve_indices(stmt.target)
            for idx in indices:
                self._leds[idx].brightness = stmt.brightness
                self._trace.append(self._leds[idx].format_trace(self._time_ms, idx))
            self._emit_frame()
        elif isinstance(stmt, TurnOn):
            indices = self._resolve_indices(stmt.target)
            for idx in indices:
                self._leds[idx].is_on = True
                self._trace.append(self._leds[idx].format_trace(self._time_ms, idx))
            self._emit_frame()
        elif isinstance(stmt, TurnOff):
            indices = self._resolve_indices(stmt.target)
            for idx in indices:
                self._leds[idx].is_on = False
                self._trace.append(self._leds[idx].format_trace(self._time_ms, idx))
            self._emit_frame()
        elif isinstance(stmt, Wait):
            duration = stmt.duration_ms
            self._time_ms += duration
            if self._device is not None and duration > 0:
                self._sleep_fn(duration / 1000.0)
        else:
            for _ in range(stmt.count):
                self._execute_block(stmt.body)
