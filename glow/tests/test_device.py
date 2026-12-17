import os
import pty
import select
import threading
import tty

import pytest

from glow_lang import DeviceError, SerialDevice


def _start_pty_simulator(
    *,
    send_ready_immediately: bool = True,
    send_ready_before_first_ok: bool = False,
    custom_response: bytes | None = None,
    no_response: bool = False,
    close_on_frame: bool = False,
    frame_leds: int = 8,
):
    """Запустить в потоке мини-эмулятор, полностью повторяющий протокол simulator.py на PTY."""
    master_fd, slave_fd = pty.openpty()
    tty.setraw(slave_fd)
    slave_path = os.ttyname(slave_fd)
    stop_event = threading.Event()
    received_frames: list[str] = []
    expected_len = 1 + frame_leds * 6

    def is_valid(line: str) -> bool:
        if len(line) != expected_len or line[0] != "F":
            return False
        try:
            int(line[1:], 16)
            return True
        except ValueError:
            return False

    def worker():
        nonlocal send_ready_before_first_ok
        if send_ready_immediately:
            os.write(master_fd, b"READY\n")
        buf = bytearray()
        while not stop_event.is_set():
            ready, _, _ = select.select([master_fd], [], [], 0.02)
            if not ready:
                continue
            try:
                chunk = os.read(master_fd, 1024)
            except OSError:
                break
            if not chunk:
                break
            buf.extend(chunk)
            while b"\n" in buf:
                idx = buf.index(b"\n")
                line = bytes(buf[:idx]).decode("utf-8", errors="ignore").replace("\r", "")
                del buf[: idx + 1]
                received_frames.append(line)
                if close_on_frame:
                    os.close(master_fd)
                    return
                if no_response:
                    continue
                if send_ready_before_first_ok:
                    send_ready_before_first_ok = False
                    os.write(master_fd, b"READY\nOK\n")
                    continue
                if custom_response is not None:
                    os.write(master_fd, custom_response)
                elif is_valid(line):
                    os.write(master_fd, b"OK\n")
                else:
                    os.write(master_fd, b"ERR\n")

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()

    def cleanup():
        stop_event.set()
        thread.join(timeout=1.0)
        for fd in (slave_fd, master_fd):
            try:
                os.close(fd)
            except OSError:
                pass

    return slave_path, received_frames, cleanup


def test_serial_device_ok_and_err_over_real_pty():
    slave_path, received, cleanup = _start_pty_simulator(send_ready_immediately=True)
    try:
        valid_frame = "F" + "FF0000" + "000000" * 7
        invalid_frame = "F" + "FF0000" * 9

        with SerialDevice(slave_path, timeout=0.5, ready_timeout=0.1) as dev:
            assert dev.send_frame(valid_frame) == "OK"
            with pytest.raises(DeviceError, match="отклонило кадр"):
                dev.send_frame(invalid_frame)

        assert received == [valid_frame, invalid_frame]
    finally:
        cleanup()


def test_serial_device_handles_delayed_ready_and_no_initial_ready():
    slave_path, received, cleanup = _start_pty_simulator(
        send_ready_immediately=False,
        send_ready_before_first_ok=True,
    )
    try:
        valid_frame = "F" + "00FF00" * 8
        with SerialDevice(slave_path, timeout=0.5, ready_timeout=0.05) as dev:
            assert dev.send_frame(valid_frame) == "OK"
        assert received == [valid_frame]
    finally:
        cleanup()


def test_serial_device_unexpected_response():
    slave_path, _, cleanup = _start_pty_simulator(
        send_ready_immediately=False,
        custom_response=b"WEIRD\n",
    )
    try:
        with SerialDevice(slave_path, timeout=0.5, ready_timeout=0.05) as dev:
            with pytest.raises(DeviceError, match="неожиданный ответ устройства: 'WEIRD'"):
                dev.send_frame("F" + "000000" * 8)
    finally:
        cleanup()


def test_serial_device_timeout():
    slave_path, _, cleanup = _start_pty_simulator(
        send_ready_immediately=False,
        no_response=True,
    )
    try:
        with SerialDevice(slave_path, timeout=0.08, ready_timeout=0.02) as dev:
            with pytest.raises(DeviceError, match="таймаут ожидания ответа"):
                dev.send_frame("F" + "000000" * 8)
    finally:
        cleanup()


def test_serial_device_eof_on_peer_close():
    slave_path, _, cleanup = _start_pty_simulator(
        send_ready_immediately=False,
        close_on_frame=True,
    )
    try:
        with SerialDevice(slave_path, timeout=0.5, ready_timeout=0.02) as dev:
            with pytest.raises(DeviceError):
                dev.send_frame("F" + "000000" * 8)
    finally:
        cleanup()


def test_serial_device_errors_on_open_and_closed(tmp_path):
    # Несуществующий порт
    with pytest.raises(DeviceError, match="не удалось открыть порт"):
        SerialDevice(str(tmp_path / "no_such_port")).open()

    # Обычный файл вместо TTY (termios.error)
    regular = tmp_path / "regular.txt"
    regular.write_text("x", encoding="utf-8")
    with pytest.raises(DeviceError, match="не удалось настроить порт"):
        SerialDevice(str(regular)).open()

    # Неподдерживаемый baudrate
    slave_path, _, cleanup = _start_pty_simulator(send_ready_immediately=False)
    try:
        with pytest.raises(DeviceError, match="неподдерживаемая скорость порта"):
            SerialDevice(slave_path, baudrate=12345).open()
    finally:
        cleanup()

    # Закрытый порт
    dev = SerialDevice("/dev/null")
    with pytest.raises(DeviceError, match="порт устройства не открыт"):
        dev.send_frame("F" + "000000" * 8)
    # Повторный close безопасен
    dev.close()


def test_serial_device_os_write_error(monkeypatch):
    slave_path, _, cleanup = _start_pty_simulator(send_ready_immediately=False)
    try:
        with SerialDevice(slave_path, timeout=0.5, ready_timeout=0.02) as dev:
            def fail_write(_fd, _data):
                raise OSError("write boom")

            monkeypatch.setattr(os, "write", fail_write)
            with pytest.raises(DeviceError, match="ошибка записи в порт"):
                dev.send_frame("F" + "000000" * 8)
    finally:
        cleanup()


def test_serial_device_os_read_error(monkeypatch):
    slave_path, _, cleanup = _start_pty_simulator(send_ready_immediately=False)
    try:
        with SerialDevice(slave_path, timeout=0.5, ready_timeout=0.02) as dev:
            def fake_select(r, w, x, t):
                return (r, [], [])

            def fail_read(_fd, _n):
                raise OSError("read boom")

            monkeypatch.setattr(select, "select", fake_select)
            monkeypatch.setattr(os, "read", fail_read)
            with pytest.raises(DeviceError, match="ошибка чтения из порта"):
                dev.send_frame("F" + "000000" * 8)
    finally:
        cleanup()


def test_serial_device_zero_timeout_and_empty_read(monkeypatch):
    slave_path, _, cleanup = _start_pty_simulator(send_ready_immediately=False)
    try:
        with SerialDevice(slave_path, timeout=0.0, ready_timeout=0.0) as dev:
            assert dev._read_line(0.0) is None

            monkeypatch.setattr(select, "select", lambda r, w, x, t: (r, [], []))
            monkeypatch.setattr(os, "read", lambda _fd, _n: b"")
            assert dev._read_line(0.5) is None
    finally:
        cleanup()
