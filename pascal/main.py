from __future__ import annotations
import json
import sys
from dataclasses import dataclass


# Позиции строк и столбцов начинаются с 1
@dataclass
class Token:
    kind: str
    value: str
    line: int
    col: int


# Единый тип ошибки для лексера, парсера и интерпретатора
class PascalError(Exception):
    def __init__(self, category: str, message: str, line: int, col: int):
        super().__init__(message)
        self.category = category
        self.message = message
        self.line = line
        self.col = col


# Ключевые слова
KEYWORDS = {"begin": "BEGIN", "end": "END"}
# Символы, которые сами образуют отдельный токен
PUNCTUATION = {";": "SEMI", "(": "LPAREN", ")": "RPAREN", ".": "DOT"}


# Лексический анализ
# Преобразуем исходный текст в токены
def tokenize(source: str) -> list[Token]:
    tokens = []
    pos = 0
    line = 1
    col = 1

    while pos < len(source):
        ch = source[pos]

        # Пробельные символы пропускаем,
        # учитываем переход на новую строку
        if ch in " \t\r\n":
            if ch == "\n":
                line += 1
                col = 1
            else:
                col += 1
            pos += 1
        # Идентификатор начинается с буквы или подчёркивания
        elif ch.isalpha() or ch == "_":
            start = pos
            start_col = col
            while pos < len(source) and (source[pos].isalnum() or source[pos] == "_"):
                pos += 1
                col += 1
            word = source[start:pos]
            # Если слово не является ключевым, получаем обычный идентификатор
            tokens.append(Token(KEYWORDS.get(word.lower(), "ID"), word, line, start_col))
        # Число всегда начинается с цифры и не содержит знака
        elif ch.isdigit():
            start = pos
            start_col = col
            while pos < len(source) and source[pos].isdigit():
                pos += 1
                col += 1
            # Дробная точка читается только между двумя цифрами
            if (
                pos + 1 < len(source)
                and source[pos] == "."
                and source[pos + 1].isdigit()
            ):
                pos += 1
                col += 1
                while pos < len(source) and source[pos].isdigit():
                    pos += 1
                    col += 1
            tokens.append(Token("NUMBER", source[start:pos], line, start_col))
        # Двоеточие допустимо только как первая часть оператора :=
        elif ch == ":":
            if pos + 1 >= len(source) or source[pos + 1] != "=":
                raise PascalError("lexical", "unexpected character ':'", line, col)
            tokens.append(Token("ASSIGN", ":=", line, col))
            pos += 2
            col += 2
        # Все арифметические знаки имеют один тип токена
        elif ch in "+-*/%":
            tokens.append(Token("OPERATOR", ch, line, col))
            pos += 1
            col += 1
        # Разделители и скобки находим в заранее заданной таблице
        elif ch in PUNCTUATION:
            tokens.append(Token(PUNCTUATION[ch], ch, line, col))
            pos += 1
            col += 1
        else:
            # Любой другой символ запрещён грамматикой
            raise PascalError("lexical", f"unexpected character '{ch}'", line, col)

    # EOF помогает парсеру сообщить о преждевременном конце программы
    tokens.append(Token("EOF", "", line, col))
    return tokens


# Узлы AST сохраняют токены для сообщений об ошибках,
# Числовой литерал сразу хранит готовое значение int или float
@dataclass
class Number:
    token: Token
    value: int | float


# Имя переменной находится в токене ID
@dataclass
class Variable:
    token: Token


# Содержит знак и один операнд
@dataclass
class Unary:
    token: Token
    operand: Expression


# Оператор и два выражения
@dataclass
class Binary:
    token: Token
    left: Expression
    right: Expression


# Узлы которые могут быть выражением
Expression = Number | Variable | Unary | Binary


# Присваивание связывает имя переменной с выражением
@dataclass
class Assignment:
    name: Token
    expression: Expression


# Блок содержит операторы и может быть вложен в другой блок
@dataclass
class Block:
    token: Token
    statements: list[Assignment | Block]


