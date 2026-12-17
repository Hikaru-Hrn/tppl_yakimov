import pytest

from glow_lang import MAX_WAIT_MS, SemanticError, analyze, parse, tokenize


def _analyze_source(source: str, max_wait_ms: int = MAX_WAIT_MS) -> None:
    analyze(parse(tokenize(source)), max_wait_ms=max_wait_ms)


def test_valid_semantics_including_edge_values():
    _analyze_source(
        "leds 12;\n"
        "set 0 brightness 0%;\n"
        "set 11 brightness 100%;\n"
        "set all color #123456;\n"
        "on 11;\n"
        "off 0;\n"
        "wait 0ms;\n"
        "wait 0s;\n"
        f"wait {MAX_WAIT_MS}ms;\n"
        f"wait {MAX_WAIT_MS // 1000}s;\n"
        "repeat 0 {\n"
        "  on 11;\n"
        "}\n"
    )


def test_zero_leds_error():
    with pytest.raises(SemanticError) as exc_info:
        _analyze_source("leds 0;\non 0;\n")
    err = exc_info.value
    assert len(err.issues) == 1
    assert err.issues[0].line == 1
    assert "количество светодиодов должно быть положительным" in err.issues[0].message


def test_out_of_range_led_index_and_brightness_combined():
    source = "leds 3;\nset 5 brightness 150%;\n"
    with pytest.raises(SemanticError) as exc_info:
        _analyze_source(source)
    err = exc_info.value
    assert [issue.format_issue() for issue in err.issues] == [
        "Строка 2: индекс светодиода 5 вне диапазона 0..2",
        "Строка 2: яркость 150% вне диапазона 0-100%",
    ]
    assert err.format_message() == (
        "Строка 2: индекс светодиода 5 вне диапазона 0..2\n"
        "Строка 2: яркость 150% вне диапазона 0-100%"
    )
    assert err.format_message("prog.glow") == (
        "prog.glow: Строка 2: индекс светодиода 5 вне диапазона 0..2\n"
        "prog.glow: Строка 2: яркость 150% вне диапазона 0-100%"
    )


def test_out_of_range_index_for_all_commands():
    source = (
        "leds 2;\n"
        "set 2 color #FF0000;\n"
        "on 3;\n"
        "off 4;\n"
    )
    with pytest.raises(SemanticError) as exc_info:
        _analyze_source(source)
    assert [issue.format_issue() for issue in exc_info.value.issues] == [
        "Строка 2: индекс светодиода 2 вне диапазона 0..1",
        "Строка 3: индекс светодиода 3 вне диапазона 0..1",
        "Строка 4: индекс светодиода 4 вне диапазона 0..1",
    ]


def test_repeat_zero_body_is_checked():
    source = (
        "leds 2;\n"
        "repeat 0 {\n"
        "  on 9;\n"
        "  set 0 brightness 101%;\n"
        "}\n"
    )
    with pytest.raises(SemanticError) as exc_info:
        _analyze_source(source)
    assert [issue.format_issue() for issue in exc_info.value.issues] == [
        "Строка 3: индекс светодиода 9 вне диапазона 0..1",
        "Строка 4: яркость 101% вне диапазона 0-100%",
    ]


def test_wait_exceeds_limit():
    source = (
        "leds 1;\n"
        f"wait {MAX_WAIT_MS + 1}ms;\n"
        f"wait {MAX_WAIT_MS // 1000 + 1}s;\n"
    )
    with pytest.raises(SemanticError) as exc_info:
        _analyze_source(source)
    assert len(exc_info.value.issues) == 2
    assert exc_info.value.issues[0].line == 2
    assert exc_info.value.issues[1].line == 3
    assert "превышает допустимый предел" in exc_info.value.issues[0].message
