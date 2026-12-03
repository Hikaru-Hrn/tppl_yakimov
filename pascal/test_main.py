import sys

import pytest

from main import Interpreter, Parser, Token, main, tokenize


# Временный файл и CLI
def invoke(source, tmp_path, capsys):
    path = tmp_path / "input.txt"
    path.write_text(source, encoding="utf-8")
    code = main([str(path)])
    captured = capsys.readouterr()
    return path, code, captured


# Успешные программы и точный JSON-вывод
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("BEGIN\nEND.\n", "{}"),
        (
            "BEGIN\n"
            "  x := 2 + 3 * (2 + 3);\n"
            "  y := 2 / 2 - 2 + 3 * ((1 + 1) + (1 + 1));\n"
            "END.\n",
            '{"x": 17, "y": 11.0}',
        ),
        (
            "BEGIN\n"
            "  y := 2;\n"
            "  BEGIN\n"
            "    a := 3;\n"
            "    a := a;\n"
            "    b := 10 + a + 10 * y / 4;\n"
            "    c := a - b\n"
            "  END;\n"
            "  x := 11;\n"
            "END.\n",
            '{"x": 11, "y": 2}',
        ),
        ("BEGIN\n  a := -7 / 2;\n  b := +3 * -2;\nEND.\n", '{"a": -3.5, "b": -6}'),
        (
            "BEGIN\n"
            "  a := 1.5;\n"
            "  b := a * 2;\n"
            "  c := 1 / 4;\n"
            "  d := a + 1;\n"
            "  e := 4 / 2\n"
            "END.\n",
            '{"a": 1.5, "b": 3.0, "c": 0.25, "d": 2.5, "e": 2.0}',
        ),
        (
            "BEGIN\n"
            "  x := 1;\n"
            "  BEGIN\n"
            "    x := x + 1;\n"
            "    y := 10\n"
            "  END;\n"
            "  z := x\n"
            "END.\n",
            '{"x": 2, "z": 2}',
        ),
        (
            "bEgIn ; ; X := 0; x := 1; _a2 := X + x; EnD.",
            '{"X": 0, "_a2": 1, "x": 1}',
        ),
        (
            "BEGIN a := 8 - 4 - 2; b := 8 / 4 / 2; c := - - 1 END.",
            '{"a": 2, "b": 1.0, "c": 1}',
        ),
    ],
)
def test_successful_programs(source, expected, tmp_path, capsys):
    _, code, captured = invoke(source, tmp_path, capsys)
    assert code == 0
    assert captured.out == expected + "\n"
    assert captured.err == ""


# Типы токенов и их координаты
def test_tokens_and_positions():
    assert tokenize("Begin x := 12 + 0.5;\nEND.") == [
        Token("BEGIN", "Begin", 1, 1),
        Token("ID", "x", 1, 7),
        Token("ASSIGN", ":=", 1, 9),
        Token("NUMBER", "12", 1, 12),
        Token("OPERATOR", "+", 1, 15),
        Token("NUMBER", "0.5", 1, 17),
        Token("SEMI", ";", 1, 20),
        Token("END", "END", 2, 1),
        Token("DOT", ".", 2, 4),
        Token("EOF", "", 2, 5),
    ]


# Точка становится частью числа только при цифрах с обеих сторон
def test_number_dots_and_other_tokens():
    tokens = tokenize("5. .5 - * / ( )")
    assert [(token.kind, token.value) for token in tokens] == [
        ("NUMBER", "5"),
        ("DOT", "."),
        ("DOT", "."),
        ("NUMBER", "5"),
        ("OPERATOR", "-"),
        ("OPERATOR", "*"),
        ("OPERATOR", "/"),
        ("LPAREN", "("),
        ("RPAREN", ")"),
        ("EOF", ""),
    ]


# После перевода строки EOF должен находиться в первом столбце новой строки
def test_whitespace_and_eof_position():
    assert tokenize(" \t\r\n") == [Token("EOF", "", 2, 1)]


# Недопустимые символы (должны давать лексическую ошибку)
@pytest.mark.parametrize(
    ("source", "line", "col", "character"),
    [
        ("@", 1, 1, "@"),
        ("x : 1", 1, 3, ":"),
        ("BEGIN\n  @", 2, 3, "@"),
    ],
)
def test_lexical_errors(source, line, col, character, tmp_path, capsys):
    path, code, captured = invoke(source, tmp_path, capsys)
    assert code == 1
    assert captured.out == ""
    assert captured.err == (
        f"{path}:{line}:{col}: lexical: unexpected character '{character}'\n"
    )


