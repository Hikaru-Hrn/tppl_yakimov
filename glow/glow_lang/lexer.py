from __future__ import annotations

from .errors import LexicalError
from .tokens import KEYWORDS, Token, TokenType

_HEX_DIGITS = frozenset("0123456789abcdefABCDEF")
_SINGLE_CHAR_TOKENS: dict[str, TokenType] = {
    ";": TokenType.SEMI,
    "%": TokenType.PERCENT,
    "{": TokenType.LBRACE,
    "}": TokenType.RBRACE,
}


class Lexer:
    """Лексический анализатор языка Glow"""

    def __init__(self, source: str) -> None:
        self._source = source
        self._length = len(source)
        self._pos = 0
        self._line = 1
        self._col = 1

    def tokenize(self) -> list[Token]:
        tokens: list[Token] = []
        while self._pos < self._length:
            ch = self._source[self._pos]

            if ch in " \t\r\n":
                self._advance()
                continue

            if ch == "/":
                self._skip_comment()
                continue

            if ch in _SINGLE_CHAR_TOKENS:
                tokens.append(Token(_SINGLE_CHAR_TOKENS[ch], ch, self._line, self._col))
                self._advance()
                continue

            if ch == "#":
                tokens.append(self._read_color())
                continue

            if ch.isascii() and ch.isdigit():
                tokens.append(self._read_integer())
                continue

            if ch.isalpha() or ch == "_":
                tokens.append(self._read_keyword())
                continue

            raise LexicalError(f"недопустимый символ '{ch}'", self._line, self._col)

        tokens.append(Token(TokenType.EOF, "", self._line, self._col))
        return tokens

    def _advance(self) -> str:
        ch = self._source[self._pos]
        self._pos += 1
        if ch == "\n":
            self._line += 1
            self._col = 1
        else:
            self._col += 1
        return ch

    def _skip_comment(self) -> None:
        start_line = self._line
        start_col = self._col
        if self._pos + 1 >= self._length or self._source[self._pos + 1] != "/":
            raise LexicalError("недопустимый символ '/'", start_line, start_col)
        while self._pos < self._length and self._source[self._pos] != "\n":
            self._advance()

    def _read_color(self) -> Token:
        start_pos = self._pos
        start_line = self._line
        start_col = self._col
        self._advance()  # '#'
        while self._pos < self._length and (
            self._source[self._pos].isalnum() or self._source[self._pos] == "_"
        ):
            self._advance()
        lexeme = self._source[start_pos : self._pos]
        hex_part = lexeme[1:]
        if len(hex_part) != 6 or any(c not in _HEX_DIGITS for c in hex_part):
            raise LexicalError(
                f"недопустимый цветовой литерал '{lexeme}' (ожидается #RRGGBB)",
                start_line,
                start_col,
            )
        return Token(TokenType.COLOR_LITERAL, lexeme, start_line, start_col)

    def _read_integer(self) -> Token:
        start_pos = self._pos
        start_line = self._line
        start_col = self._col
        while self._pos < self._length and (
            self._source[self._pos].isascii() and self._source[self._pos].isdigit()
        ):
            self._advance()
        return Token(TokenType.INTEGER, self._source[start_pos : self._pos], start_line, start_col)

    def _read_keyword(self) -> Token:
        start_pos = self._pos
        start_line = self._line
        start_col = self._col
        while self._pos < self._length and (
            self._source[self._pos].isalnum() or self._source[self._pos] == "_"
        ):
            self._advance()
        word = self._source[start_pos : self._pos]
        kind = KEYWORDS.get(word)
        if kind is None:
            raise LexicalError(f"неизвестное ключевое слово '{word}'", start_line, start_col)
        return Token(kind, word, start_line, start_col)


def tokenize(source: str) -> list[Token]:
    """Преобразовать исходный код Glow в список токенов"""
    return Lexer(source).tokenize()
