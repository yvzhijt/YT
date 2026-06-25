"""
YT 语言 NASM x86-64 代码生成器 v5
目标: Windows x64 (MSVC ABI)   输出: NASM 汇编
"""

from typing import List, Dict, Tuple
from .ast_nodes import *
from .library import get_active_lib_funcs, get_extern_decls

class CodeGenError(Exception):
    pass

class CodeGenerator:
    """
    Windows x64 调用约定:
    - 前4个整数参数: RCX, RDX, R8, R9
    - 返回值: RAX
    - 调用者分配 32 字节阴影空间
    - 栈 16 字节对齐
    """

    def __init__(self):
        self.output: List[str] = []
        self.data_lines: List[str] = []
        self.bss_lines: List[str] = []
        self.string_counter = 0
        self.string_labels: Dict[str, str] = {}

        self.defined_vars: set = set()
        self.var_offsets: Dict[str, int] = {}
        self.var_types: Dict[str, str] = {}  # 'int' | 'double' | 'string' | 'array'
        self.array_elem_types: Dict[str, str] = {}  # 数列名 → 元素类型 ('int'|'double')
        self.stack_used = 0

        self.label_counter = 0
        self.current_func = None
        self._float_labels: Dict[int, str] = {}
        self._neg_labels: Dict[int, str] = {}  # UnaryOp negation 常量标签
        self.global_vars: set = set()  # 数据段声明的全局变量
        self.active_lib_funcs: Dict[str, Tuple[str, str, list]] = {}  # 库函数表

    def emit(self, line: str, indent=True):
        self.output.append(("    " if indent else "") + line)

    def emit_data(self, line: str):
        self.data_lines.append(line)

    def emit_bss(self, line: str):
        self.bss_lines.append(line)

    def new_label(self, prefix="L") -> str:
        self.label_counter += 1
        return f"{prefix}_{self.label_counter}"

    def get_string_label(self, s: str) -> str:
        if s not in self.string_labels:
            self.string_counter += 1
            label = f"str_{self.string_counter}"
            self.string_labels[s] = label
            # 将字符串转为 UTF-8 字节，用 NASM 的 db 0xXX 格式
            encoded = s.encode('utf-8')
            bytes_str = ', '.join(f'0x{b:02x}' for b in encoded)
            self.emit_data(f'{label}: db {bytes_str}, 0')
        return self.string_labels[s]

    def is_float_expr(self, expr: Expr) -> bool:
        """检测表达式是否涉及浮点运算"""
        if isinstance(expr, Number):
            return isinstance(expr.value, float)
        elif isinstance(expr, Identifier):
            return self.var_types.get(expr.name) == 'double'
        elif isinstance(expr, BinaryOp):
            return self.is_float_expr(expr.left) or self.is_float_expr(expr.right)
        elif isinstance(expr, UnaryOp):
            return self.is_float_expr(expr.operand)
        elif isinstance(expr, Assignment):
            return self.is_float_expr(expr.value)
        elif isinstance(expr, ArrayIndex):
            return self.array_elem_types.get(expr.name) == 'double'
        elif isinstance(expr, ArrayAssign):
            return self.array_elem_types.get(expr.name) == 'double'
        elif isinstance(expr, Call):
            # 库函数调用：检查是否返回浮点
            if isinstance(expr.func, Identifier):
                info = self.active_lib_funcs.get(expr.func.name)
                if info:
                    return info[1] == 'double'
            return False
        return False

    def allocate_var(self, name: str, var_type: str = 'int'):
        if name not in self.var_offsets:
            self.stack_used += 8
            self.var_offsets[name] = -self.stack_used
            self.var_types[name] = var_type

    def var_ref(self, name: str) -> str:
        if name not in self.var_offsets:
            raise CodeGenError(f"未定义的变量: {name}，请先用 定义 声明")
        return f"[rbp - {abs(self.var_offsets[name])}]"

    def reset_func(self):
        self.defined_vars = set()
        self.var_offsets = {}
        # 保留全局变量类型（数据段变量）
        # self.var_types = {}  # 不清空，保留数据段变量类型
        self.stack_used = 0

    # ========== 入口 ==========

    def generate(self, program: Program) -> str:
        self.emit("; =========================================", False)
        self.emit(";   YT 语言 -> NASM x86-64 Windows", False)
        self.emit("; =========================================", False)
        self.emit("", False)

        self.emit("extern printf", False)
        self.emit("extern scanf", False)
        self.emit("extern scanf_s", False)
        self.emit("extern ExitProcess", False)
        self.emit("extern SetConsoleOutputCP", False)
        self.emit("extern SetConsoleCP", False)
        self.emit("", False)

        # === 处理库引入 ===
        lib_names = {imp.name for imp in program.imports}
        self.active_lib_funcs = get_active_lib_funcs(lib_names)
        for c_name in get_extern_decls(lib_names):
            self.emit(f"extern {c_name}", False)
        if lib_names:
            self.emit("", False)

        # === 数据段 ===
        self.emit("section .data", False)

        self.emit('    fmt_int:    db "%lld", 0', False)
        self.emit('    fmt_int_nl: db "%lld", 10, 0', False)
        self.emit('    fmt_double: db "%f", 0', False)
        self.emit('    fmt_double_nl: db "%f", 10, 0', False)
        self.emit('    fmt_str:    db "%s", 0', False)
        self.emit('    fmt_str_nl: db "%s", 10, 0', False)
        self.emit('    fmt_input:  db "%lld", 0', False)
        self.emit('    fmt_input_double: db "%lf", 0', False)
        self.emit('    fmt_newline: db 10, 0', False)

        for decl in program.data_decls:
            if decl.var_type == '字符串':
                # 字符串：编码为 UTF-8 字节
                encoded = str(decl.value).encode('utf-8')
                bytes_str = ', '.join(f'0x{b:02x}' for b in encoded)
                self.emit(f"    {decl.name}: db {bytes_str}, 0", False)
                # 记录变量类型
                self.var_types[decl.name] = 'string'
            elif decl.var_type == '实数':
                val = decl.value
                # 确保输出为浮点数格式（如 5.0 而非 5），否则 NASM 存整数位模式
                if isinstance(val, int):
                    val = float(val)
                self.emit(f"    {decl.name}: dq {val}", False)
                self.var_types[decl.name] = 'double'
            elif decl.var_type == '布尔':
                self.emit(f"    {decl.name}: db {decl.value}", False)
                self.var_types[decl.name] = 'int'
            else:  # 整数
                self.emit(f"    {decl.name}: dq {decl.value}", False)
                self.var_types[decl.name] = 'int'
            self.global_vars.add(decl.name)

        for stmt in program.code_stmts:
            self._collect_strings(stmt)
        for func in program.funcs:
            self._collect_strings(func)

        # === 数列声明 ===
        for decl in program.array_decls:
            elem_type = 'int' if decl.elem_type == '整数' else 'double'
            self.emit(f"    {decl.name}: times {decl.length} dq 0", False)
            self.var_types[decl.name] = 'array'
            self.array_elem_types[decl.name] = elem_type
            self.global_vars.add(decl.name)

        for line in self.data_lines:
            self.emit(line)

        self.emit("", False)

        # === BSS 段 ===
        if self.bss_lines:
            self.emit("section .bss", False)
            for line in self.bss_lines:
                self.emit(line)
            self.emit("", False)

        # === 代码段 ===
        self.emit("section .text", False)
        self.emit("", False)

        for func in program.funcs:
            self.generate_function(func)

        self.emit("global main", False)
        self.emit("main:", False)
        self.emit("push rbp")
        self.emit("mov rbp, rsp")
        # 设置控制台为 UTF-8 编码
        self.emit("mov ecx, 65001")  # CP_UTF8
        self.emit("call SetConsoleOutputCP")
        self.emit("mov ecx, 65001")  # CP_UTF8
        self.emit("call SetConsoleCP")

        self.reset_func()

        # 预分配栈空间: 32字节阴影空间 + 足够的局部变量空间
        # 先生成代码，然后回填栈大小
        code_start = len(self.output)
        self.emit("sub rsp, 0")  # 占位，后面回填

        for stmt in program.code_stmts:
            self.generate_statement(stmt)

        # 回填栈大小
        # 阴影空间32 + 局部变量 + 对齐到16字节
        total = 32 + self.stack_used
        if total % 16 != 0:
            total += 16 - (total % 16)
        self.output[code_start] = f"    sub rsp, {total}"

        self.emit("xor ecx, ecx")
        self.emit("call ExitProcess")

        return '\n'.join(self.output)

    def _collect_strings(self, node):
        if isinstance(node, String):
            self.get_string_label(node.value)
        elif isinstance(node, Number) and isinstance(node.value, float):
            # 收集浮点常量到数据段
            float_label = self.new_label("float")
            self.emit_data(f"{float_label}: dq {node.value}")
            self._float_labels[id(node)] = float_label
        elif isinstance(node, PrintStmt):
            self._collect_strings(node.expr)
        elif isinstance(node, InputStmt):
            if node.prompt:
                self.get_string_label(node.prompt)
        elif isinstance(node, ExprStmt):
            self._collect_strings(node.expr)
        elif isinstance(node, BinaryOp):
            self._collect_strings(node.left)
            self._collect_strings(node.right)
        elif isinstance(node, UnaryOp):
            self._collect_strings(node.operand)
            if node.op == '-' and self.is_float_expr(node.operand):
                neg_label = self.new_label("neg")
                self.emit_data(f"{neg_label}: dq -0.0")
                self._neg_labels[id(node)] = neg_label
        elif isinstance(node, Call):
            for arg in node.args:
                self._collect_strings(arg)
        elif isinstance(node, Assignment):
            self._collect_strings(node.value)
        elif isinstance(node, ArrayIndex):
            self._collect_strings(node.index)
        elif isinstance(node, ArrayAssign):
            self._collect_strings(node.index)
            self._collect_strings(node.value)
        elif isinstance(node, If):
            self._collect_strings(node.condition)
            for s in node.then_body:
                self._collect_strings(s)
            if node.else_body:
                for s in node.else_body:
                    self._collect_strings(s)
        elif isinstance(node, Return):
            if node.value:
                self._collect_strings(node.value)
        elif isinstance(node, Function):
            for s in node.body:
                self._collect_strings(s)

    # ========== 函数 ==========

    def generate_function(self, func: Function):
        self.reset_func()
        self.current_func = func

        param_regs = ["rcx", "rdx", "r8", "r9"]

        self.emit(f"{func.name}:", False)
        self.emit("push rbp")
        self.emit("mov rbp, rsp")

        # 先生成函数体，收集变量信息
        code_start = len(self.output)
        self.emit("sub rsp, 0")  # 占位

        for i, param in enumerate(func.params):
            self.allocate_var(param)
            if i < 4:
                self.emit(f"mov {self.var_ref(param)}, {param_regs[i]}")
            else:
                self.emit(f"mov rax, [rbp + {16 + (i - 4) * 8}]")
                self.emit(f"mov {self.var_ref(param)}, rax")

        for stmt in func.body:
            self.generate_statement(stmt)

        # 回填栈大小
        total = 32 + self.stack_used
        if total % 16 != 0:
            total += 16 - (total % 16)
        self.output[code_start] = f"    sub rsp, {total}"

        if not any(isinstance(s, Return) for s in func.body):
            self.emit("xor eax, eax")
            self.emit("mov rsp, rbp")
            self.emit("pop rbp")
            self.emit("ret")

        self.current_func = None

    # ========== 语句 ==========

    def generate_statement(self, stmt: Stmt):
        if isinstance(stmt, Define):
            self.generate_define(stmt)
        elif isinstance(stmt, ExprStmt):
            self.generate_expression(stmt.expr)
        elif isinstance(stmt, PrintStmt):
            self.generate_print(stmt)
        elif isinstance(stmt, InputStmt):
            self.generate_input(stmt)
        elif isinstance(stmt, Return):
            self.generate_return(stmt)
        elif isinstance(stmt, If):
            self.generate_if(stmt)
        elif isinstance(stmt, While):
            self.generate_while(stmt)
        elif isinstance(stmt, Label):
            self.generate_label(stmt)
        elif isinstance(stmt, Goto):
            self.generate_goto(stmt)
        else:
            raise CodeGenError(f"未实现的语句: {type(stmt).__name__}")

    def generate_label(self, node: Label):
        self.emit(f"{node.name}:", False)

    def generate_goto(self, node: Goto):
        self.emit(f"jmp {node.name}")

    def generate_define(self, node: Define):
        self.allocate_var(node.name)
        self.defined_vars.add(node.name)

    def generate_print(self, node: PrintStmt):
        if isinstance(node.expr, String):
            label = self.get_string_label(node.expr.value)
            self.emit(f"lea rcx, [rel {label}]")
            self.emit("call printf")
            # 输出换行
            self.emit("lea rcx, [rel fmt_newline]")
            self.emit("call printf")
        elif isinstance(node.expr, Number) and isinstance(node.expr.value, float):
            # 实数字面量
            float_label = self._float_labels.get(id(node.expr))
            if not float_label:
                float_label = self.new_label("float")
                self.emit_data(f"{float_label}: dq {node.expr.value}")
            self.emit(f"mov rax, [rel {float_label}]")
            self.emit("movq xmm0, rax")
            self.emit("mov rdx, rax")  # 变参函数需要同时放在整数寄存器
            self.emit("lea rcx, [rel fmt_double_nl]")
            self.emit("mov rax, 1")  # 1个XMM寄存器用于浮点参数
            self.emit("call printf")
        elif isinstance(node.expr, Identifier):
            # 根据变量类型选择格式
            var_type = self.var_types.get(node.expr.name, 'int')
            
            # 判断是局部变量还是全局变量（数据段）
            if node.expr.name not in self.global_vars:
                # 局部变量
                if var_type == 'double':
                    self.emit(f"mov rax, {self.var_ref(node.expr.name)}")
                    self.emit("movq xmm0, rax")
                    self.emit("mov rdx, rax")
                    self.emit("lea rcx, [rel fmt_double_nl]")
                    self.emit("mov rax, 1")
                    self.emit("call printf")
                elif var_type == 'string':
                    self.emit(f"lea rdx, [rel {node.expr.name}]")
                    self.emit("lea rcx, [rel fmt_str_nl]")
                    self.emit("call printf")
                else:  # int
                    self.emit(f"mov rdx, {self.var_ref(node.expr.name)}")
                    self.emit("lea rcx, [rel fmt_int_nl]")
                    self.emit("call printf")
            else:
                # 全局变量（数据段）
                if var_type == 'double':
                    self.emit(f"mov rax, [rel {node.expr.name}]")
                    self.emit("movq xmm0, rax")
                    self.emit("mov rdx, rax")
                    self.emit("lea rcx, [rel fmt_double_nl]")
                    self.emit("mov rax, 1")
                    self.emit("call printf")
                elif var_type == 'string':
                    self.emit(f"lea rdx, [rel {node.expr.name}]")
                    self.emit("lea rcx, [rel fmt_str_nl]")
                    self.emit("call printf")
                else:  # int
                    self.emit(f"mov rdx, [rel {node.expr.name}]")
                    self.emit("lea rcx, [rel fmt_int_nl]")
                    self.emit("call printf")
        else:
            if self.is_float_expr(node.expr):
                self.generate_expression(node.expr)  # 结果在 XMM0, RAX
                self.emit("mov rdx, rax")  # 变参需要同时在整数寄存器中传值
                self.emit("lea rcx, [rel fmt_double_nl]")
                self.emit("mov rax, 1")  # 1个XMM参数
                self.emit("call printf")
            else:
                self.generate_expression(node.expr)
                self.emit("mov rdx, rax")
                self.emit("lea rcx, [rel fmt_int_nl]")
                self.emit("call printf")

    def generate_input(self, node: InputStmt):
        # 根据类型标记或变量已有类型确定输入格式
        if node.prompt == '实数':
            var_type = 'double'
        elif node.name in self.var_types:
            # 变量已声明类型（如数据段声明的 实数），按声明类型处理
            var_type = self.var_types[node.name]
            # 字符串类型不能 scanf，退化到整数
            if var_type not in ('int', 'double'):
                var_type = 'int'
        else:
            var_type = 'int'  # 默认整数
        
        # 如果变量已存在，更新类型；否则创建
        if node.name in self.global_vars:
            self.var_types[node.name] = var_type
        elif node.name in self.var_offsets:
            self.var_types[node.name] = var_type
        else:
            self.allocate_var(node.name, var_type)
        self.defined_vars.add(node.name)

        if var_type == 'double':
            if node.name in self.global_vars:
                self.emit("lea rcx, [rel fmt_input_double]")
                self.emit(f"lea rdx, [rel {node.name}]")
            else:
                self.emit("lea rcx, [rel fmt_input_double]")
                self.emit(f"lea rdx, {self.var_ref(node.name)}")
            self.emit("xor eax, eax")
            self.emit("call scanf")
        else:
            if node.name in self.global_vars:
                self.emit("lea rcx, [rel fmt_input]")
                self.emit(f"lea rdx, [rel {node.name}]")
            else:
                self.emit("lea rcx, [rel fmt_input]")
                self.emit(f"lea rdx, {self.var_ref(node.name)}")
            self.emit("xor eax, eax")  # 变参函数：0个XMM寄存器
            self.emit("call scanf")

    def generate_return(self, node: Return):
        if node.value:
            self.generate_expression(node.value)
        else:
            self.emit("xor eax, eax")
        self.emit("mov rsp, rbp")
        self.emit("pop rbp")
        self.emit("ret")

    def generate_if(self, node: If):
        else_label = self.new_label("else")
        end_label = self.new_label("endif")

        self.generate_expression(node.condition)
        self.emit("test rax, rax")

        if node.else_body:
            self.emit(f"jz {else_label}")
        else:
            self.emit(f"jz {end_label}")

        for s in node.then_body:
            self.generate_statement(s)

        if node.else_body:
            self.emit(f"jmp {end_label}")
            self.emit(f"{else_label}:", False)
            for s in node.else_body:
                self.generate_statement(s)

        self.emit(f"{end_label}:", False)

    def generate_while(self, node: While):
        start_label = self.new_label("while")
        end_label = self.new_label("wend")

        self.emit(f"{start_label}:", False)
        self.generate_expression(node.condition)
        self.emit("test rax, rax")
        self.emit(f"jz {end_label}")

        for s in node.body:
            self.generate_statement(s)

        self.emit(f"jmp {start_label}")
        self.emit(f"{end_label}:", False)

    # ========== 表达式 ==========

    def generate_expression(self, expr: Expr):
        if isinstance(expr, Number):
            if isinstance(expr.value, float):
                # 浮点数：加载到 XMM0（同时保存到 RAX 备用）
                float_label = self._float_labels.get(id(expr))
                if not float_label:
                    float_label = self.new_label("float")
                    self.emit_data(f"{float_label}: dq {expr.value}")
                    self._float_labels[id(expr)] = float_label
                self.emit(f"movsd xmm0, [rel {float_label}]")
                self.emit("movq rax, xmm0")
            else:
                self.emit(f"mov rax, {expr.value}")

        elif isinstance(expr, String):
            label = self.get_string_label(expr.value)
            self.emit(f"lea rax, [rel {label}]")

        elif isinstance(expr, Identifier):
            if expr.name in self.var_offsets:
                # 局部变量
                if self.var_types.get(expr.name) == 'double':
                    self.emit(f"movsd xmm0, {self.var_ref(expr.name)}")
                    self.emit("movq rax, xmm0")
                else:
                    self.emit(f"mov rax, {self.var_ref(expr.name)}")
            else:
                # 全局变量（数据段）
                if self.var_types.get(expr.name) == 'double':
                    self.emit(f"movsd xmm0, [rel {expr.name}]")
                    self.emit("movq rax, xmm0")
                elif self.var_types.get(expr.name) == 'string':
                    self.emit(f"lea rax, [rel {expr.name}]")
                else:
                    self.emit(f"mov rax, [rel {expr.name}]")

        elif isinstance(expr, BinaryOp):
            self.generate_binary_op(expr)

        elif isinstance(expr, UnaryOp):
            self.generate_unary_op(expr)

        elif isinstance(expr, Call):
            self.generate_call(expr)

        elif isinstance(expr, Assignment):
            is_float = self.is_float_expr(expr.value)
            var_type = 'double' if is_float else 'int'
            # 如果目标变量已在数据段声明为实数，强制用浮点
            if expr.name in self.var_types and self.var_types[expr.name] == 'double':
                var_type = 'double'

            if var_type == 'double':
                if is_float:
                    self.generate_expression(expr.value)  # 结果在 XMM0
                else:
                    # 整数运算结果在 RAX，转为 double
                    self.generate_expression(expr.value)
                    self.emit("cvtsi2sd xmm0, rax")
                if expr.name in self.global_vars:
                    self.emit(f"movq [rel {expr.name}], xmm0")
                else:
                    if expr.name not in self.var_offsets:
                        self.allocate_var(expr.name, var_type)
                    self.emit(f"movsd {self.var_ref(expr.name)}, xmm0")
            else:
                self.generate_expression(expr.value)
                if expr.name in self.global_vars:
                    self.emit(f"mov [rel {expr.name}], rax")
                else:
                    if expr.name not in self.var_offsets:
                        self.allocate_var(expr.name, var_type)
                    self.emit(f"mov {self.var_ref(expr.name)}, rax")

            # 更新类型信息（但不覆盖全局变量类型）
            if expr.name not in self.global_vars:
                if expr.name in self.var_offsets:
                    self.var_types[expr.name] = var_type
                else:
                    self.allocate_var(expr.name, var_type)
            self.defined_vars.add(expr.name)

        elif isinstance(expr, ArrayIndex):
            # 数组读取: 变量名[下标] → 结果在 RAX（或 XMM0 对 double）
            elem_type = self.array_elem_types.get(expr.name, 'int')
            
            # 1) 计算下标 → rdx
            self.generate_expression(expr.index)
            self.emit("mov rdx, rax")  # rdx = index
            
            # 2) 取数组基地址
            self.emit(f"lea rcx, [rel {expr.name}]")  # rcx = base
            
            # 3) 读取元素: [rcx + rdx * 8]
            if elem_type == 'double':
                self.emit("movsd xmm0, [rcx + rdx * 8]")  # xmm0 = arr[index]
                self.emit("movq rax, xmm0")                # rax 也存一份备查
            else:
                self.emit("mov rax, [rcx + rdx * 8]")      # rax = arr[index]

        elif isinstance(expr, ArrayAssign):
            # 数组赋值: 变量名[下标] = 值
            elem_type = self.array_elem_types.get(expr.name, 'int')
            is_float = self.is_float_expr(expr.value) or elem_type == 'double'
            
            if is_float:
                # 计算值 → xmm0
                if self.is_float_expr(expr.value):
                    self.generate_expression(expr.value)
                else:
                    self.generate_expression(expr.value)
                    self.emit("cvtsi2sd xmm0, rax")
                
                # 计算下标 → rdx
                # 先保存 xmm0（值），因为计算下标可能破坏 xmm0
                self.emit("sub rsp, 8")
                self.emit("movq [rsp], xmm0")
                self.generate_expression(expr.index)
                self.emit("mov rdx, rax")  # rdx = index
                self.emit("movq xmm0, [rsp]")
                self.emit("add rsp, 8")
                
                # 基地址 → rcx
                self.emit(f"lea rcx, [rel {expr.name}]")
                
                # 写入元素
                self.emit("movsd [rcx + rdx * 8], xmm0")
                self.emit("movq rax, xmm0")  # 结果在 RAX
            else:
                # 整数数组
                self.generate_expression(expr.value)
                self.emit("push rax")  # 保存值
                self.generate_expression(expr.index)
                self.emit("mov rdx, rax")  # rdx = index
                self.emit("pop rax")       # rax = value
                self.emit(f"lea rcx, [rel {expr.name}]")  # rcx = base
                self.emit("mov [rcx + rdx * 8], rax")     # arr[index] = value

        else:
            raise CodeGenError(f"未实现的表达式: {type(expr).__name__}")

    def generate_binary_op(self, node: BinaryOp):
        # 判断是否是浮点运算
        if self.is_float_expr(node):
            self._generate_float_binary_op(node)
        else:
            self._generate_int_binary_op(node)

    def _ensure_xmm0_from_expr(self, expr: Expr):
        """生成表达式并确保结果在 XMM0 中（如果是整数则转换）"""
        if isinstance(expr, Number) and isinstance(expr.value, float):
            float_label = self._float_labels.get(id(expr))
            if float_label:
                self.emit(f"movsd xmm0, [rel {float_label}]")
                self.emit("movq rax, xmm0")
            else:
                self.generate_expression(expr)
        elif isinstance(expr, Identifier) and self.var_types.get(expr.name) == 'double':
            self.generate_expression(expr)  # 已经加载到 XMM0
        elif self.is_float_expr(expr):
            self.generate_expression(expr)  # 浮点表达式，结果在 XMM0
        else:
            # 整数表达式 → 转为 double
            self.generate_expression(expr)  # 结果在 RAX
            self.emit("cvtsi2sd xmm0, rax")

    def _generate_float_binary_op(self, node: BinaryOp):
        """浮点二元运算：结果在 XMM0（用 push/pop 避免嵌套覆盖）"""
        # 1) 右操作数 -> 压栈暂存
        self._ensure_xmm0_from_expr(node.right)
        self.emit("movq rax, xmm0")
        self.emit("push rax")

        # 2) 左操作数 -> XMM0
        self._ensure_xmm0_from_expr(node.left)

        # 3) 取回右操作数 -> XMM1
        self.emit("pop rax")
        self.emit("movq xmm1, rax")

        # 4) 执行浮点运算
        op = node.op
        if op == '+':
            self.emit("addsd xmm0, xmm1")
        elif op == '-':
            self.emit("subsd xmm0, xmm1")
        elif op == '*':
            self.emit("mulsd xmm0, xmm1")
        elif op == '/':
            self.emit("divsd xmm0, xmm1")
        elif op in ('==', '!=', '<', '<=', '>', '>='):
            self.emit("ucomisd xmm0, xmm1")
            if op == '==':
                self.emit("sete al")
            elif op == '!=':
                self.emit("setne al")
            elif op == '<':
                self.emit("setb al")
            elif op == '<=':
                self.emit("setbe al")
            elif op == '>':
                self.emit("seta al")
            elif op == '>=':
                self.emit("setae al")
            self.emit("movzx rax, al")
            # 对于浮点比较，RAX 为结果，XMM0 不再有效
            return
        else:
            raise CodeGenError(f"浮点运算未实现运算符: {op}")

        # 5) 结果同时存到 RAX（供需要整数结果的场景使用）
        self.emit("movq rax, xmm0")

    def _generate_int_binary_op(self, node: BinaryOp):
        """整数二元运算：结果在 RAX（用 push/pop 避免嵌套覆盖）"""
        # 计算右操作数 -> 压栈暂存
        self.generate_expression(node.right)
        self.emit("push rax")

        # 计算左操作数 -> rax
        self.generate_expression(node.left)

        # 取回右操作数 -> rcx
        self.emit("pop rcx")

        op = node.op
        if op == '+':
            self.emit("add rax, rcx")
        elif op == '-':
            self.emit("sub rax, rcx")
        elif op == '*':
            self.emit("imul rax, rcx")
        elif op == '/':
            self.emit("cqo")
            self.emit("idiv rcx")
        elif op == '%':
            self.emit("cqo")
            self.emit("idiv rcx")
            self.emit("mov rax, rdx")
        elif op == '==':
            self.emit("cmp rax, rcx")
            self.emit("sete al")
            self.emit("movzx rax, al")
        elif op == '!=':
            self.emit("cmp rax, rcx")
            self.emit("setne al")
            self.emit("movzx rax, al")
        elif op == '<':
            self.emit("cmp rax, rcx")
            self.emit("setl al")
            self.emit("movzx rax, al")
        elif op == '<=':
            self.emit("cmp rax, rcx")
            self.emit("setle al")
            self.emit("movzx rax, al")
        elif op == '>':
            self.emit("cmp rax, rcx")
            self.emit("setg al")
            self.emit("movzx rax, al")
        elif op == '>=':
            self.emit("cmp rax, rcx")
            self.emit("setge al")
            self.emit("movzx rax, al")
        else:
            raise CodeGenError(f"未实现的运算符: {op}")

    def generate_unary_op(self, node: UnaryOp):
        if self.is_float_expr(node.operand):
            self.generate_expression(node.operand)  # 结果在 XMM0
            if node.op == '-':
                # 用 -0.0 做异或取负
                neg_label = self._neg_labels.get(id(node))
                if not neg_label:
                    neg_label = self.new_label("neg")
                    self.emit_data(f"{neg_label}: dq -0.0")
                self.emit(f"movsd xmm1, [rel {neg_label}]")
                self.emit("xorpd xmm0, xmm1")
                self.emit("movq rax, xmm0")
        else:
            self.generate_expression(node.operand)
            if node.op == '-':
                self.emit("neg rax")

    def generate_call(self, node: Call):
        if not isinstance(node.func, Identifier):
            raise CodeGenError("只支持直接函数调用")

        func_name = node.func.name
        args = node.args

        # 库函数特殊处理（浮点传参）
        if func_name in self.active_lib_funcs:
            self._generate_library_call(node)
            return

        # 用户自定义函数（整数参数）
        param_regs = ["rcx", "rdx", "r8", "r9"]
        for i, arg in enumerate(args):
            self.generate_expression(arg)
            if i < 4:
                self.emit(f"mov {param_regs[i]}, rax")
            else:
                self.emit(f"mov [rsp + {(i - 4 + 4) * 8}], rax")

        self.emit(f"call {func_name}")

    def _generate_library_call(self, node: Call):
        """生成库函数调用（支持浮点参数和返回值）"""
        func_name = node.func.name
        c_name, ret_type, param_types = self.active_lib_funcs[func_name]
        args = node.args

        int_regs = ['rcx', 'rdx', 'r8', 'r9']
        float_regs = ['xmm0', 'xmm1', 'xmm2', 'xmm3']

        # 从右向左计算参数，直接放入对应的寄存器
        # 避免先算的寄存器被后算的覆盖
        n = len(args)
        for i in range(n - 1, -1, -1):
            arg = args[i]
            ptype = param_types[i] if i < len(param_types) else 'int'

            if ptype == 'double':
                self._ensure_xmm0_from_expr(arg)
                if i > 0:
                    self.emit(f"movsd {float_regs[i]}, xmm0")
                # 最左边(i=0)的参数已在 XMM0，无需移动
            else:
                # int / string → 通过 RAX 传入整数寄存器
                if ptype == 'int' and isinstance(arg, String):
                    # 字符函数（isdigit 等）期望 int（ASCII码），取字符串首字符
                    label = self.get_string_label(arg.value)
                    self.emit(f"lea rax, [rel {label}]")
                    self.emit("movzx eax, byte [rax]")
                else:
                    # 普通整数或字符串指针
                    self.generate_expression(arg)
                # 结果在 RAX，移入对应的整数寄存器（i=0 也要移入 RCX）
                self.emit(f"mov {int_regs[i]}, rax")

        self.emit(f"call {c_name}")

        # 保存返回值：RAX 用于整数结果，XMM0 也转为整数
        if ret_type == 'double':
            self.emit("movq rax, xmm0")
        # int：结果已在 RAX（无需额外操作）


def generate(program: Program) -> str:
    return CodeGenerator().generate(program)