# Синтаксический анализ выполняется методом рекурсивного спуска
class Parser:
    def __init__(self, tokens: list[Token]):
        # Парсер движется по списку токенов от начала до конца
        self.tokens = tokens
        self.pos = 0

    @property
    def current(self) -> Token:
        # Текущий токен ещё не прочитан следующим правилом
        return self.tokens[self.pos]

    def error(self, message: str) -> None:
        # Синтаксическая ошибка привязывается к текущему токену
        token = self.current
        raise PascalError("syntax", message, token.line, token.col)

    def expect(self, kind: str) -> Token:
        # Обязательный токен проверяем, только затем пропускаем
        token = self.current
        if token.kind != kind:
            expected = {
                "ID": "identifier",
                "ASSIGN": ":=",
                "SEMI": ";",
                "RPAREN": ")",
                "DOT": ".",
                "EOF": "end of file",
            }.get(kind, kind)
            self.error(f"expected '{expected}'")
        self.pos += 1
        return token

    def parse(self) -> Block:
        # После корневого блока обязательны точка и конец файла
        program = self.complex_statement()
        self.expect("DOT")
        self.expect("EOF")
        return program

    def complex_statement(self) -> Block:
        # Составной оператор ограничен словами BEGIN и END
        begin = self.expect("BEGIN")
        statements = self.statement_list()
        self.expect("END")
        return Block(begin, statements)

    def statement_list(self) -> list[Assignment | Block]:
        # Пустой оператор не добавляет узел в AST
        statement = self.statement()
        statements = [] if statement is None else [statement]

        # Каждая точка с запятой начинает следующий, возможно пустой, оператор
        while self.current.kind == "SEMI":
            self.pos += 1
            statement = self.statement()
            if statement is not None:
                statements.append(statement)

        # Новый оператор без разделителя означает пропущенную точку с запятой
        if self.current.kind in ("ID", "BEGIN"):
            self.error("expected ';'")
        return statements

    def statement(self) -> Assignment | Block | None:
        # Оператор может быть блоком, присваиванием или пустой строкой
        if self.current.kind == "BEGIN":
            return self.complex_statement()
        if self.current.kind == "ID":
            return self.assignment()
        return None

    def assignment(self) -> Assignment:
        # В левой части присваивания допустимо только имя переменной
        name = self.expect("ID")
        self.expect("ASSIGN")
        return Assignment(name, self.expr())

    def expr(self) -> Expression:
        # Сложение и вычитание имеют наименьший приоритет
        node = self.term()
        while self.current.kind == "OPERATOR" and self.current.value in ("+", "-"):
            token = self.current
            self.pos += 1
            node = Binary(token, node, self.term())
        return node

    def term(self) -> Expression:
        # Умножение и деление разбираются до сложения и вычитания
        node = self.factor()
        while self.current.kind == "OPERATOR" and self.current.value in ("*", "/", "%"):
            token = self.current
            self.pos += 1
            node = Binary(token, node, self.factor())
        return node

    def factor(self) -> Expression:
        token = self.current
        # Унарный знак рекурсивно применяется к следующему фактору
        if token.kind == "OPERATOR" and token.value in ("+", "-"):
            self.pos += 1
            return Unary(token, self.factor())
        # Наличие точки в литерале определяет вещественный тип
        if token.kind == "NUMBER":
            self.pos += 1
            value = float(token.value) if "." in token.value else int(token.value)
            return Number(token, value)
        # Идентификатор превращается в узел чтения переменной
        if token.kind == "ID":
            self.pos += 1
            return Variable(token)
        # Скобки запускают разбор вложенного выражения
        if token.kind == "LPAREN":
            self.pos += 1
            node = self.expr()
            self.expect("RPAREN")
            return node
        # Любой другой токен не может начинать выражение
        self.error("expected expression")


# Интерпретатор выполняет AST без преобразования его обратно в код
class Interpreter:
    def __init__(self):
        self.scopes: list[dict[str, int | float]] = [{}]

    def interpret(self, program: Block) -> dict[str, int | float]:
        # Корневой блок использует уже созданную первую область видимости
        for statement in program.statements:
            self.execute(statement)
        # После завершения возвращаем только переменные корневой области
        return self.scopes[0]

    def execute(self, statement: Assignment | Block) -> None:
        if isinstance(statement, Block):
            # Вложенный блок получает новую пустую область видимости
            self.scopes.append({})
            try:
                for nested in statement.statements:
                    self.execute(nested)
            finally:
                # Область удаляется даже если выполнение прервано ошибкой
                self.scopes.pop()
            return

        # Сначала полностью вычисляем правую часть присваивания
        value = self.evaluate(statement.expression)
        name = statement.name.value
        # Обновляем ближайшую видимую переменную или создаём локальную
        for scope in reversed(self.scopes):
            if name in scope:
                scope[name] = value
                break
        else:
            self.scopes[-1][name] = value

    def evaluate(self, node: Expression) -> int | float:
        # Значение числового литерала уже известно
        if isinstance(node, Number):
            return node.value
        if isinstance(node, Variable):
            name = node.token.value
            # Читаем переменную из ближайшей области, где она существует
            for scope in reversed(self.scopes):
                if name in scope:
                    return scope[name]
            # Если имя не найдено нигде, продолжать выполнение нельзя
            raise PascalError(
                "runtime", f"undefined variable '{name}'", node.token.line, node.token.col
            )
        if isinstance(node, Unary):
            # Унарная операция сохраняет числовой тип операнда
            value = self.evaluate(node.operand)
            return +value if node.token.value == "+" else -value

        # Операнды бинарной операции вычисляются слева направо
        left = self.evaluate(node.left)
        right = self.evaluate(node.right)
        operator = node.token.value
        # Python сам сохраняет int, если оба операнда целые
        if operator == "+":
            return left + right
        if operator == "-":
            return left - right
        if operator == "*":
            return left * right
        if right == 0:
            raise PascalError(
                "runtime", "division by zero", node.right.token.line, node.right.token.col
            )
        elif operator == "%":
            return left % right
        # Обычное деление Python всегда возвращает float
        elif operator == "/":
            return left / right


# Точка входа принимает список аргументов, что упрощает тестирование
def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("Usage: python main.py <file_path>", file=sys.stderr)
        return 1

    filepath = args[0]
    try:
        with open(filepath, "r", encoding="utf-8") as file:
            source = file.read()
    except (OSError, UnicodeError) as error:
        # Ошибки открытия и декодирования файла также завершают программу
        detail = getattr(error, "strerror", None) or str(error)
        print(f"{filepath}:0:0: lexical: {detail}", file=sys.stderr)
        return 1

    try:
        program = Parser(tokenize(source)).parse()
        result = Interpreter().interpret(program)
    except PascalError as error:
        print(
            f"{filepath}:{error.line}:{error.col}: "
            f"{error.category}: {error.message}",
            file=sys.stderr,
        )
        return 1

    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
