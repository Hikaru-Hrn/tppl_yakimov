from __future__ import annotations

import os
import select
import termios
import time

from .errors import DeviceError


def _configure_serial(fd: int, baudrate: int) -> None:
    """Настроить дескриптор POSIX TTY / PTY в raw-режим 8N1 на заданной скорости."""
    speed = getattr(termios, f"B{baudrate}", None)
    if speed is None:
        raise DeviceError(f"неподдерживаемая скорость порта: {baudrate}")

    attrs = termios.tcgetattr(fd)
    # Input flags: отключить обработку break, чётности, XON/XOFF и преобразования CR/LF
    attrs[0] &= ~(
        termios.IGNBRK
        | termios.BRKINT
        | termios.PARMRK
        | termios.ISTRIP
        | termios.INLCR
        | termios.IGNCR
        | termios.ICRNL
        | termios.IXON
        | termios.IXOFF
        | termios.IXANY
    )
    # Output flags: отключить постобработку вывода
    attrs[1] &= ~termios.OPOST
    # Control flags: 8N1, без аппаратного контроля потока, включить приём
    attrs[2] &= ~(termios.CSIZE | termios.PARENB | termios.CSTOPB | termios.CRTSCTS)
    attrs[2] |= termios.CS8 | termios.CREAD | termios.CLOCAL
    # Local flags: отключить эхо, канонический режим и сигналы
    attrs[3] &= ~(
        termios.ECHO | termios.ECHONL | termios.ICANON | termios.ISIG | termios.IEXTEN
    )
    attrs[4] = speed
    attrs[5] = speed
    attrs[6][termios.VMIN] = 0
    attrs[6][termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSANOW, attrs)


class SerialDevice:
    """Клиент последовательного порта (PTY/UART) на стандартной библиотеке Python (Linux/POSIX)."""

    def __init__(
        self,
        port: str,
        baudrate: int = 115200,
        timeout: float = 2.0,
        ready_timeout: float = 3.0,
    ) -> None:
        self._port = port
        self._baudrate = baudrate
        self._timeout = timeout
        self._ready_timeout = ready_timeout
        self._fd: int | None = None
        self._rx_buffer = bytearray()

    def open(self) -> None:
        try:
            fd = os.open(self._port, os.O_RDWR | os.O_NOCTTY)
        except OSError as exc:
            raise DeviceError(f"не удалось открыть порт '{self._port}': {exc}") from exc

        self._fd = fd
        self._rx_buffer.clear()

        try:
            _configure_serial(fd, self._baudrate)
        except termios.error as exc:
            self.close()
            raise DeviceError(f"не удалось настроить порт '{self._port}': {exc}") from exc
        except DeviceError:
            self.close()
            raise

        # Считываем приветствие READY, если эмулятор только что запустился
        self._read_line(self._ready_timeout)

    def close(self) -> None:
        if self._fd is not None:
            fd = self._fd
            self._fd = None
            os.close(fd)

    def __enter__(self) -> SerialDevice:
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def _write_all(self, data: bytes) -> None:
        assert self._fd is not None
        view = memoryview(data)
        while view:
            try:
                written = os.write(self._fd, view)
            except OSError as exc:
                raise DeviceError(f"ошибка записи в порт '{self._port}': {exc}") from exc
            view = view[written:]

    def _read_line(self, timeout: float) -> str | None:
        assert self._fd is not None
        deadline = time.monotonic() + timeout
        while True:
            newline_idx = self._rx_buffer.find(b"\n")
            if newline_idx != -1:
                raw_line = bytes(self._rx_buffer[:newline_idx])
                del self._rx_buffer[: newline_idx + 1]
                return raw_line.decode("utf-8", errors="replace").strip()

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None

            ready, _, _ = select.select([self._fd], [], [], remaining)
            if not ready:
                return None

            try:
                chunk = os.read(self._fd, 1024)
            except OSError as exc:
                raise DeviceError(f"ошибка чтения из порта '{self._port}': {exc}") from exc

            if not chunk:
                return None
            self._rx_buffer.extend(chunk)

    def send_frame(self, frame: str) -> str:
        if self._fd is None:
            raise DeviceError("порт устройства не открыт")

        payload = (frame + "\n").encode("ascii")
        self._write_all(payload)

        response = self._read_line(self._timeout)
        if response == "READY":
            # Контроллер только что завершил перезагрузку и пропустил кадр — повторяем отправку
            self._write_all(payload)
            response = self._read_line(self._timeout)

        if response is None:
            raise DeviceError(f"таймаут ожидания ответа от устройства '{self._port}'")
        if response == "OK":
            return "OK"
        if response == "ERR":
            raise DeviceError(f"устройство отклонило кадр (ERR): {frame}")
        raise DeviceError(f"неожиданный ответ устройства: '{response}'")
