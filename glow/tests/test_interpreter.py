import pytest

from glow_lang import (
    Interpreter,
    LedState,
    analyze,
    effective_channel,
    format_frame,
    parse,
    tokenize,
)


def _run(source: str, **kwargs):
    program = parse(tokenize(source))
    analyze(program)
    return Interpreter(**kwargs).run(program)


def test_spec_trace_example():
    source = (
        "leds 1;\n"
        "set 0 color #FF0000;\n"
        "on 0;\n"
        "wait 500ms;\n"
        "off 0;\n"
    )
    result = _run(source)
    assert result.trace == [
        "0ms: LED 0 off, color #000000, brightness 100%",
        "0ms: LED 0 off, color #FF0000, brightness 100%",
        "0ms: LED 0 on, color #FF0000, brightness 100%",
        "500ms: LED 0 off, color #FF0000, brightness 100%",
    ]
    assert result.total_time_ms == 500
    assert [f.frame for f in result.frames] == [
        "F" + "000000" * 8,
        "F" + "000000" * 8,
        "F" + "FF0000" + "000000" * 7,
        "F" + "000000" * 8,
    ]


def test_color_and_brightness_preserved_after_off_and_on():
    source = (
        "leds 1;\n"
        "set 0 color #FF8040;\n"
        "set 0 brightness 50%;\n"
        "on 0;\n"
        "wait 100ms;\n"
        "off 0;\n"
        "wait 200ms;\n"
        "on 0;\n"
    )
    result = _run(source)
    # set не включает светодиод
    assert result.frames[1].frame == "F" + "000000" * 8
    assert result.frames[2].frame == "F" + "000000" * 8
    # При 50% с округлением половины вверх: 255->128 (0x80), 128->64 (0x40), 64->32 (0x20)
    expected_on = "F" + "804020" + "000000" * 7
    assert result.frames[3].frame == expected_on
    assert result.frames[4].frame == "F" + "000000" * 8
    assert result.frames[5].frame == expected_on
    assert result.leds[0] == LedState(is_on=True, rgb=(255, 128, 64), brightness=50)
    assert result.total_time_ms == 300


def test_repeat_zero_and_nested_repeats():
    source = (
        "leds 2;\n"
        "repeat 0 {\n"
        "  on 0;\n"
        "  wait 10s;\n"
        "}\n"
        "repeat 2 {\n"
        "  repeat 3 {\n"
        "    on 1;\n"
        "    wait 100ms;\n"
        "    off 1;\n"
        "    wait 50ms;\n"
        "  }\n"
        "}\n"
    )
    result = _run(source)
    assert result.total_time_ms == 2 * 3 * 150
    assert result.leds[0].is_on is False
    assert result.leds[1].is_on is False
    # 1 начальный кадр + 6 * 2 (on + off) = 13 кадров
    assert len(result.frames) == 13


def test_all_target_is_atomic_action():
    source = (
        "leds 3;\n"
        "set all color #00FF00;\n"
        "set all brightness 50%;\n"
        "on all;\n"
        "wait 1s;\n"
        "off all;\n"
    )
    result = _run(source)
    assert result.total_time_ms == 1000
    # 1 начальный + 4 команды = 5 кадров (по одному кадру на каждую all-команду)
    assert len(result.frames) == 5
    # 0xFF * 50% = 127.5 -> 128 (0x80)
    assert result.frames[3].frame == "F" + "008000" * 3 + "000000" * 5
    assert result.frames[4].frame == "F" + "000000" * 8
    # Все 3 светодиода записаны в трассу в момент 1000ms при off all
    assert result.trace[-3:] == [
        "1000ms: LED 0 off, color #00FF00, brightness 50%",
        "1000ms: LED 1 off, color #00FF00, brightness 50%",
        "1000ms: LED 2 off, color #00FF00, brightness 50%",
    ]


def test_spec_blink_and_running_dot_examples():
    blink = (
        "leds 8;\n"
        "set all color #FF0000;\n"
        "set all brightness 50%;\n"
        "repeat 3 {\n"
        "  on all;\n"
        "  wait 500ms;\n"
        "  off all;\n"
        "  wait 500ms;\n"
        "}\n"
    )
    res_blink = _run(blink)
    assert res_blink.total_time_ms == 3000
    assert len(res_blink.frames) == 1 + 2 + 3 * 2
    assert res_blink.frames[3].frame == "F" + "800000" * 8

    running_dot = (
        "leds 3;\n"
        "set all color #00AAFF;\n"
        "set all brightness 80%;\n"
        "repeat 2 {\n"
        "  on 0;\n"
        "  wait 300ms;\n"
        "  off 0;\n"
        "  on 1;\n"
        "  wait 300ms;\n"
        "  off 1;\n"
        "  on 2;\n"
        "  wait 300 ms;\n"
        "  off 2;\n"
        "}\n"
    )
    res_dot = _run(running_dot)
    assert res_dot.total_time_ms == 1800


@pytest.mark.parametrize(
    ("component", "brightness", "expected"),
    [
        (255, 100, 255),
        (255, 0, 0),
        (255, 50, 128),  # 127.5 -> 128 (округление половины вверх)
        (254, 50, 127),  # 127.0 -> 127
        (1, 50, 1),      # 0.5 -> 1
        (1, 49, 0),      # 0.49 -> 0
        (170, 80, 136),  # 136.0 -> 136
    ],
)
def test_effective_channel_rounding(component, brightness, expected):
    assert effective_channel(component, brightness) == expected


def test_format_frame_more_than_8_leds_and_custom_min():
    leds_10 = [LedState(is_on=True, rgb=(255, 0, 0), brightness=100) for _ in range(10)]
    frame = format_frame(leds_10, min_leds=8)
    assert frame == "F" + "FF0000" * 10
    assert len(frame) == 1 + 10 * 6

    frame_padded_16 = format_frame(leds_10, min_leds=16)
    assert frame_padded_16 == "F" + "FF0000" * 10 + "000000" * 6
    assert len(frame_padded_16) == 1 + 16 * 6


def test_interpreter_device_mode_sends_frames_and_sleeps():
    sent: list[str] = []
    sleeps: list[float] = []

    class FakeDevice:
        def send_frame(self, frame: str) -> str:
            sent.append(frame)
            return "OK"

    source = (
        "leds 1;\n"
        "set 0 color #0000FF;\n"
        "on 0;\n"
        "wait 0ms;\n"
        "wait 250ms;\n"
        "off 0;\n"
        "wait 1s;\n"
    )
    result = _run(source, device=FakeDevice(), sleep_fn=sleeps.append)
    assert result.total_time_ms == 1250
    assert sleeps == [0.25, 1.0]
    assert sent == [f.frame for f in result.frames]
