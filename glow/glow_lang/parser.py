from __future__ import annotations

from .ast_nodes import (
    Program,
    Repeat,
    SetBrightness,
    SetColor,
    Statement,
    Target,
    TurnOff,
    TurnOn,
    Wait,
)
from .errors import ParseError
from .tokens import Token, TokenType

_EXPECTED_LABELS: dict[TokenType, str] = {
    TokenType.LEDS: "'leds'",
    TokenType.SET: "'set'",
    TokenType.COLOR: "'color'",
    TokenType.BRIGHTNESS: "'brightness'",
    TokenType.ON: "'on'",
    TokenType.OFF: "'off'",
    TokenType.WAIT: "'wait'",
    TokenType.REPEAT: "'repeat'",
    TokenType.ALL: "'all'",
    TokenType.MS: "'ms'",
    TokenType.S: "'s'",
    TokenType.INTEGER: "целое число",
    TokenType.COLOR_LITERAL: "цветовой литерал #RRGGBB",
    TokenType.SEMI: "';'",
    TokenType.PERCENT: "'%'",
    TokenType.LBRACE: "'{'",
    TokenType.RBRACE: "'}'",
    TokenType.EOF: "конец файла",
}


class Parser:
    """Синтаксический анализатор Glow (метод рекурсивного спуска)"""

    def __init__(self, tokens: list[Token]) -> None:
        self._tokens = tokens
        self._pos = 0

    @property
    def _current(self) -> Token:
        return self._tokens[self._pos]

    def _advance(self) -> Token:
        token = self._tokens[self._pos]
        self._pos += 1
        return token

    def _expect(self, kind: TokenType) -> Token:
        token = self._current
        if token.kind != kind:
            expected = _EXPECTED_LABELS[kind]
            got = "конец файла" if token.kind == TokenType.EOF else f"'{token.value}'"
            raise ParseError(f"ожидалось {expected}, получено {got}", token.line, token.col)
        return self._advance()

    def parse(self) -> Program:
        self._expect(TokenType.LEDS)
        count_tok = self._expect(TokenType.INTEGER)
        self._expect(TokenType.SEMI)

        statements: list[Statement] = []
        while self._current.kind != TokenType.EOF:
            statements.append(self._parse_statement())

        return Program(
            led_count=int(count_tok.value),
            led_count_line=count_tok.line,
            led_count_col=count_tok.col,
            statements=statements,
        )

    def _parse_statement(self) -> Statement:
        kind = self._current.kind
        if kind == TokenType.SET:
            return self._parse_set()
        if kind == TokenType.ON:
            return self._parse_turn_on()
        if kind == TokenType.OFF:
            return self._parse_turn_off()
        if kind == TokenType.WAIT:
            return self._parse_wait()
        if kind == TokenType.REPEAT:
            return self._parse_repeat()
        token = self._current
        raise ParseError(
            f"неожиданный токен '{token.value}', ожидалась команда",
            token.line,
            token.col,
        )

    def _parse_target(self) -> Target:
        token = self._current
        if token.kind == TokenType.ALL:
            self._advance()
            return Target(is_all=True, index=None, line=token.line, col=token.col)
        if token.kind == TokenType.INTEGER:
            self._advance()
            return Target(is_all=False, index=int(token.value), line=token.line, col=token.col)
        got = "конец файла" if token.kind == TokenType.EOF else f"'{token.value}'"
        raise ParseError(
            f"ожидался индекс светодиода или 'all', получено {got}",
            token.line,
            token.col,
        )

    def _parse_set(self) -> SetColor | SetBrightness:
        set_tok = self._expect(TokenType.SET)
        target = self._parse_target()
        prop_tok = self._current

        if prop_tok.kind == TokenType.COLOR:
            self._advance()
            color_tok = self._expect(TokenType.COLOR_LITERAL)
            self._expect(TokenType.SEMI)
            rgb = (
                int(color_tok.value[1:3], 16),
                int(color_tok.value[3:5], 16),
                int(color_tok.value[5:7], 16),
            )
            return SetColor(target=target, rgb=rgb, line=set_tok.line, col=set_tok.col)

        if prop_tok.kind == TokenType.BRIGHTNESS:
            self._advance()
            val_tok = self._expect(TokenType.INTEGER)
            self._expect(TokenType.PERCENT)
            self._expect(TokenType.SEMI)
            return SetBrightness(
                target=target,
                brightness=int(val_tok.value),
                line=set_tok.line,
                col=set_tok.col,
                value_line=val_tok.line,
                value_col=val_tok.col,
            )

        got = "конец файла" if prop_tok.kind == TokenType.EOF else f"'{prop_tok.value}'"
        raise ParseError(
            f"ожидалось 'color' или 'brightness', получено {got}",
            prop_tok.line,
            prop_tok.col,
        )

    def _parse_turn_on(self) -> TurnOn:
        tok = self._expect(TokenType.ON)
        target = self._parse_target()
        self._expect(TokenType.SEMI)
        return TurnOn(target=target, line=tok.line, col=tok.col)

    def _parse_turn_off(self) -> TurnOff:
        tok = self._expect(TokenType.OFF)
        target = self._parse_target()
        self._expect(TokenType.SEMI)
        return TurnOff(target=target, line=tok.line, col=tok.col)

    def _parse_wait(self) -> Wait:
        tok = self._expect(TokenType.WAIT)
        amt_tok = self._expect(TokenType.INTEGER)
        unit_tok = self._current
        if unit_tok.kind not in (TokenType.MS, TokenType.S):
            got = "конец файла" if unit_tok.kind == TokenType.EOF else f"'{unit_tok.value}'"
            raise ParseError(
                f"ожидалась единица времени 'ms' или 's', получено {got}",
                unit_tok.line,
                unit_tok.col,
            )
        self._advance()
        self._expect(TokenType.SEMI)
        return Wait(amount=int(amt_tok.value), unit=unit_tok.value, line=tok.line, col=tok.col)

    def _parse_repeat(self) -> Repeat:
        tok = self._expect(TokenType.REPEAT)
        count_tok = self._expect(TokenType.INTEGER)
        lbrace_tok = self._expect(TokenType.LBRACE)

        body: list[Statement] = []
        while self._current.kind not in (TokenType.RBRACE, TokenType.EOF):
            body.append(self._parse_statement())

        if self._current.kind == TokenType.EOF:
            raise ParseError(
                f"незакрытый блок repeat (открыт в строке {lbrace_tok.line}, столбец {lbrace_tok.col}), ожидалось '}}'",
                self._current.line,
                self._current.col,
            )

        self._expect(TokenType.RBRACE)
        return Repeat(count=int(count_tok.value), body=body, line=tok.line, col=tok.col)


def parse(tokens: list[Token]) -> Program:
    """Построить AST программы Glow из списка токенов"""
    return Parser(tokens).parse()
