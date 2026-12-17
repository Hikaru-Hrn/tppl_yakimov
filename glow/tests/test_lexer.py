import pytest

from glow_lang import LexicalError, Token, TokenType, tokenize


def test_tokenize_valid_program():
    source = (
        "// Пример программы\n"
        "leds 8;\n"
        "set all color #FF00aa;\n"
        "set 0 brightness 50%;\n"
        "repeat 3 {\n"
        "  on all;\n"
        "  wait 500ms;\n"
        "  off 0;\n"
        "  wait 1 s; // с пробелом перед s\n"
        "}"
    )
    tokens = tokenize(source)
    assert tokens == [
        Token(TokenType.LEDS, "leds", 2, 1),
        Token(TokenType.INTEGER, "8", 2, 6),
        Token(TokenType.SEMI, ";", 2, 7),
        Token(TokenType.SET, "set", 3, 1),
        Token(TokenType.ALL, "all", 3, 5),
        Token(TokenType.COLOR, "color", 3, 9),
        Token(TokenType.COLOR_LITERAL, "#FF00aa", 3, 15),
        Token(TokenType.SEMI, ";", 3, 22),
        Token(TokenType.SET, "set", 4, 1),
        Token(TokenType.INTEGER, "0", 4, 5),
        Token(TokenType.BRIGHTNESS, "brightness", 4, 7),
        Token(TokenType.INTEGER, "50", 4, 18),
        Token(TokenType.PERCENT, "%", 4, 20),
        Token(TokenType.SEMI, ";", 4, 21),
        Token(TokenType.REPEAT, "repeat", 5, 1),
        Token(TokenType.INTEGER, "3", 5, 8),
        Token(TokenType.LBRACE, "{", 5, 10),
        Token(TokenType.ON, "on", 6, 3),
        Token(TokenType.ALL, "all", 6, 6),
        Token(TokenType.SEMI, ";", 6, 9),
        Token(TokenType.WAIT, "wait", 7, 3),
        Token(TokenType.INTEGER, "500", 7, 8),
        Token(TokenType.MS, "ms", 7, 11),
        Token(TokenType.SEMI, ";", 7, 13),
        Token(TokenType.OFF, "off", 8, 3),
        Token(TokenType.INTEGER, "0", 8, 7),
        Token(TokenType.SEMI, ";", 8, 8),
        Token(TokenType.WAIT, "wait", 9, 3),
        Token(TokenType.INTEGER, "1", 9, 8),
        Token(TokenType.S, "s", 9, 10),
        Token(TokenType.SEMI, ";", 9, 11),
        Token(TokenType.RBRACE, "}", 10, 1),
        Token(TokenType.EOF, "", 10, 2),
    ]


def test_tokenize_comment_at_eof_without_newline():
    tokens = tokenize("leds 1; // comment at eof")
    assert [t.kind for t in tokens] == [
        TokenType.LEDS,
        TokenType.INTEGER,
        TokenType.SEMI,
        TokenType.EOF,
    ]
    assert tokens[-1] == Token(TokenType.EOF, "", 1, 26)


def test_tokenize_whitespace_only():
    assert tokenize(" \t\r\n  \n") == [Token(TokenType.EOF, "", 3, 1)]


@pytest.mark.parametrize(
    ("source", "line", "col", "expected_fragment"),
    [
        ("leds 1;\n@on 0;", 2, 1, "недопустимый символ '@'"),
        ("leds -1;", 1, 6, "недопустимый символ '-'"),
        ("leds 1; / not a comment", 1, 9, "недопустимый символ '/'"),
        ("leds 1; /", 1, 9, "недопустимый символ '/'"),
        ("set 0 color #FF00;", 1, 13, "недопустимый цветовой литерал '#FF00'"),
        ("set 0 color #FF00001;", 1, 13, "недопустимый цветовой литерал '#FF00001'"),
        ("set 0 color #12345G;", 1, 13, "недопустимый цветовой литерал '#12345G'"),
        ("set 0 color #;", 1, 13, "недопустимый цветовой литерал '#'"),
        ("LEDS 8;", 1, 1, "неизвестное ключевое слово 'LEDS'"),
        ("leds 1;\n  Set 0 color #000000;", 2, 3, "неизвестное ключевое слово 'Set'"),
        ("leds 1; wait 100ns;", 1, 17, "неизвестное ключевое слово 'ns'"),
        ("leds 1; _foo;", 1, 9, "неизвестное ключевое слово '_foo'"),
    ],
)
def test_lexical_errors_with_position(source, line, col, expected_fragment):
    with pytest.raises(LexicalError) as exc_info:
        tokenize(source)
    err = exc_info.value
    assert err.line == line
    assert err.col == col
    assert expected_fragment in err.message
    assert f"Строка {line}, столбец {col}" in err.format_message()
