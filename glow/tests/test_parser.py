import pytest

from glow_lang import (
    ParseError,
    Program,
    Repeat,
    SetBrightness,
    SetColor,
    Target,
    TurnOff,
    TurnOn,
    Wait,
    parse,
    tokenize,
)


def test_parse_all_statements():
    source = (
        "leds 4;\n"
        "set all color #00AAFF;\n"
        "set 1 brightness 75%;\n"
        "on 0;\n"
        "off all;\n"
        "wait 250ms;\n"
        "wait 2s;\n"
        "repeat 2 {\n"
        "  on 1;\n"
        "}\n"
    )
    program = parse(tokenize(source))
    assert program == Program(
        led_count=4,
        led_count_line=1,
        led_count_col=6,
        statements=[
            SetColor(Target(True, None, 2, 5), (0, 170, 255), 2, 1),
            SetBrightness(Target(False, 1, 3, 5), 75, 3, 1, 3, 18),
            TurnOn(Target(False, 0, 4, 4), 4, 1),
            TurnOff(Target(True, None, 5, 5), 5, 1),
            Wait(250, "ms", 6, 1),
            Wait(2, "s", 7, 1),
            Repeat(2, [TurnOn(Target(False, 1, 9, 6), 9, 3)], 8, 1),
        ],
    )


@pytest.mark.parametrize(
    ("source", "line", "col", "expected_fragment"),
    [
        ("", 1, 1, "ожидалось 'leds', получено конец файла"),
        ("on 0;", 1, 1, "ожидалось 'leds', получено 'on'"),
        ("leds all;", 1, 6, "ожидалось целое число"),
        ("leds 3 on 0;", 1, 8, "ожидалось ';', получено 'on'"),
        ("leds 3;\nset color #FF0000;", 2, 5, "ожидался индекс светодиода или 'all'"),
        ("leds 3;\non", 2, 3, "ожидался индекс светодиода или 'all', получено конец файла"),
        ("leds 3;\nset 0 on;", 2, 7, "ожидалось 'color' или 'brightness', получено 'on'"),
        ("leds 3;\nset 0", 2, 6, "ожидалось 'color' или 'brightness', получено конец файла"),
        ("leds 3;\nset 0 color 123;", 2, 13, "ожидалось цветовой литерал #RRGGBB"),
        ("leds 3;\nset 0 brightness 50;", 2, 20, "ожидалось '%', получено ';'"),
        ("leds 3;\nwait 500;", 2, 9, "ожидалась единица времени 'ms' или 's', получено ';'"),
        ("leds 3;\nwait 500", 2, 9, "ожидалась единица времени 'ms' или 's', получено конец файла"),
        ("leds 3;\nrepeat 2 {\n  on 0;\n", 4, 1, "незакрытый блок repeat (открыт в строке 2, столбец 10)"),
        ("leds 3;\n}", 2, 1, "неожиданный токен '}'"),
        ("leds 3;\nrepeat 1 { on 0; };", 2, 19, "неожиданный токен ';'"),
        ("leds 3;\nleds 4;", 2, 1, "неожиданный токен 'leds'"),
    ],
)
def test_syntax_errors_with_position(source, line, col, expected_fragment):
    with pytest.raises(ParseError) as exc_info:
        parse(tokenize(source))
    err = exc_info.value
    assert err.line == line
    assert err.col == col
    assert expected_fragment in err.message