# Проверяем обязательные токены и позиции синтаксических ошибок.
@pytest.mark.parametrize(
    ("source", "line", "col", "message"),
    [
        ("", 1, 1, "expected 'BEGIN'"),
        # После имени переменной отсутствует оператор присваивания.
        ("BEGIN x 1 END.", 1, 9, "expected ':='"),
        # Между двумя присваиваниями пропущена точка с запятой.
        ("BEGIN\n    x := 1\n    y := 2\nEND.", 3, 5, "expected ';'"),
        # Перед вложенным блоком также нужен разделитель.
        ("BEGIN x := 1 BEGIN END END.", 1, 14, "expected ';'"),
        # Точка программы не может заменить обязательный END.
        ("BEGIN x := 1.", 1, 13, "expected 'END'"),
        # После корневого END отсутствует финальная точка.
        ("BEGIN END", 1, 10, "expected '.'"),
        # После завершённой программы не должно быть других токенов.
        ("BEGIN END. x", 1, 12, "expected 'end of file'"),
        # Выражение в скобках не закрыто перед следующим оператором.
        ("BEGIN x := (1 + 2; END.", 1, 18, "expected ')'"),
        # Знак умножения не может начинать правую часть присваивания.
        ("BEGIN x := * 2 END.", 1, 12, "expected expression"),
        # EOF внутри корневого блока сообщает об отсутствующем END.
        ("BEGIN\n  x := 1", 2, 9, "expected 'END'"),
    ],
)
def test_syntax_errors(source, line, col, message, tmp_path, capsys):
    path, code, captured = invoke(source, tmp_path, capsys)
    assert code == 1
    assert captured.out == ""
    assert captured.err == f"{path}:{line}:{col}: syntax: {message}\n"


# Ошибки выполнения проверяем через тот же интерфейс CLI.
@pytest.mark.parametrize(
    ("source", "line", "col", "message"),
    [
        # Чтение переменной до первого присваивания запрещено.
        ("BEGIN\n    x := y + 1\nEND.", 2, 10, "undefined variable 'y'"),
        # Проверяем деление на целый ноль и позицию делителя.
        ("BEGIN\n  x := 1 / 0\nEND.", 2, 12, "division by zero"),
        # Отрицательный вещественный ноль также считается нулём.
        ("BEGIN\n  x := 1 / -0.0\nEND.", 2, 12, "division by zero"),
    ],
)
def test_runtime_errors(source, line, col, message, tmp_path, capsys):
    path, code, captured = invoke(source, tmp_path, capsys)
    assert code == 1
    assert captured.out == ""
    assert captured.err == f"{path}:{line}:{col}: runtime: {message}\n"


# Проверяем аргументы командной строки и ошибки чтения файлов.
def test_main_usage(capsys):
    # Сначала проверяем вызов совсем без аргументов.
    assert main([]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "Usage: python main.py <file_path>\n"

    # Больше одного пути тоже считается неправильным вызовом.
    assert main(["one", "two"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "Usage: python main.py <file_path>\n"


# При вызове main() аргументы должны браться из sys.argv.
def test_main_uses_sys_argv(monkeypatch, tmp_path, capsys):
    path = tmp_path / "program.pas"
    path.write_text("BEGIN answer := 42 END.", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["main.py", str(path)])
    assert main() == 0
    captured = capsys.readouterr()
    assert captured.out == '{"answer": 42}\n'
    assert captured.err == ""


# Несуществующий файл должен вернуть ошибку, а не вызвать traceback.
def test_missing_file(tmp_path, capsys):
    path = tmp_path / "missing.pas"
    assert main([str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith(f"{path}:0:0: lexical: ")


# Файл, который нельзя декодировать как UTF-8, также недоступен программе.
def test_invalid_utf8(tmp_path, capsys):
    path = tmp_path / "invalid.pas"
    path.write_bytes(b"\xff")
    assert main([str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith(f"{path}:0:0: lexical: ")


# Парсер и интерпретатор также можно использовать напрямую.
def test_public_parser_and_interpreter():
    program = Parser(tokenize("BEGIN x := 2; BEGIN x := x * 3 END END.")).parse()
    assert Interpreter().interpret(program) == {"x": 6}
