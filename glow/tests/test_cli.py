import os
import pty
import select
import threading
import tty

from glow_lang import DeviceError
from main import main


def test_cli_simulation_and_frames(tmp_path, capsys):
    program_file = tmp_path / "demo.glow"
    program_file.write_text(
        "leds 1;\nset 0 color #FF0000;\non 0;\nwait 500ms;\noff 0;\n",
        encoding="utf-8",
    )

    code = main([str(program_file)])
    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert captured.out == (
        "0ms: LED 0 off, color #000000, brightness 100%\n"
        "0ms: LED 0 off, color #FF0000, brightness 100%\n"
        "0ms: LED 0 on, color #FF0000, brightness 100%\n"
        "500ms: LED 0 off, color #FF0000, brightness 100%\n"
        "Время завершения программы: 500ms\n"
    )

    code = main([str(program_file), "--frames"])
    captured = capsys.readouterr()
    assert code == 0
    assert "Кадры:\n" in captured.out
    assert f"0ms: FFF0000{'0' * 42}\n" in captured.out


def test_cli_device_mode_over_pty(tmp_path, capsys):
    master_fd, slave_fd = pty.openpty()
    tty.setraw(slave_fd)
    slave_path = os.ttyname(slave_fd)
    stop_event = threading.Event()
    frames_seen: list[str] = []

    def sim():
        os.write(master_fd, b"READY\n")
        buf = bytearray()
        while not stop_event.is_set():
            ready, _, _ = select.select([master_fd], [], [], 0.02)
            if not ready:
                continue
            chunk = os.read(master_fd, 1024)
            if not chunk:
                break
            buf.extend(chunk)
            while b"\n" in buf:
                idx = buf.index(b"\n")
                line = bytes(buf[:idx]).decode("utf-8").strip()
                del buf[: idx + 1]
                frames_seen.append(line)
                os.write(master_fd, b"OK\n")

    thread = threading.Thread(target=sim, daemon=True)
    thread.start()
    try:
        program_file = tmp_path / "dev.glow"
        program_file.write_text("leds 2;\nset 0 color #00FF00;\non 0;\nwait 10ms;\noff 0;\n", encoding="utf-8")
        code = main([str(program_file), "--device", slave_path])
        captured = capsys.readouterr()
        assert code == 0
        assert captured.err == ""
        assert "Время завершения программы: 10ms" in captured.out
        assert frames_seen == [
            "F" + "000000" * 8,
            "F" + "000000" * 8,
            "F" + "00FF00" + "000000" * 7,
            "F" + "000000" * 8,
        ]
    finally:
        stop_event.set()
        thread.join(timeout=1.0)
        os.close(slave_fd)
        os.close(master_fd)


def test_cli_errors(tmp_path, capsys):
    # Неверные аргументы командной строки
    assert main([]) != 0
    capsys.readouterr()

    # Некорректный --device-leds
    valid_file = tmp_path / "ok.glow"
    valid_file.write_text("leds 1;\n", encoding="utf-8")
    assert main([str(valid_file), "--device-leds", "0"]) == 1
    assert "--device-leds" in capsys.readouterr().err

    # Несуществующий файл
    missing = tmp_path / "missing.glow"
    assert main([str(missing)]) == 1
    assert "Ошибка чтения файла" in capsys.readouterr().err

    # Битый UTF-8
    bad_utf8 = tmp_path / "bad.glow"
    bad_utf8.write_bytes(b"\xff\xfe")
    assert main([str(bad_utf8)]) == 1
    assert "Ошибка чтения файла" in capsys.readouterr().err

    # Семантическая ошибка
    sem_err = tmp_path / "sem.glow"
    sem_err.write_text("leds 3;\nset 5 brightness 150%;\n", encoding="utf-8")
    assert main([str(sem_err)]) == 1
    err_out = capsys.readouterr().err
    assert "Строка 2: индекс светодиода 5 вне диапазона 0..2" in err_out
    assert "Строка 2: яркость 150% вне диапазона 0-100%" in err_out

    # Ошибка устройства (форматирование без номера строки)
    assert main([str(valid_file), "--device", str(tmp_path / "no_port")]) == 1
    err_out = capsys.readouterr().err
    assert "[device]" in err_out
    assert DeviceError("test").format_message() == "[device] test"
