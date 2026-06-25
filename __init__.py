"""
YT 编程语言编译器 v3
==============

特点:
- 中文关键字支持
- 每行语句以 。 结尾（分段声明不需要）
- 注释使用 //
- 数据段、代码段结构类似汇编
- 变量必须先定义再使用
- 输出: NASM x86-64 Windows 汇编代码

语法:
    数据段
    count 0              // 定义全局变量

    代码段
    定义 数。            // 定义局部变量
    定义 和。            // 定义局部变量
    数 = 1 + 1。
    输出 数。

    函数 加法(a, b):
        定义 结果。
        结果 = a + b。
        返回 结果。

    若 条件 则
        输出 1。
    否则:
        输出 0。

用法:
    from yt import compile_source, compile_file
    asm = compile_file("测试.yt", "输出.asm")
"""

from .lexer import lex
from .parser import parse
from .codegen import generate

__version__ = "1.0.0"


def compile_source(source: str) -> str:
    """编译源代码字符串，返回 NASM 汇编代码"""
    tokens = lex(source)
    ast = parse(tokens)
    asm = generate(ast)
    return asm


def compile_file(input_path: str, output_path: str = None) -> str:
    """编译 .yt 文件，输出 .asm 文件"""
    with open(input_path, 'r', encoding='utf-8') as f:
        source = f.read()

    asm = compile_source(source)

    if output_path:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(asm)

    return asm