"""
YT 语言标准库定义 v1
每个条目: (C函数名, 返回类型, [参数类型...], 需要头文件)

类型标记: 'int' | 'double' | 'string'
"""

from typing import Dict, Tuple, List

# 库函数信息: c_name, ret_type, param_types
LibFunc = Tuple[str, str, List[str]]

# ========== 数学库 ==========

MATH_FUNCS: Dict[str, LibFunc] = {
    'sin':   ('sin',   'double', ['double']),
    '正弦':  ('sin',   'double', ['double']),
    'cos':   ('cos',   'double', ['double']),
    '余弦':  ('cos',   'double', ['double']),
    'tan':   ('tan',   'double', ['double']),
    '正切':  ('tan',   'double', ['double']),
    'sqrt':  ('sqrt',  'double', ['double']),
    '根号下':('sqrt',  'double', ['double']),
    '平方根':('sqrt',  'double', ['double']),
    'pow':   ('pow',   'double', ['double', 'double']),
    '乘方':  ('pow',   'double', ['double', 'double']),
    'abs':   ('fabs',  'double', ['double']),
    '绝对值':('fabs',  'double', ['double']),
    'floor': ('floor', 'double', ['double']),
    '向下取整':('floor', 'double', ['double']),
    'ceil':  ('ceil',  'double', ['double']),
    '向上取整':('ceil',  'double', ['double']),
    'round': ('round', 'double', ['double']),
    '四舍五入':('round', 'double', ['double']),
    'log':   ('log',   'double', ['double']),
    '自然对数':('log',   'double', ['double']),
    'log10': ('log10', 'double', ['double']),
    '常用对数':('log10', 'double', ['double']),
    'exp':   ('exp',   'double', ['double']),
    '指数':  ('exp',   'double', ['double']),
}

# ========== 字符/字符串库 ==========

CHAR_FUNCS: Dict[str, LibFunc] = {
    '长度':   ('strlen',  'int', ['string']),
    '大写':   ('toupper', 'int', ['int']),
    '小写':   ('tolower', 'int', ['int']),
    '数字?':  ('isdigit', 'int', ['int']),
    '字母?':  ('isalpha', 'int', ['int']),
    '大写?':  ('isupper', 'int', ['int']),
    '小写?':  ('islower', 'int', ['int']),
    '空白?':  ('isspace', 'int', ['int']),
    '数字':   ('atoi',    'int', ['string']),    # 字符串→整数
    '小数':   ('atof',    'double', ['string']),  # 字符串→小数
}

# ========== 库名 → 函数表映射 ==========

LIBRARY_TABLE: Dict[str, Dict[str, LibFunc]] = {
    '数学': MATH_FUNCS,
    '字母': CHAR_FUNCS,
}

# ========== 需要声明的 extern 符号 ==========

def get_extern_decls(lib_names: set) -> List[str]:
    """根据已激活的库名，返回需要 extern 声明的 C 函数列表"""
    funcs = set()
    for name in lib_names:
        table = LIBRARY_TABLE.get(name, {})
        for c_name, _, _ in table.values():
            funcs.add(c_name)
    return sorted(funcs)


def get_active_lib_funcs(lib_names: set) -> Dict[str, Tuple[str, str, List[str]]]:
    """根据激活的库名，返回 {yt函数名: (c_name, ret_type, param_types)}"""
    result = {}
    for name in lib_names:
        table = LIBRARY_TABLE.get(name, {})
        result.update(table)
    return result