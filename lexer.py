"""
YT 语言词法分析器 v3
注释: //   语句结尾: 。   关键字: 中文   缩进: 不敏感
"""

from enum import Enum, auto
from dataclasses import dataclass
from typing import List

class TokenType(Enum):
    NUMBER = auto()
    STRING = auto()
    IDENTIFIER = auto()

    DATA_SECTION = auto()      # 数据段
    CODE_SECTION = auto()      # 代码段
    CONST_SECTION = auto()     # 常量段
    EXTRA_SECTION = auto()     # 附加段

    IMPORT = auto()            # 引入

    DEFINE = auto()            # 定义
    FUNCTION = auto()          # 函数

    IF = auto()                # 若
    ELIF = auto()              # 否则若
    ELSE = auto()              # 否则
    THEN = auto()              # 则
    FOR = auto()               # 循环
    RETURN = auto()            # 返回
    GOTO = auto()              # 跳转
    LABEL = auto()             # 标签
    WHILE = auto()             # 当

    PRINT = auto()             # 输出
    INPUT = auto()             # 输入
    END = auto()               # 结束

    TRUE = auto()              # 真
    FALSE = auto()             # 假

    TYPE_INT = auto()          # 整数
    TYPE_DOUBLE = auto()       # 实数
    TYPE_STRING = auto()       # 字符串
    TYPE_BOOL = auto()         # 布尔
    TYPE_ARRAY = auto()        # 数列

    PLUS = auto()              # +
    MINUS = auto()             # -
    STAR = auto()              # *
    SLASH = auto()             # /
    PERCENT = auto()           # %
    EQ = auto()                # ==
    NE = auto()                # !=
    LT = auto()                # <
    LE = auto()                # <=
    GT = auto()                # >
    GE = auto()                # >=
    ASSIGN = auto()            # =

    LPAREN = auto()            # (
    RPAREN = auto()            # )
    LBRACKET = auto()          # [
    RBRACKET = auto()          # ]
    COLON = auto()             # :
    COMMA = auto()             # ，或 ,
    PERIOD = auto()            # 。
    EOF = auto()

@dataclass
class Token:
    type: TokenType
    value: any
    line: int
    col: int

KEYWORDS = {
    '数据段': TokenType.DATA_SECTION,
    '代码段': TokenType.CODE_SECTION,
    '常量段': TokenType.CONST_SECTION,
    '附加段': TokenType.EXTRA_SECTION,
    '引入': TokenType.IMPORT,
    '定义': TokenType.DEFINE,
    '函数': TokenType.FUNCTION,
    '若': TokenType.IF,
    '如': TokenType.IF,
    '当': TokenType.WHILE,
    '否则若': TokenType.ELIF,
    '否则': TokenType.ELSE,
    '则': TokenType.THEN,
    '时': TokenType.THEN,
    '循环': TokenType.FOR,
    '返回': TokenType.RETURN,
    '跳转': TokenType.GOTO,
    '标签': TokenType.LABEL,
    '输出': TokenType.PRINT,
    '输入': TokenType.INPUT,
    '结束': TokenType.END,
    '真': TokenType.TRUE,
    '假': TokenType.FALSE,
    '整数': TokenType.TYPE_INT,
    '实数': TokenType.TYPE_DOUBLE,
    '字符串': TokenType.TYPE_STRING,
    '布尔': TokenType.TYPE_BOOL,
    '数列': TokenType.TYPE_ARRAY,
}

