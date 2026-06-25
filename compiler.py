#!/usr/bin/env python3
"""
YT 语言命令行编译器 v4
==============

用法:
    python compiler.py <输入.yt> [输出.asm]
    python compiler.py <输入.yt> --run   # 编译并运行（需要 NASM + GCC）
"""

import sys
import os
import subprocess
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from yt import compile_file, compile_source


def find_nasm() -> str:
    paths = [
        "nasm",
        r"C:\Program Files\NASM\nasm.exe",
        r"C:\nasm\nasm.exe",
    ]
    for path in paths:
        try:
            subprocess.run([path, "-v"], capture_output=True, check=True)
            return path
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
    return None


def find_gcc() -> str:
    paths = [
        "gcc",
        r"D:\ruanjiank\ruanc\MinGW64\bin\gcc.exe",
        r"C:\MinGW\bin\gcc.exe",
        r"C:\msys64\mingw64\bin\gcc.exe",
    ]
    for path in paths:
        try:
            subprocess.run([path, "--version"], capture_output=True, check=True)
            return path
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
    return None


def compile_and_run(input_path: str):
    base = os.path.splitext(input_path)[0]

    # 使用临时目录避免中文路径问题
    tmpdir = tempfile.mkdtemp(prefix="yt_")
    asm_path = os.path.join(tmpdir, "yt_main.asm")
    obj_path = os.path.join(tmpdir, "yt_main.obj")
    exe_path = os.path.join(tmpdir, "yt_main.exe")

    try:
        print(f"[1/4] 编译 YT 代码 -> NASM 汇编")
        with open(input_path, 'r', encoding='utf-8') as f:
            source = f.read()
        asm_code = compile_source(source)
        with open(asm_path, 'w', encoding='utf-8') as f:
            f.write(asm_code)
        print(f"      汇编代码: {asm_path}")

        nasm = find_nasm()
        if not nasm:
            print("错误: 未找到 NASM，请安装 NASM 并添加到 PATH")
            print("下载: https://www.nasm.us/")
            return 1

        print(f"[2/4] NASM 汇编 -> 目标文件")
        result = subprocess.run(
            [nasm, "-f", "win64", "-o", obj_path, asm_path],
            capture_output=True, text=True
        )
        if result.returncode != 0:
            print(f"汇编失败:")
            print(result.stderr)
            return 1
        print(f"      目标文件: {obj_path}")

        gcc = find_gcc()
        if not gcc:
            print("错误: 未找到 GCC，请安装 MinGW64 并添加到 PATH")
            return 1

        print(f"[3/4] GCC 链接 -> 可执行文件")
        result = subprocess.run(
            [gcc, obj_path, "-o", exe_path, "-nostartfiles", "-Wl,--entry,main"],
            capture_output=True, text=True
        )
        if result.returncode != 0:
            print(f"链接失败:")
            print(result.stderr)
            return 1
        print(f"      可执行文件: {exe_path}")

        print(f"[4/4] 运行")
        print("-" * 40)
        result = subprocess.run([exe_path], capture_output=True, text=True)
        if result.stdout:
            print(result.stdout, end='')
        if result.stderr:
            print(result.stderr, end='', file=sys.stderr)
        print("-" * 40)
        print("运行完成!")
        return 0

    finally:
        # 清理临时目录
        try:
            shutil.rmtree(tmpdir)
        except Exception:
            pass


def main():
    if len(sys.argv) < 2:
        print("YT 语言编译器 v4")
        print(f"用法: python {os.path.basename(sys.argv[0])} <输入.yt> [输出.asm]")
        print(f"       python {os.path.basename(sys.argv[0])} <输入.yt> --run")
        sys.exit(1)

    input_path = sys.argv[1]

    if not os.path.exists(input_path):
        print(f"错误: 文件不存在: {input_path}")
        sys.exit(1)

    if "--run" in sys.argv:
        sys.exit(compile_and_run(input_path))
    elif len(sys.argv) >= 3:
        output_path = sys.argv[2]
        print(f"编译 {input_path} -> {output_path}")
        compile_file(input_path, output_path)
        print("完成!")
    else:
        base = os.path.splitext(input_path)[0]
        output_path = base + ".asm"
        print(f"编译 {input_path} -> {output_path}")
        compile_file(input_path, output_path)
        print("完成!")


if __name__ == "__main__":
    main()