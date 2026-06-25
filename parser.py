"""
YT 语言语法分析器 v3
分段结构: 数据段/代码段/常量段   语句结尾: 。   缩进: 不敏感
"""

from typing import List, Optional
from .lexer import Token, TokenType
from .ast_nodes import *
from .ast_nodes import Import  # 显式导入避免命名冲突

class ParseError(Exception):
    pass

class Parser:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0
        self.current_section = 'code'
        self.array_names: set = set()  # 记录已声明的数列名

    def error(self, msg: str):
        tok = self.peek()
        raise ParseError(f"[行{tok.line}:列{tok.col}] {msg}, 得到 {tok.type.name}")

    def peek(self, offset=0) -> Token:
        p = self.pos + offset
        if p >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[p]

    def advance(self) -> Token:
        tok = self.peek()
        self.pos += 1
        return tok

    def expect(self, type: TokenType) -> Token:
        tok = self.peek()
        if tok.type != type:
            self.error(f"期望 {type.name}")
        return self.advance()

    def match(self, *types: TokenType) -> bool:
        return self.peek().type in types

    def expect_period(self):
        # 。 现在是必须的语句结束符
        if self.match(TokenType.PERIOD):
            self.advance()
        else:
            tok = self.peek()
            self.error(f"此处需要句号「。」来结束语句")

    def parse(self) -> Program:
        program = Program()

        while not self.match(TokenType.EOF):
            if self.match(TokenType.DATA_SECTION):
                self.advance()
                self.current_section = 'data'
                self.parse_data_section_body(program)
            elif self.match(TokenType.CONST_SECTION):
                self.advance()
                self.current_section = 'const'
                self.parse_data_section_body(program)
            elif self.match(TokenType.CODE_SECTION):
                self.advance()
                self.current_section = 'code'
                self.parse_code_section_body(program)
            elif self.match(TokenType.EXTRA_SECTION):
                self.advance()
                self.current_section = 'extra'
                self.parse_extra_section_body(program)
            elif self.match(TokenType.FUNCTION):
                func = self.parse_function()
                program.funcs.append(func)
            else:
                stmt = self.parse_statement()
                if stmt:
                    program.code_stmts.append(stmt)

        return program

    def parse_extra_section_body(self, program: Program):
        """解析附加段主体: 引入 模块名。"""
        while not self.match(TokenType.EOF, TokenType.DATA_SECTION,
                             TokenType.CODE_SECTION, TokenType.CONST_SECTION,
                             TokenType.EXTRA_SECTION, TokenType.FUNCTION):
            if self.match(TokenType.IMPORT):
                imp = self.parse_import()
                program.imports.append(imp)
            else:
                self.advance()

    def parse_import(self) -> Import:
        """引入 模块名。"""
        self.advance()  # 引入
        tok = self.peek()
        # 模块名可能是标识符，也可能是被关键字表占用的中文词（如「字符串」→TYPE_STRING）
        if tok.type in (TokenType.IDENTIFIER,
                        TokenType.TYPE_INT, TokenType.TYPE_DOUBLE,
                        TokenType.TYPE_STRING, TokenType.TYPE_BOOL):
            name = self.advance().value
        else:
            self.error(f"期望模块名")
        self.expect_period()
        return Import(name)

    def parse_data_section_body(self, program: Program):
        """解析数据段/常量段主体: 变量名 类型 初始值 | 变量名 数列 类型 长度"""
        while not self.match(TokenType.EOF, TokenType.DATA_SECTION,
                             TokenType.CODE_SECTION, TokenType.CONST_SECTION,
                             TokenType.EXTRA_SECTION, TokenType.FUNCTION):
            if self.match(TokenType.IDENTIFIER):
                name = self.advance().value
                var_type = '整数'  # 默认类型
                value = 0
                
                # 解析类型（如果有）
                if self.match(TokenType.TYPE_INT):
                    self.advance()
                    var_type = '整数'
                elif self.match(TokenType.TYPE_DOUBLE):
                    self.advance()
                    var_type = '实数'
                elif self.match(TokenType.TYPE_STRING):
                    self.advance()
                    var_type = '字符串'
                elif self.match(TokenType.TYPE_BOOL):
                    self.advance()
                    var_type = '布尔'
                elif self.match(TokenType.TYPE_ARRAY):
                    # 数列类型: 变量名 数列 元素类型 长度
                    self.advance()
                    var_type = '数列'
                    elem_type = '整数'
                    if self.match(TokenType.TYPE_INT):
                        self.advance()
                        elem_type = '整数'
                    elif self.match(TokenType.TYPE_DOUBLE):
                        self.advance()
                        elem_type = '实数'
                    length = 0
                    if self.match(TokenType.NUMBER):
                        length = int(self.advance().value)
                    else:
                        self.error("数列声明需要指定长度")
                    program.array_decls.append(ArrayDecl(name, elem_type, length))
                    self.array_names.add(name)  # 记录数列名
                    self.expect_period()
                    continue  # 跳过通用初始值处理
                
                # 解析初始值（支持负数）
                neg = False
                if self.match(TokenType.MINUS):
                    self.advance()
                    neg = True
                if self.match(TokenType.NUMBER):
                    value = self.advance().value
                    if neg:
                        value = -value
                elif self.match(TokenType.STRING):
                    value = self.advance().value
                elif self.match(TokenType.TRUE):
                    self.advance()
                    value = 1
                elif self.match(TokenType.FALSE):
                    self.advance()
                    value = 0
                
                program.data_decls.append(DataDecl(name, var_type, value))
                self.expect_period()  # 数据声明也需要句号结束
            else:
                self.advance()  # 跳过非预期 token

    def parse_code_section_body(self, program: Program):
        """解析代码段主体"""
        while not self.match(TokenType.EOF, TokenType.DATA_SECTION,
                             TokenType.CODE_SECTION, TokenType.CONST_SECTION,
                             TokenType.EXTRA_SECTION, TokenType.FUNCTION):
            stmt = self.parse_statement()
            if stmt:
                program.code_stmts.append(stmt)

    def parse_statement(self) -> Optional[Stmt]:
        if self.match(TokenType.DEFINE):
            return self.parse_define()
        elif self.match(TokenType.PRINT):
            return self.parse_print()
        elif self.match(TokenType.INPUT):
            return self.parse_input()
        elif self.match(TokenType.IF):
            return self.parse_if()
        elif self.match(TokenType.WHILE):
            return self.parse_while()
        elif self.match(TokenType.RETURN):
            return self.parse_return()
        elif self.match(TokenType.LABEL):
            return self.parse_label()
        elif self.match(TokenType.GOTO):
            return self.parse_goto()
        elif self.match(TokenType.IDENTIFIER, TokenType.NUMBER,
                        TokenType.STRING, TokenType.LPAREN,
                        TokenType.MINUS, TokenType.PLUS):
            return self.parse_expr_statement()
        else:
            self.advance()  # 跳过无法识别的 token
            return None

    def parse_label(self) -> Label:
        """标签 名字"""
        self.advance()  # 标签
        name = self.expect(TokenType.IDENTIFIER).value
        self.expect_period()
        return Label(name)

    def parse_goto(self) -> Goto:
        """跳转 名字"""
        self.advance()  # 跳转
        name = self.expect(TokenType.IDENTIFIER).value
        self.expect_period()
        return Goto(name)

    def parse_define(self) -> Define:
        """定义 变量名。"""
        self.advance()  # 定义
        name = self.expect(TokenType.IDENTIFIER).value
        self.expect_period()
        return Define(name, self.current_section)

    def parse_print(self) -> PrintStmt:
        """输出 表达式。"""
        self.advance()  # 输出
        expr = self.parse_expression()
        self.expect_period()
        return PrintStmt(expr)

    def parse_input(self) -> InputStmt:
        """输入 变量名。 或 输入 "类型" 变量名。"""
        self.advance()  # 输入
        var_type = None
        if self.match(TokenType.STRING):
            var_type = self.advance().value  # "实数" 等类型标记
        name = self.expect(TokenType.IDENTIFIER).value
        self.expect_period()
        return InputStmt(name, var_type)

    def parse_expr_statement(self) -> ExprStmt:
        """表达式语句: 表达式。"""
        expr = self.parse_expression()
        self.expect_period()
        return ExprStmt(expr)

    def parse_return(self) -> Return:
        """返回 表达式。"""
        self.advance()  # 返回
        value = None
        if not self.match(TokenType.PERIOD):
            value = self.parse_expression()
        self.expect_period()
        return Return(value)

    def parse_function(self) -> Function:
        """函数 名(参数...): 体"""
        self.advance()  # 函数
        name = self.expect(TokenType.IDENTIFIER).value

        self.expect(TokenType.LPAREN)
        params = []
        if not self.match(TokenType.RPAREN):
            params.append(self.expect(TokenType.IDENTIFIER).value)
            while self.match(TokenType.COMMA):
                self.advance()
                params.append(self.expect(TokenType.IDENTIFIER).value)
        self.expect(TokenType.RPAREN)
        # : 现在是可选的
        if self.match(TokenType.COLON):
            self.advance()

        body = self.parse_block()
        return Function(name, params, body)

    def parse_if(self) -> If:
        """若/如 条件 则
             语句...
           否则
             语句...
           否则若 条件 则
             语句..."""
        self.advance()  # 若/如
        cond = self.parse_expression()
        then_token = self.expect(TokenType.THEN)
        _ = then_token  # 保留行号信息备用

        # then 体：解析到 else/elif/段尾为止
        then_body = self.parse_block()

        else_body = None
        if self.match(TokenType.ELIF):
            # 否则若 递归解析为嵌套的 If
            else_body = [self.parse_if()]
        elif self.match(TokenType.ELSE):
            self.advance()
            # : 是可选的
            if self.match(TokenType.COLON):
                self.advance()
            else_body = self.parse_block()

        return If(cond, then_body, else_body)

    def parse_while(self) -> While:
        """当 条件 时 体 结束"""
        self.advance()  # 当
        cond = self.parse_expression()
        self.expect(TokenType.THEN)  # 时
        body = self.parse_block()
        return While(cond, body)

    def parse_block(self) -> List[Stmt]:
        """解析代码块，遇到 否则/否则若/结束 时结束"""
        statements = []

        while not self.match(TokenType.EOF, TokenType.DATA_SECTION,
                             TokenType.CODE_SECTION, TokenType.CONST_SECTION,
                             TokenType.EXTRA_SECTION, TokenType.FUNCTION):
            if self.match(TokenType.ELSE, TokenType.ELIF):
                break
            if self.match(TokenType.END):
                self.advance()
                break
            stmt = self.parse_statement()
            if stmt:
                statements.append(stmt)

        return statements

    # ========== 表达式解析 ==========

    def parse_expression(self) -> Expr:
        return self.parse_assignment()

    def parse_assignment(self) -> Expr:
        expr = self.parse_equality()
        if self.match(TokenType.ASSIGN):
            if isinstance(expr, Identifier):
                self.advance()
                value = self.parse_assignment()
                return Assignment(expr.name, value)
            elif isinstance(expr, ArrayIndex):
                self.advance()
                value = self.parse_assignment()
                return ArrayAssign(expr.name, expr.index, value)
            else:
                self.error("赋值目标必须是标识符或数组元素")
        return expr

    def parse_equality(self) -> Expr:
        expr = self.parse_comparison()
        while self.match(TokenType.EQ, TokenType.NE):
            op = self.advance().value
            right = self.parse_comparison()
            expr = BinaryOp(expr, op, right)
        return expr

    def parse_comparison(self) -> Expr:
        expr = self.parse_term()
        while self.match(TokenType.LT, TokenType.LE, TokenType.GT, TokenType.GE):
            op = self.advance().value
            right = self.parse_term()
            expr = BinaryOp(expr, op, right)
        return expr

    def parse_term(self) -> Expr:
        expr = self.parse_factor()
        while self.match(TokenType.PLUS, TokenType.MINUS):
            op = self.advance().value
            right = self.parse_factor()
            expr = BinaryOp(expr, op, right)
        return expr

    def parse_factor(self) -> Expr:
        expr = self.parse_unary()
        while self.match(TokenType.STAR, TokenType.SLASH, TokenType.PERCENT):
            op = self.advance().value
            right = self.parse_unary()
            expr = BinaryOp(expr, op, right)
        return expr

    def parse_unary(self) -> Expr:
        if self.match(TokenType.MINUS, TokenType.PLUS):
            op = self.advance().value
            operand = self.parse_unary()
            return UnaryOp(op, operand)
        return self.parse_call()

    def parse_call(self) -> Expr:
        expr = self.parse_primary()
        if self.match(TokenType.LPAREN):
            self.advance()
            if isinstance(expr, Identifier) and expr.name in self.array_names:
                # 数列索引: 数列名（下标）
                index = self.parse_expression()
                self.expect(TokenType.RPAREN)
                expr = ArrayIndex(expr.name, index)
            else:
                # 函数调用: 函数名（参数...）
                args = []
                if not self.match(TokenType.RPAREN):
                    args.append(self.parse_expression())
                    while self.match(TokenType.COMMA):
                        self.advance()
                        args.append(self.parse_expression())
                self.expect(TokenType.RPAREN)
                expr = Call(expr, args)
        elif isinstance(expr, Identifier) and self._is_call_arg_start():
            # 无括号调用：只取下一个简单表达式作为参数
            args = [self.parse_unary()]
            expr = Call(expr, args)
        
        # 数组索引（方括号版本，兼容）
        if self.match(TokenType.LBRACKET) and isinstance(expr, Identifier):
            self.advance()
            index = self.parse_expression()
            self.expect(TokenType.RBRACKET)
            expr = ArrayIndex(expr.name, index)
        
        return expr

    def _is_call_arg_start(self) -> bool:
        """检查下一个 token 是否是函数参数的开始（排除+-避免误判为二元运算符）"""
        tok = self.peek()
        return tok.type in (TokenType.NUMBER, TokenType.STRING, TokenType.IDENTIFIER,
                            TokenType.TRUE, TokenType.FALSE, TokenType.LPAREN)

    def parse_primary(self) -> Expr:
        if self.match(TokenType.NUMBER):
            return Number(self.advance().value)
        elif self.match(TokenType.STRING):
            return String(self.advance().value)
        elif self.match(TokenType.TRUE):
            self.advance()
            return Number(1)
        elif self.match(TokenType.FALSE):
            self.advance()
            return Number(0)
        elif self.match(TokenType.IDENTIFIER):
            return Identifier(self.advance().value)
        elif self.match(TokenType.LPAREN):
            self.advance()
            expr = self.parse_expression()
            self.expect(TokenType.RPAREN)
            return expr
        else:
            self.error(f"意外的 token")


def parse(tokens: List[Token]) -> Program:
    return Parser(tokens).parse()