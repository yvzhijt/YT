"""
YT 语言 AST 节点定义 v3
关键字: 中文  语句结尾: 。  注释: //  分段: 数据段/代码段/常量段
"""

from dataclasses import dataclass, field
from typing import List, Optional, Union

# ========== 表达式节点 ==========

@dataclass
class Number:
    value: float

@dataclass
class String:
    value: str

@dataclass
class Identifier:
    name: str

@dataclass
class BinaryOp:
    left: 'Expr'
    op: str
    right: 'Expr'

@dataclass
class UnaryOp:
    op: str
    operand: 'Expr'

@dataclass
class Call:
    func: 'Expr'
    args: List['Expr']

@dataclass
class Assignment:
    name: str
    value: 'Expr'

@dataclass
class ArrayIndex:
    """数组索引: 变量名[下标]"""
    name: str
    index: 'Expr'

@dataclass
class ArrayAssign:
    """数组元素赋值: 变量名[下标] = 值"""
    name: str
    index: 'Expr'
    value: 'Expr'

Expr = Union[Number, String, Identifier, BinaryOp, UnaryOp, Call, Assignment, ArrayIndex, ArrayAssign]

# ========== 语句节点 ==========

@dataclass
class Define:
    """变量定义: 定义 变量名。"""
    name: str
    section: str = 'code'  # 'data' | 'code' | 'const'

@dataclass
class DataDecl:
    """数据段声明: 变量名 类型 初始值"""
    name: str
    var_type: str = '整数'      # '整数' | '实数' | '字符串' | '布尔'
    value: any = 0

@dataclass
class ArrayDecl:
    """数列声明: 变量名 数列 类型 长度"""
    name: str
    elem_type: str = '整数'     # 元素类型
    length: int = 0

@dataclass
class ExprStmt:
    """表达式语句（赋值、函数调用等）"""
    expr: Expr

@dataclass
class PrintStmt:
    """输出语句: 输出 表达式。"""
    expr: Expr

@dataclass
class InputStmt:
    """输入语句: 输入 "提示" 变量名。"""
    name: str
    prompt: Optional[str] = None

@dataclass
class Return:
    """返回语句: 返回 表达式。"""
    value: Optional[Expr]

@dataclass
class If:
    """条件: 如果 条件: 体 (否则: 体)?"""
    condition: Expr
    then_body: List['Stmt']
    else_body: Optional[List['Stmt']]

@dataclass
class Function:
    """函数: 函数 名(参数): 体"""
    name: str
    params: List[str]
    body: List['Stmt']

@dataclass
class Label:
    """标签: 标签 名字"""
    name: str

@dataclass
class Goto:
    """跳转: 跳转 名字"""
    name: str

@dataclass
class Import:
    """引入: 引入 模块名。"""
    name: str

@dataclass
class While:
    """当循环: 当 条件 时 体 结束"""
    condition: Expr
    body: List['Stmt']

Stmt = Union[Define, DataDecl, ArrayDecl, ExprStmt, PrintStmt, InputStmt, Return, If, While, Function, Label, Goto]

# ========== 程序根节点 ==========

@dataclass
class Program:
    data_decls: List[DataDecl] = field(default_factory=list)
    array_decls: List[ArrayDecl] = field(default_factory=list)
    code_stmts: List[Stmt] = field(default_factory=list)
    funcs: List[Function] = field(default_factory=list)
    imports: List[Import] = field(default_factory=list)