class Lexer:
    def __init__(self, source: str):
        self.source = source
        self.pos = 0
        self.line = 1
        self.col = 1
        self.tokens: List[Token] = []

    def error(self, msg: str):
        raise SyntaxError(f"[行{self.line}:列{self.col}] {msg}")

    def peek(self, offset=0) -> str:
        p = self.pos + offset
        if p >= len(self.source):
            return '\0'
        return self.source[p]

    def advance(self) -> str:
        ch = self.peek()
        self.pos += 1
        if ch == '\n':
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def read_string(self) -> str:
        quote = self.advance()
        # 中文引号配对映射
        closing_quote = {'\u201c': '\u201d', '\u2018': '\u2019'}  # "→", '→'
        expected_close = closing_quote.get(quote, quote)
        
        result = []
        while self.peek() != expected_close and self.peek() != '\0':
            if self.peek() == '\\':
                self.advance()
                ch = self.advance()
                escapes = {'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', '"': '"', "'": "'", '\u201c': '\u201c', '\u201d': '\u201d'}
                result.append(escapes.get(ch, ch))
            else:
                result.append(self.advance())
        if self.peek() != expected_close:
            self.error("未终止的字符串")
        self.advance()
        return ''.join(result)

    def read_number(self) -> float:
        result = []
        while self.peek().isdigit():
            result.append(self.advance())
        # 支持小数
        if self.peek() == '.':
            result.append(self.advance())  # 小数点
            while self.peek().isdigit():
                result.append(self.advance())
            return float(''.join(result))
        return int(''.join(result))

    def read_identifier_or_keyword(self) -> Token:
        line, col = self.line, self.col
        result = []

        while True:
            ch = self.peek()
            if ch.isalnum() or ch == '_' or ch == '?' or '\u4e00' <= ch <= '\u9fff':
                result.append(self.advance())
            else:
                break

        name = ''.join(result)
        token_type = KEYWORDS.get(name, TokenType.IDENTIFIER)
        return Token(token_type, name, line, col)

    def tokenize(self) -> List[Token]:
        while True:
            ch = self.peek()
            line, col = self.line, self.col

            while ch in ' \t\r':
                self.advance()
                ch = self.peek()
                line, col = self.line, self.col

            if ch == '\0':
                self.tokens.append(Token(TokenType.EOF, None, line, col))
                break

            elif ch == '\n':
                self.advance()
                continue

            elif ch == '/':
                self.advance()
                if self.peek() == '/':
                    while self.peek() not in '\n\0':
                        self.advance()
                else:
                    self.tokens.append(Token(TokenType.SLASH, '/', line, col))

            elif ch in ('"', "'", '\u201c', '\u2018'):  # ASCII引号 + 中文左引号
                self.tokens.append(Token(TokenType.STRING, self.read_string(), line, col))

            elif ch.isdigit():
                self.tokens.append(Token(TokenType.NUMBER, self.read_number(), line, col))

            elif ch.isalpha() or ch == '_' or '\u4e00' <= ch <= '\u9fff':
                self.tokens.append(self.read_identifier_or_keyword())

            elif ch == '+':
                self.advance()
                self.tokens.append(Token(TokenType.PLUS, '+', line, col))

            elif ch == '-':
                self.advance()
                self.tokens.append(Token(TokenType.MINUS, '-', line, col))

            elif ch == '*':
                self.advance()
                self.tokens.append(Token(TokenType.STAR, '*', line, col))

            elif ch == '%':
                self.advance()
                self.tokens.append(Token(TokenType.PERCENT, '%', line, col))

            elif ch == '=':
                self.advance()
                if self.peek() == '=':
                    self.advance()
                    self.tokens.append(Token(TokenType.EQ, '==', line, col))
                else:
                    self.tokens.append(Token(TokenType.ASSIGN, '=', line, col))

            elif ch == '!':
                self.advance()
                if self.peek() == '=':
                    self.advance()
                    self.tokens.append(Token(TokenType.NE, '!=', line, col))
                else:
                    self.error(f"意外的字符: {ch}")

            elif ch == '<':
                self.advance()
                if self.peek() == '=':
                    self.advance()
                    self.tokens.append(Token(TokenType.LE, '<=', line, col))
                else:
                    self.tokens.append(Token(TokenType.LT, '<', line, col))

            elif ch == '>':
                self.advance()
                if self.peek() == '=':
                    self.advance()
                    self.tokens.append(Token(TokenType.GE, '>=', line, col))
                else:
                    self.tokens.append(Token(TokenType.GT, '>', line, col))

            elif ch in '(（':
                self.advance()
                self.tokens.append(Token(TokenType.LPAREN, '(', line, col))

            elif ch in ')）':
                self.advance()
                self.tokens.append(Token(TokenType.RPAREN, ')', line, col))

            elif ch in '[［':
                self.advance()
                self.tokens.append(Token(TokenType.LBRACKET, '[', line, col))

            elif ch in ']］':
                self.advance()
                self.tokens.append(Token(TokenType.RBRACKET, ']', line, col))

            elif ch in ':：':
                self.advance()
                self.tokens.append(Token(TokenType.COLON, ':', line, col))

            elif ch in '，,':
                self.advance()
                self.tokens.append(Token(TokenType.COMMA, ',', line, col))

            elif ch == '。':
                self.advance()
                self.tokens.append(Token(TokenType.PERIOD, '。', line, col))

            else:
                self.error(f"意外的字符: {ch}")

        return self.tokens


def lex(source: str) -> List[Token]:
    return Lexer(source).tokenize()