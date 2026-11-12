from dataclasses import dataclass
import sys

KEYWORDS = {"if", "else", "while", "return", "for", "def"}
TWO_CHAR_OPS = {"==", "<=", ">="}
SINGLE_CHAR_OPS = {"+", "-", "*", "/", "=", ">", "<"}
SEPARATORS = {"(", ")", "{", "}", ",", ";"}

@dataclass
class Token:
    type : str
    value : str
    line : int
    col : int

    def __str__(self) -> str:
        return f"({self.type}, {self.value}, {self.line}:{self.col})"

class LexicalError(Exception):
    def __init__(self, message: str, line: int, col: int):
        super().__init__(message)
        self.message = message
        self.line = line
        self.col = col

def tokenize(source : str) -> list[Token]:
    tokens: list[Token] = []
    pos = 0
    line = 1
    col = 1
    n = len(source)

    while pos < n:
        ch = source[pos]

        # Перенос строки
        if ch == "\n":
            line += 1
            col = 1
            pos += 1

        # Пробелы и табуляция
        elif ch in (" ", "\t", "\r"):
            col += 1
            pos += 1

        # Комментарии
        elif ch == "#":
            while pos < n and source[pos] != "\n":
                pos += 1
                col += 1

        # Операторы с 2 символами
        elif source[pos:pos+2] in TWO_CHAR_OPS:
            tokens.append(Token("OP", source[pos:pos+2], line, col))
            pos += 2
            col += 2

        # Операторы
        elif ch in SINGLE_CHAR_OPS:
            tokens.append(Token("OP", ch, line, col))
            pos += 1
            col += 1

        # Разделители
        elif ch in SEPARATORS:
            tokens.append(Token("SEP", ch, line, col))
            pos += 1
            col += 1

        # Слова
        elif ch.isalpha() or ch == "_":
            start_pos = pos
            start_col = col
            while pos < n and (source[pos].isalnum() or source[pos] == "_"):
                pos += 1
                col += 1
            word = source[start_pos:pos]
            if word in KEYWORDS:
                tokens.append(Token("KEYWORD", word, line, start_col))
            else:
                tokens.append(Token("IDENT", word, line, start_col))

        # Числа
        elif ch.isdigit():
            start_pos = pos
            start_col = col
            has_dot = False
            while pos < n:
                if source[pos].isdigit():
                    pos += 1
                    col += 1
                elif source[pos] == "." and has_dot == False and pos + 1 < n and source[pos + 1].isdigit():
                    has_dot = True
                    pos += 1
                    col += 1
                else:
                    break

            number = source[start_pos:pos]
            token_type = "FLOAT" if has_dot else "INT"
            tokens.append(Token(token_type, number, line, start_col))

        # Строковые литералы
        elif ch == '"':
            start_pos = pos
            start_col = col
            pos += 1
            col += 1
            while pos < n and source[pos] != '"' and source[pos] != "\n":
                pos += 1
                col += 1
            if pos >= n or source[pos] != '"':
                raise LexicalError("unterminated string literal", line, start_col)
            pos += 1
            col += 1
            tokens.append(Token("STRING", source[start_pos:pos], line, start_col))

        # Недопустимый символ
        else:
            raise LexicalError(f"unexpected character '{ch}'", line, col)

    return tokens

def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("Usage: python main.py <file_path>", file=sys.stderr)
        return 1

    filepath = args[0]
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            source = f.read()
    except OSError as e:
        print(f"{filepath}:0:0: lexical: {e.strerror or e}", file=sys.stderr)
        return 1

    try:
        tokens = tokenize(source)
    except LexicalError as e:
        print(f"{filepath}:{e.line}:{e.col}: lexical: {e.message}")
        return 1

    for token in tokens:
        print(token)

    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())