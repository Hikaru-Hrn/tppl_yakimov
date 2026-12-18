from __future__ import annotations

import argparse
from pathlib import Path
import sys

# Гарантируем импорт пакета glow_lang при запуске как из корня репозитория, так и из glow/
_THIS_DIR = str(Path(__file__).resolve().parent)
if _THIS_DIR not in sys.path:  # pragma: no cover
    sys.path.insert(0, _THIS_DIR)

from glow_lang import (  # noqa: E402
    DEFAULT_DEVICE_LEDS,
    GlowError,
    Interpreter,
    SerialDevice,
    analyze,
    parse,
    tokenize,
)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Интерпретатор DSL языка Glow для управления линейкой RGB-светодиодов.",
    )
    parser.add_argument("program", help="Путь к файлу с программой на языке Glow")
    parser.add_argument(
        "-d",
        "--device",
        default=None,
        help="Путь к последовательному порту / PTY устройства (например /dev/pts/13)",
    )
    parser.add_argument(
        "--device-leds",
        type=int,
        default=DEFAULT_DEVICE_LEDS,
        help=f"Минимальное число светодиодов в кадре протокола (по умолчанию {DEFAULT_DEVICE_LEDS})",
    )
    parser.add_argument(
        "--baudrate",
        type=int,
        default=115200,
        help="Скорость последовательного порта (по умолчанию 115200)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=2.0,
        help="Таймаут ожидания ответа OK/ERR от устройства в секундах (по умолчанию 2.0)",
    )
    parser.add_argument(
        "--ready-timeout",
        type=float,
        default=3.0,
        help="Таймаут ожидания READY при подключении к устройству в секундах (по умолчанию 3.0)",
    )
    parser.add_argument(
        "--frames",
        action="store_true",
        help="Также вывести сформированные кадры протокола устройства",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    arg_parser = build_arg_parser()
    try:
        args = arg_parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 1

    if args.device_leds <= 0:
        print("Ошибка: значение --device-leds должно быть положительным", file=sys.stderr)
        return 1

    filepath = args.program
    try:
        source = Path(filepath).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        detail = getattr(exc, "strerror", None) or str(exc)
        print(f"Ошибка чтения файла '{filepath}': {detail}", file=sys.stderr)
        return 1

    try:
        tokens = tokenize(source)
        program = parse(tokens)
        analyze(program)

        if args.device is not None:
            with SerialDevice(
                args.device,
                baudrate=args.baudrate,
                timeout=args.timeout,
                ready_timeout=args.ready_timeout,
            ) as device:
                result = Interpreter(
                    device=device,
                    device_leds=args.device_leds,
                ).run(program)
        else:
            result = Interpreter(device_leds=args.device_leds).run(program)
    except GlowError as exc:
        print(exc.format_message(filepath), file=sys.stderr)
        return 1

    for line in result.trace:
        print(line)

    if args.frames:
        print("Кадры:")
        for event in result.frames:
            print(f"{event.time_ms}ms: {event.frame}")

    print(f"Время завершения программы: {result.total_time_ms}ms")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
