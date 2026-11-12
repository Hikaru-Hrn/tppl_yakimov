import pytest
from main import Token, LexicalError, tokenize, main


def test_empty():
    assert tokenize("") == []
    assert tokenize("  \n \t \r   ") == []

def test_comment():
    assert tokenize("# hello") == []
    assert tokenize("# Рас коммент\n x=3 # Два коммент") == [
        Token("IDENT", "x", 2, 2),
        Token("OP", "=", 2, 3),
        Token("INT", "3", 2, 4)
    ]

def test_identifiers_and_keywords():
    code = "if else while return for def _private var123 if_var"
    assert tokenize(code) == [
        Token("KEYWORD", "if", 1, 1),
        Token("KEYWORD", "else", 1, 4),
        Token("KEYWORD", "while", 1, 9),
        Token("KEYWORD", "return", 1, 15),
        Token("KEYWORD", "for", 1, 22),
        Token("KEYWORD", "def", 1, 26),
        Token("IDENT", "_private", 1, 30),
        Token("IDENT", "var123", 1, 39),
        Token("IDENT", "if_var", 1, 46),
    ]

def test_int_and_float():
    code = "0 42 3.14 100.005"
    tokens = tokenize(code)
    assert tokens == [
        Token("INT", "0", 1, 1),
        Token("INT", "42", 1, 3),
        Token("FLOAT", "3.14", 1, 6),
        Token("FLOAT", "100.005", 1, 11),
    ]

def test_operators_and_separators():
    code = "+ - * / = < > == <= >= ( ) { } , ;"
    tokens = tokenize(code)
    expected = [
        ("OP", "+", 1),
        ("OP", "-", 3),
        ("OP", "*", 5),
        ("OP", "/", 7),
        ("OP", "=", 9),
        ("OP", "<", 11),
        ("OP", ">", 13),
        ("OP", "==", 15),
        ("OP", "<=", 18),
        ("OP", ">=", 21),
        ("SEP", "(", 24),
        ("SEP", ")", 26),
        ("SEP", "{", 28),
        ("SEP", "}", 30),
        ("SEP", ",", 32),
        ("SEP", ";", 34),
    ]
    assert tokens == [Token(t, val, 1, col) for t, val, col in expected]
def test_strings():
    code = '"hello" "" "My name is Maxim +="'
    tokens = tokenize(code)
    assert tokens == [
        Token("STRING", '"hello"', 1, 1),
        Token("STRING", '""', 1, 9),
        Token("STRING", '"My name is Maxim +="', 1, 12),
    ]

def test_example_from_spec():
    tokens = tokenize("x = y * 2 + z * 3")
    formatted = [str(t) for t in tokens]
    assert formatted == [
        "(IDENT, x, 1:1)",
        "(OP, =, 1:3)",
        "(IDENT, y, 1:5)",
        "(OP, *, 1:7)",
        "(INT, 2, 1:9)",
        "(OP, +, 1:11)",
        "(IDENT, z, 1:13)",
        "(OP, *, 1:15)",
        "(INT, 3, 1:17)",
    ]

def test_multiline_positions():
    code = 'def f(x) {\n    return "ok";\n}'
    assert tokenize(code) == [
        Token("KEYWORD", "def", 1, 1),
        Token("IDENT", "f", 1, 5),
        Token("SEP", "(", 1, 6),
        Token("IDENT", "x", 1, 7),
        Token("SEP", ")", 1, 8),
        Token("SEP", "{", 1, 10),
        Token("KEYWORD", "return", 2, 5),
        Token("STRING", '"ok"', 2, 12),
        Token("SEP", ";", 2, 16),
        Token("SEP", "}", 3, 1),
    ]

def test_lexical_errors():
    # Недопустимый символ
    with pytest.raises(LexicalError) as exc_char:
        tokenize("a @ b")
    assert exc_char.value.line == 1
    assert exc_char.value.col == 3
    assert exc_char.value.message == "unexpected character '@'"

    # Незакрытая строка
    with pytest.raises(LexicalError) as exc_str_eof:
        tokenize('x = "unclosed')
    assert exc_str_eof.value.line == 1
    assert exc_str_eof.value.col == 5
    assert exc_str_eof.value.message == "unterminated string literal"

    # Незакрытая строка перед переносом строки
    with pytest.raises(LexicalError) as exc_str_nl:
        tokenize('"line1\nline2"')
    assert exc_str_nl.value.line == 1
    assert exc_str_nl.value.col == 1

    # Точка без дробной части
    with pytest.raises(LexicalError) as exc_dot:
        tokenize("12.")
    assert exc_dot.value.line == 1
    assert exc_dot.value.col == 3

def test_cli_main_success(tmp_path, capsys):
    src_file = tmp_path / "program.txt"
    src_file.write_text("x = 10\n", encoding="utf-8")

    exit_code = main([str(src_file)])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert captured.out.splitlines() == [
        "(IDENT, x, 1:1)",
        "(OP, =, 1:3)",
        "(INT, 10, 1:5)",
    ]


def test_cli_main_lexical_error(tmp_path, capsys):
    bad_file = tmp_path / "input.txt"
    bad_file.write_text("a @ b", encoding="utf-8")

    exit_code = main([str(bad_file)])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert captured.out.strip() == f"{bad_file}:1:3: lexical: unexpected character '@'"


def test_cli_main_invalid_args_and_missing_file(tmp_path, capsys):
    # Без аргументов
    assert main([]) == 1
    assert "Usage:" in capsys.readouterr().err

    # Слишком много аргументов
    assert main(["a.txt", "b.txt"]) == 1
    assert "Usage:" in capsys.readouterr().err

    # Несуществующий файл
    missing = tmp_path / "does_not_exist.txt"
    assert main([str(missing)]) == 1
    assert f"{missing}:0:0: lexical:" in capsys.readouterr().err